#!/usr/bin/env python3
"""Scrape Stardew Valley Wiki pages (wikitext via MediaWiki API) into JSON datasets.

Usage: python3 scrape.py --out out
Stdlib only. Raw wikitext is cached in cache/<PageName>.wiki next to this script.
"""
import argparse
import html
import json
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://stardewvalleywiki.com/mediawiki/api.php"
USER_AGENT = "stardew-watch-scraper/0.1 (personal research; respects API)"
MIN_INTERVAL = 1.05  # seconds between requests (limit is 1 req/s)
SEASONS = ["Spring", "Summer", "Fall", "Winter"]


# --------------------------------------------------------------------------
# Fetching + cache
# --------------------------------------------------------------------------
class Fetcher:
    def __init__(self, cache_dir):
        self.cache_dir = cache_dir
        self.last_request = 0.0
        self.use_curl = False
        self.pages = []  # (title, "network" | "cache")
        self.failed = []  # (title, reason)

    @property
    def cache_hits(self):
        return sum(1 for _, src in self.pages if src == "cache")

    @property
    def network_fetches(self):
        return sum(1 for _, src in self.pages if src == "network")

    def cache_path(self, title):
        safe = re.sub(r"[^\w .'()-]", "_", title).replace(" ", "_")
        return self.cache_dir / f"{safe}.wiki"

    def get(self, title):
        """Return wikitext for `title`, or None if it could not be fetched."""
        path = self.cache_path(title)
        if path.exists():
            self.pages.append((title, "cache"))
            return path.read_text(encoding="utf-8")
        try:
            text = self._request(title)
        except Exception as e:  # network/API boundary: record and continue
            self.failed.append((title, f"{type(e).__name__}: {e}"))
            return None
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.pages.append((title, "network"))
        return text

    def _throttle(self):
        wait = MIN_INTERVAL - (time.monotonic() - self.last_request)
        if wait > 0:
            time.sleep(wait)
        self.last_request = time.monotonic()

    @staticmethod
    def _get_urllib(params):
        url = f"{API}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)

    @staticmethod
    def _get_curl(params):
        cmd = ["curl", "-sS", "--fail", "--http2", "--max-time", "30", "-A", USER_AGENT, "-G", API]
        for key, value in params.items():
            cmd += ["--data-urlencode", f"{key}={value}"]
        proc = subprocess.run(cmd, capture_output=True, timeout=45)
        if proc.returncode != 0:
            raise RuntimeError(f"curl exit {proc.returncode}: "
                               f"{proc.stderr.decode('utf-8', 'replace').strip()}")
        return json.loads(proc.stdout)

    def _request(self, title, attempts=3):
        params = {
            "action": "query", "prop": "revisions", "rvprop": "content",
            "rvslots": "main", "redirects": "1", "format": "json",
            "formatversion": "2", "titles": title,
        }
        for attempt in range(1, attempts + 1):
            self._throttle()
            try:
                if not self.use_curl:
                    try:
                        data = self._get_urllib(params)
                    except urllib.error.HTTPError as e:
                        if e.code != 403:
                            raise
                        # The wiki's Cloudflare front can challenge urllib (HTTP/1.1 only)
                        # with a 403 while serving curl over HTTP/2; switch to curl.
                        self.use_curl = True
                        self._throttle()
                if self.use_curl:
                    data = self._get_curl(params)
                break
            except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError):
                if attempt == attempts:
                    raise
                time.sleep(2 * attempt)
        pages = data["query"]["pages"]
        if isinstance(pages, dict):
            pages = list(pages.values())
        page = pages[0]
        if page.get("missing"):
            raise LookupError("page does not exist")
        return page["revisions"][0]["slots"]["main"]["content"]


# --------------------------------------------------------------------------
# Wikitext helpers
# --------------------------------------------------------------------------
WEATHER_NAMES = {"sun": "Sunny", "rain": "Rainy", "storm": "Stormy", "snow": "Snowy", "wind": "Windy"}
TEMPLATE_RE = re.compile(r"\{\{([^{}]*)\}\}")


def _template(m):
    parts = [p.strip() for p in m.group(1).split("|")]
    name, args = parts[0].lower(), parts[1:]
    if name == "!":
        return "|"
    if name == "season":
        return " ".join(a for a in args if a and "=" not in a)
    if name == "weather inline":
        return WEATHER_NAMES.get(args[0].lower(), args[0]) if args else ""
    if name in ("name", "npc"):
        return args[0] if args else ""
    return ""


def clean(s, lines=False):
    """Strip wiki markup to plain text. lines=True keeps <br> as newlines."""
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    prev = None
    while prev != s:
        prev = s
        s = TEMPLATE_RE.sub(_template, s)
    s = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", s, flags=re.I)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", "\n" if lines else " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\xa0", " ").replace("'''", "").replace("''", "")
    if lines:
        s = re.sub(r"[ \t]+", " ", s)
        return "\n".join(line.strip() for line in s.split("\n")).strip()
    return re.sub(r"\s+", " ", s).strip()


def split_top(s, seps):
    """Split on any of `seps`, ignoring separators inside {{...}} / [[...]]."""
    seps = tuple(seps)
    parts, depth, i, start = [], 0, 0, 0
    while i < len(s):
        two = s[i:i + 2]
        if two in ("{{", "[["):
            depth += 1
            i += 2
        elif two in ("}}", "]]"):
            depth = max(0, depth - 1)
            i += 2
        elif depth == 0 and s.startswith(seps, i):
            parts.append(s[start:i])
            i += len(next(x for x in seps if s.startswith(x, i)))
            start = i
        else:
            i += 1
    parts.append(s[start:])
    return parts


HEADING_RE = re.compile(r"^(={2,6})[ \t]*(.*?)[ \t]*\1[ \t]*$", re.M)


def sections(text):
    """Headings with their bodies; a body runs to the next heading of equal or higher level."""
    heads = [(m.end(), m.start(), len(m.group(1)), m.group(2)) for m in HEADING_RE.finditer(text)]
    out = []
    for i, (body_start, _, level, title) in enumerate(heads):
        end = len(text)
        for _, next_start, next_level, _ in heads[i + 1:]:
            if next_level <= level:
                end = next_start
                break
        out.append({"level": level, "title": title, "body": text[body_start:end]})
    return out


def extract_tables(text):
    """Top-level `{| ... |}` blocks."""
    tables, depth, start = [], 0, None
    for m in re.finditer(r"^[ \t]*(\{\||\|\})", text, flags=re.M):
        if m.group(1) == "{|":
            if depth == 0:
                start = m.start()
            depth += 1
        elif depth:
            depth -= 1
            if depth == 0:
                tables.append(text[start:m.end()])
    return tables


ATTR_RE = re.compile(r"""^\s*((?:[A-Za-z-]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s|"']+)\s*)+)\|(?!\|)""")


def _make_cell(chunk, header):
    attrs = ""
    m = ATTR_RE.match(chunk)
    if m:
        attrs, chunk = m.group(1), chunk[m.end():]
    return {"header": header, "attrs": attrs, "text": chunk}


def parse_table(table):
    """Return rows, each a list of {"header", "attrs", "text"} cells."""
    table = re.sub(r"<section\s+(?:begin|end)=[^>]*/>", "", table)
    rows, row, cell, depth = [], None, None, 0
    for line in table.split("\n")[1:]:
        s = line.strip()
        if s.startswith("{|"):
            depth += 1
        if depth:
            if cell is not None:
                cell["text"] += "\n" + line
            if s.startswith("|}"):
                depth -= 1
            continue
        if s.startswith("|}"):
            break
        if s.startswith("|-"):
            row = []
            rows.append(row)
            cell = None
        elif s.startswith("|+"):
            continue
        elif s[:1] in ("|", "!"):
            header = s[0] == "!"
            if row is None:
                row = []
                rows.append(row)
            for chunk in split_top(s[1:], ("!!", "||") if header else ("||",)):
                cell = _make_cell(chunk, header)
                row.append(cell)
        elif cell is not None:
            cell["text"] += "\n" + line
    return [r for r in rows if r]


def colspan(cell):
    m = re.search(r"colspan\s*=\s*\"?(\d+)", cell["attrs"])
    return int(m.group(1)) if m else 1


# --------------------------------------------------------------------------
# Crops
# --------------------------------------------------------------------------
# The Crops page lists Coffee Bean only under Spring; its own page says Spring and Summer.
SEASON_OVERRIDES = {"Coffee Bean": ["Spring", "Summer"]}


def seasons_from_intro(intro):
    text = clean(intro)
    m = re.search(r"\b(?:grows?|grown)\s+(?:only\s+)?in\b([^.]*)", text, flags=re.I)
    if not m:
        return []
    rest = m.group(1)
    if re.search(r"\ball seasons\b", rest, flags=re.I):
        return list(SEASONS)
    return [s for s in SEASONS if re.search(rf"\b{s}\b", rest)]


def parse_crop(title, body, ctx):
    name = clean(title)
    tables = extract_tables(body)
    if not tables:
        raise ValueError("no growth table in section")
    table = tables[0]
    intro = body[:body.find(table)]
    rows = [r for r in parse_table(table) if any(not c["header"] for c in r)]
    if not rows:
        raise ValueError("table has no data rows")
    first = rows[0]

    seed_cell = first[0]["text"]
    link = re.search(r"\[\[(?!File:|Image:)([^\]|]+)", seed_cell, flags=re.I)
    seed = link.group(1).strip() if link else None
    price = re.search(r"\{\{Price\|\s*([\d,]+)", seed_cell)
    seed_price = int(price.group(1).replace(",", "")) if price else None

    rest = " ".join(c["text"] for c in first[1:])
    sell = re.search(r"Qualityprice\|[^|{}]*\|\s*(\d+)", rest)
    sell_price = int(sell.group(1)) if sell else None

    total = re.search(r"Total:\s*(\d+)\s*days?", table)
    if total:
        growth = int(total.group(1))
    else:
        stages = [int(x) for r in rows[1:2] for c in r
                  for x in re.findall(r"^(\d+)\s*days?\s*$", c["text"].strip())]
        growth = sum(stages) if stages else None
    if growth is None:
        raise ValueError("growth days not found")

    regrow = re.search(r"Regrowth:\s*(?:<br\s*/?>\s*)?(\d+)\s*days?", table)

    seasons = SEASON_OVERRIDES.get(name) or seasons_from_intro(intro) \
        or ([ctx] if ctx in SEASONS else [])
    return {
        "name": name,
        "seasons": seasons,
        "growth_days": growth,
        "regrows": bool(regrow),
        "regrow_days": int(regrow.group(1)) if regrow else None,
        "seed": seed,
        "seed_buy_price": seed_price,
        "harvest_sell_price": sell_price,
    }


def scrape_crops(fetcher, issues):
    text = fetcher.get("Crops")
    if text is None:
        issues.append(("crops", "Crops", "page unavailable (see fetch failures)"))
        return []
    crops = []
    for sec in sections(text):
        m = re.fullmatch(r"(Spring|Summer|Fall|Winter|Special) Crops", sec["title"])
        if sec["level"] != 2 or not m:
            continue
        for crop in sections(sec["body"]):
            if crop["level"] != 3:
                continue
            label = clean(crop["title"])
            try:
                crops.append(parse_crop(crop["title"], crop["body"], m.group(1)))
            except Exception as e:
                issues.append(("crops", label, f"{type(e).__name__}: {e}"))
    return crops


# --------------------------------------------------------------------------
# Fish
# --------------------------------------------------------------------------
# Tables that lack a column fall back to these values.
FISH_SECTIONS = {
    "Fishing Pole Fish": {},
    "Night Market Fish": {"locations": ["Night Market (submarine)"], "time": "5pm – 2am",
                          "seasons": ["Winter"], "weather": "Any"},
    "Legendary Fish": {},
    "Legendary Fish II": {},
    "Crab Pot Fish": {"time": "Anytime", "seasons": list(SEASONS), "weather": "Any"},
}


def parse_locations(raw):
    out = []
    for line in clean(raw, lines=True).split("\n"):
        for part in re.split(r",(?![^()]*\))", line):
            part = part.strip(" ,;")
            if part:
                out.append(part)
    return out


def parse_seasons(raw):
    text = re.sub(r"\([^)]*\)", "", clean(raw))
    text = re.sub(rf"\b(?:{'|'.join(SEASONS)})\s+with\b", "", text)
    found = [s for s in SEASONS if re.search(rf"\b{s}\b", text)]
    if not found and re.search(r"\b(all|any)\b", text, flags=re.I):
        found = list(SEASONS)
    return found


def parse_fish_table(table, defaults, issues, seen, label):
    rows = parse_table(table)
    idx = None
    records = []
    for row in rows:
        if all(c["header"] for c in row):
            if idx is None:
                names = []
                for c in row:
                    names += [clean(c["text"]).lower()] * colspan(c)
                cand = {}
                for i, h in enumerate(names):
                    for key in ("name", "location", "time", "season", "weather", "difficulty"):
                        if h.startswith(key) and key not in cand:
                            cand[key] = i
                if "name" in cand:
                    idx = cand
            continue
        if idx is None:
            continue

        def cell(key):
            i = idx.get(key)
            return row[i]["text"] if i is not None else None

        item = label
        try:
            name = clean(cell("name") or "")
            item = f"{label}: {name or '?'}"
            if not name:
                raise ValueError("row has no name cell")
            if name in seen:
                raise ValueError("duplicate of a fish already parsed from an earlier table")
            loc = cell("location")
            tm = cell("time")
            se = cell("season")
            we = cell("weather")
            di = cell("difficulty")
            difficulty, behavior = None, None
            if di is not None:
                m = re.match(r"(\d+)\s*(.*)$", clean(di))
                if m:
                    difficulty, behavior = int(m.group(1)), m.group(2).strip() or None
            records.append({
                "name": name,
                "locations": parse_locations(loc) if loc is not None else defaults.get("locations", []),
                "time": clean(tm) if tm is not None else defaults.get("time", ""),
                "seasons": parse_seasons(se) if se is not None else defaults.get("seasons", []),
                "weather": (clean(we) or "Any") if we is not None else defaults.get("weather", "Any"),
                "difficulty": difficulty,
                "behavior": behavior,
            })
            seen.add(name)
        except Exception as e:
            issues.append(("fish", item, f"{type(e).__name__}: {e}"))
    if idx is None:
        raise ValueError("no header row with a Name column")
    return records


def scrape_fish(fetcher, issues):
    text = fetcher.get("Fish")
    if text is None:
        issues.append(("fish", "Fish", "page unavailable (see fetch failures)"))
        return []
    fish, seen = [], set()
    wanted = dict(FISH_SECTIONS)
    for sec in sections(text):
        if sec["title"] not in wanted:
            continue
        defaults = wanted.pop(sec["title"])
        try:
            tables = extract_tables(sec["body"])
            if not tables:
                raise ValueError("no table in section")
            fish += parse_fish_table(tables[0], defaults, issues, seen, sec["title"])
        except Exception as e:
            issues.append(("fish", sec["title"], f"{type(e).__name__}: {e}"))
    for missing in wanted:
        issues.append(("fish", missing, "section not found on page"))
    return fish


# --------------------------------------------------------------------------
# Villagers
# --------------------------------------------------------------------------
def parse_villager(name, text):
    m = re.search(r"\{\{\s*Infobox villager", text, flags=re.I)
    if not m:
        raise ValueError("no 'Infobox villager' template")
    depth, i = 0, m.start()
    while i < len(text):
        two = text[i:i + 2]
        if two == "{{":
            depth += 1
            i += 2
        elif two == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                break
        else:
            i += 1
    box = text[m.start():i]
    fields = {k.lower(): v for k, v in re.findall(r"^\|\s*(\w+)\s*=\s*(.*)$", box, flags=re.M)}

    birthday = clean(fields.get("birthday", ""))
    if not re.fullmatch(r"(?:Spring|Summer|Fall|Winter) \d{1,2}", birthday):
        raise ValueError(f"birthday not found or unparseable: {birthday!r}")

    fav = fields.get("favorites", "")
    loves = re.findall(r"\{\{Name\|([^|}]+)", fav) or \
        re.findall(r"\[\[(?!File:)([^\]|]+)", fav)
    loves = list(dict.fromkeys(x.strip() for x in loves))[:8]
    if not loves:
        raise ValueError("no favorites (loves) in infobox")

    address = re.sub(r"\[\[File:HeartIcon[^\]]*\]\]", "hearts", fields.get("address", ""))
    lives_at = clean(address) or clean(fields.get("location", ""))
    if not lives_at:
        raise ValueError("no address/location in infobox")
    return {"name": name, "birthday": birthday, "loves": loves, "lives_at": lives_at}


def scrape_villagers(fetcher, issues):
    text = fetcher.get("Villagers")
    if text is None:
        issues.append(("villagers", "Villagers", "page unavailable (see fetch failures)"))
        return []
    giftable = re.split(r"^==\s*Non-giftable", text, maxsplit=1, flags=re.M)[0]
    names = []
    for line in giftable.splitlines():
        m = re.match(r"File:[^|]+\|\[\[([^\]|]+)", line)
        if m and m.group(1).strip() not in names:
            names.append(m.group(1).strip())
    villagers = []
    for name in names:
        page = fetcher.get(name)
        if page is None:
            issues.append(("villagers", name, "page unavailable (see fetch failures)"))
            continue
        try:
            villagers.append(parse_villager(name, page))
        except Exception as e:
            issues.append(("villagers", name, f"{type(e).__name__}: {e}"))
    return villagers


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_report(path, counts, fetcher, issues):
    lines = [
        "Stardew Valley wiki scrape report",
        f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "",
        "Records written:",
    ]
    lines += [f"  {fname}: {n}" for fname, n in counts.items()]
    lines += [
        "",
        f"Pages requested: {len(fetcher.pages) + len(fetcher.failed)}",
        f"  fetched from wiki: {fetcher.network_fetches}",
        f"  raw-wikitext cache hits: {fetcher.cache_hits}",
        f"  fetch failures: {len(fetcher.failed)}",
        "",
        "Pages:",
    ]
    lines += [f"  {title} [{src}]" for title, src in fetcher.pages]
    lines += ["", f"Pages that failed to fetch ({len(fetcher.failed)}):"]
    lines += [f"  {title}: {reason}" for title, reason in fetcher.failed] or ["  none"]
    lines += ["", f"Rows/sections that failed to parse or were dropped ({len(issues)}):"]
    lines += [f"  [{ds}] {item}: {reason}" for ds, item, reason in issues] or ["  none"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="out", help="output directory (default: out)")
    ap.add_argument("--cache", default=str(Path(__file__).resolve().parent / "cache"),
                    help="raw wikitext cache directory (default: cache/ next to this script)")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    fetcher = Fetcher(Path(args.cache))
    issues = []

    datasets = {
        "crops.json": scrape_crops(fetcher, issues),
        "fish.json": scrape_fish(fetcher, issues),
        "villagers.json": scrape_villagers(fetcher, issues),
    }
    for fname, data in datasets.items():
        write_json(out / fname, data)
    counts = {fname: len(data) for fname, data in datasets.items()}
    write_report(out / "scrape_report.txt", counts, fetcher, issues)
    print(f"wrote {', '.join(f'{k}={v}' for k, v in counts.items())}; "
          f"{len(issues)} parse issues, {len(fetcher.failed)} fetch failures -> {out}/scrape_report.txt")


if __name__ == "__main__":
    main()
