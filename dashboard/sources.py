"""Thin I/O wrappers: MCP client, console fifo writer, read-only file readers."""
import errno
import itertools
import json
import os
import re
import secrets
import shutil
import stat
import struct
import tarfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

import parse

MCP_TIMEOUT = 25
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_rpc_ids = itertools.count(1)
SL_MAX_MANUAL = 10
SL_MAX_AUTO = 3
SL_SEASON_CN = {"spring": "春", "summer": "夏", "fall": "秋", "winter": "冬"}
_BOOKSELLER_POOLS = (
    (0, "春", (11, 12, 21, 22, 25)),
    (1, "夏", (9, 12, 18, 25, 27)),
    (2, "秋", (4, 7, 8, 9, 12, 19, 22, 25)),
    (3, "冬", (5, 11, 12, 19, 22, 24)),
)


def _rotl32(x, r):
    return ((x << r) | (x >> (32 - r))) & 0xFFFFFFFF


def _xxhash32(data, seed=0):
    """Standard xxHash32 returning signed 32-bit int matching .NET XXHash32/Utility.GetDeterministicHashCode."""
    p1, p2, p3, p4, p5 = 0x9E3779B1, 0x85EBCA77, 0xC2B2AE3D, 0x27D4EB2F, 0x165667B1
    n = len(data)
    pos = 0
    if n >= 16:
        v1 = (seed + p1 + p2) & 0xFFFFFFFF
        v2 = (seed + p2) & 0xFFFFFFFF
        v3 = seed & 0xFFFFFFFF
        v4 = (seed - p1) & 0xFFFFFFFF
        limit = n - 16
        while pos <= limit:
            k1, k2, k3, k4 = struct.unpack_from("<4I", data, pos)
            v1 = (_rotl32((v1 + k1 * p2) & 0xFFFFFFFF, 13) * p1) & 0xFFFFFFFF
            v2 = (_rotl32((v2 + k2 * p2) & 0xFFFFFFFF, 13) * p1) & 0xFFFFFFFF
            v3 = (_rotl32((v3 + k3 * p2) & 0xFFFFFFFF, 13) * p1) & 0xFFFFFFFF
            v4 = (_rotl32((v4 + k4 * p2) & 0xFFFFFFFF, 13) * p1) & 0xFFFFFFFF
            pos += 16
        h32 = (_rotl32(v1, 1) + _rotl32(v2, 7) + _rotl32(v3, 12) + _rotl32(v4, 18)) & 0xFFFFFFFF
    else:
        h32 = (seed + p5) & 0xFFFFFFFF
    h32 = (h32 + n) & 0xFFFFFFFF
    while pos <= n - 4:
        k1 = struct.unpack_from("<I", data, pos)[0]
        h32 = (_rotl32((h32 + k1 * p3) & 0xFFFFFFFF, 17) * p4) & 0xFFFFFFFF
        pos += 4
    while pos < n:
        h32 = (_rotl32((h32 + data[pos] * p5) & 0xFFFFFFFF, 11) * p1) & 0xFFFFFFFF
        pos += 1
    h32 ^= h32 >> 15
    h32 = (h32 * p2) & 0xFFFFFFFF
    h32 ^= h32 >> 13
    h32 = (h32 * p3) & 0xFFFFFFFF
    h32 ^= h32 >> 16
    return h32 - 0x100000000 if h32 >= 0x80000000 else h32


def _cs_random_next(seed, max_val):
    """Exact .NET System.Random(seed).Next(max_val) for Stardew Valley RNG."""
    int_min, int_max = -2147483648, 2147483647
    mbig, mseed = 2147483647, 161803398
    seed = int(seed)
    subtraction = int_max if seed == int_min else abs(seed)
    mj = mseed - subtraction
    arr = [0] * 56
    arr[55] = mj
    mk = 1
    for i in range(1, 55):
        ii = (21 * i) % 55
        arr[ii] = mk
        mk = mj - mk
        if mk < 0:
            mk += mbig
        mj = arr[ii]
    for _ in range(4):
        for i in range(1, 56):
            val = arr[i] - arr[1 + (i + 30) % 55]
            if val > int_max:
                val -= 4294967296
            elif val < int_min:
                val += 4294967296
            if val < 0:
                val += mbig
            arr[i] = val
    ret = arr[1] - arr[22]
    if ret == mbig:
        ret -= 1
    if ret < 0:
        ret += mbig
    return int((ret * (1.0 / mbig)) * max_val)


def _sdv_random_seed(a, b=0, c=0, d=0, e=0, use_legacy=False):
    """Mirror StardewValley.Utility.CreateRandomSeed(a, b, c, d, e)."""
    args = [int(x) % 2147483647 for x in (a, b, c, d, e)]
    if use_legacy:
        return sum(args) % 2147483647
    return _xxhash32(struct.pack("<5i", *args), 0)


def compute_bookseller_days(game_id, year, use_legacy=False):
    """Compute exact 2 Bookseller visit days per season for a save's (game_id, year)."""
    gid = int(game_id or 0)
    yr = int(year or 0)
    if gid <= 0 or yr <= 0:
        return {}
    out = {}
    for season_idx, season_cn, pool in _BOOKSELLER_POOLS:
        seed = _sdv_random_seed(yr * 11, gid, season_idx, 0, 0, use_legacy=use_legacy)
        idx = _cs_random_next(seed, len(pool))
        other = (idx + len(pool) // 2) % len(pool)
        out[season_cn] = sorted([pool[idx], pool[other]])
    return out


class SourceError(Exception):
    """A data source failed; the message is Chinese and safe to show verbatim."""


class Config:
    def __init__(self, env=None):
        env = os.environ if env is None else env
        self.password = env.get("DASHBOARD_PASSWORD", "")
        self.mcp_url = env.get("MCP_URL", "http://127.0.0.1:18080/mcp")
        self.mem_dir = env.get("MEM_DIR", "/stardew-mem")
        self.backup_dir = env.get("BACKUP_DIR", "/stardew-mem/backups")
        self.smapi_log = env.get("SMAPI_LOG", "/root/.config/StardewValley/ErrorLogs/SMAPI-latest.txt")
        self.mod_log_dir = env.get("MOD_LOG_DIR", "/content/Stardew Valley/Mods/BlindWhaleFarmer/logs")
        self.saves_dir = env.get("SAVES_DIR", "/root/.config/StardewValley/Saves")
        self.fifo = env.get("FIFO", "/tmp/smapi-console")
        self.host = env.get("DASHBOARD_HOST", "0.0.0.0")
        self.port = int(env.get("DASHBOARD_PORT", "8090") or 8090)


# ---------------------------------------------------------------- MCP

def mcp_call(url, tool, arguments=None, timeout=MCP_TIMEOUT):
    """Call an MCP tool and return its text payload. Raises SourceError with the game's text on failure."""
    payload = {
        "jsonrpc": "2.0",
        "id": next(_rpc_ids),
        "method": "tools/call",
        "params": {"name": tool, "arguments": arguments or {}},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
        method="POST",
    )
    try:
        with _NO_PROXY.open(req, timeout=timeout) as resp:
            body = resp.read(4_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = e.read(200_000).decode("utf-8", "replace")
        try:
            text, _ = parse.mcp_result_text(parse.parse_mcp_response(body))
        except ValueError:
            raise SourceError(f"MCP 服务返回 HTTP {e.code}") from None
        raise SourceError(text) from None
    except (urllib.error.URLError, OSError) as e:
        reason = getattr(e, "reason", e)
        raise SourceError(f"无法连接游戏 MCP 服务（{url}）：{reason}") from None
    try:
        envelope = parse.parse_mcp_response(body)
    except ValueError as e:
        raise SourceError(f"MCP 响应无法解析：{e}") from None
    text, failed = parse.mcp_result_text(envelope)
    if failed:
        raise SourceError(text or "MCP 调用失败")
    return text


def get_settings(mcp_url, timeout=10):
    """GET /settings on the MCP port. Raises SourceError."""
    parts = urllib.parse.urlsplit(mcp_url)
    url = f"{parts.scheme}://{parts.netloc}/settings"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with _NO_PROXY.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read(1_000_000).decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        reason = getattr(e, "reason", e)
        raise SourceError(f"无法读取游戏设置：{reason}") from None
    return data if isinstance(data, dict) else {}


def post_settings(mcp_url, *args, timeout=15, **kwargs):
    """POST /settings on the MCP port. Supports (mcp_url, revision, settings) and (mcp_url, settings, revision='')."""
    revision = kwargs.pop("revision", None)
    settings = kwargs.pop("settings", None)
    if kwargs:
        raise TypeError(f"unexpected keyword arguments: {', '.join(kwargs)}")
    for arg in args:
        if isinstance(arg, dict) and settings is None:
            settings = arg
        elif isinstance(arg, str) and revision is None:
            revision = arg
        else:
            raise TypeError("post_settings expects (mcp_url, revision, settings) or (mcp_url, settings, revision='')")
    parts = urllib.parse.urlsplit(mcp_url)
    url = f"{parts.scheme}://{parts.netloc}/settings"
    body = json.dumps({"revision": revision or "", "settings": settings or {}}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with _NO_PROXY.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read(1_000_000).decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        reason = getattr(e, "reason", e)
        raise SourceError(f"无法更新游戏设置：{reason}") from None
    return data if isinstance(data, dict) else {}


# ---------------------------------------------------------------- console fifo

def fifo_write(path, line):
    """Write one line to the console fifo without ever blocking. Raises SourceError."""
    if "\n" in line or "\r" in line:
        raise SourceError("命令不能包含换行")
    try:
        mode = os.stat(path).st_mode
    except OSError:
        raise SourceError(f"控制台 FIFO 不存在：{path}") from None
    if not stat.S_ISFIFO(mode):
        raise SourceError(f"{path} 不是 FIFO，已拒绝写入")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_NONBLOCK)
    except OSError as e:
        if e.errno == errno.ENXIO:
            raise SourceError("控制台 FIFO 没有读取端（游戏可能没在运行）") from None
        raise SourceError(f"无法打开控制台 FIFO：{e.strerror}") from None
    try:
        os.write(fd, (line + "\n").encode("utf-8"))
    except BlockingIOError:
        raise SourceError("控制台 FIFO 已满，请稍后再试") from None
    except OSError as e:
        raise SourceError(f"写入控制台 FIFO 失败：{e.strerror}") from None
    finally:
        os.close(fd)


# ---------------------------------------------------------------- file readers (never raise)

def read_text(path, max_bytes=1_000_000):
    try:
        with open(path, "rb") as f:
            return f.read(max_bytes).decode("utf-8", "replace")
    except OSError:
        return ""


def tail_lines(path, n, max_bytes=262_144):
    """Last n lines of a possibly large file; [] when missing."""
    try:
        with open(path, "rb") as f:
            size = f.seek(0, os.SEEK_END)
            start = max(0, size - max_bytes)
            f.seek(start)
            data = f.read(max_bytes).decode("utf-8", "replace")
    except OSError:
        return []
    lines = data.splitlines()
    if start > 0 and lines:
        lines = lines[1:]
    return lines[-n:] if n else lines


def latest_file(directory, prefix, suffix):
    """Path of the lexicographically newest `prefix*suffix` file in directory, or None."""
    try:
        names = [n for n in os.listdir(directory) if n.startswith(prefix) and n.endswith(suffix)]
    except OSError:
        return None
    return os.path.join(directory, max(names)) if names else None


def read_memory(mem_dir):
    return read_text(os.path.join(mem_dir, "memory", "memory.md")).strip()


def read_memory_json(mem_dir):
    path = os.path.join(mem_dir, "memory", "memory.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    for k in ("facts", "prefs", "todos", "notes"):
        if not isinstance(data.get(k), list):
            data[k] = []
    return data


def write_memory_json(mem_dir, data):
    mem_path = os.path.join(mem_dir, "memory", "memory.json")
    os.makedirs(os.path.dirname(mem_path), exist_ok=True)
    tmp = mem_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, mem_path)


def read_powersave_state(smapi_log):
    """Infer ALOS idle power-save state from recent SMAPI log lines."""
    lines = tail_lines(smapi_log, 400)
    for ln in reversed(lines):
        if "进入空闲省电模式" in ln:
            return True
        if "退出空闲省电模式" in ln or "空闲省电已手动关闭" in ln:
            return False
    return None


def read_last_state(mem_dir):
    return read_text(os.path.join(mem_dir, ".last_state"), 200).strip()


def read_token_budget(mem_dir):
    path = os.path.join(mem_dir, "token-budget.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def read_journal(mem_dir, limit=5):
    directory = os.path.join(mem_dir, "memory", "journal")
    try:
        names = sorted((n for n in os.listdir(directory) if re.fullmatch(r"journal-\d{4}-\d{2}\.md", n)),
                       reverse=True)
    except OSError:
        return []
    entries = []
    for name in names:
        entries.extend(parse.parse_journal(read_text(os.path.join(directory, name)), limit))
        if len(entries) >= limit:
            break
    return entries[:limit]


_SMAPI_CHAT_CACHE = {}
_TRANSCRIPT_CHAT_CACHE = {}
_GAME_TAG_RE = re.compile(r"^\[(第\d+年[春夏秋冬]\d+日)\s+(\d{2}):(\d{2})\]$")


def _transcript_chats_by_game_day(mod_log_dir):
    """Scan mod_log_dir for transcript-*.log and return {game_day: [(game_min, gtag, spk, text), ...]}."""
    by_day = {}
    if not mod_log_dir or not os.path.isdir(mod_log_dir):
        return by_day
    try:
        names = sorted(n for n in os.listdir(mod_log_dir) if n.startswith("transcript-") and n.endswith(".log"))
    except OSError:
        return by_day
    for name in names:
        p = os.path.join(mod_log_dir, name)
        try:
            st = os.stat(p)
        except OSError:
            continue
        key = (p, st.st_size, st.st_mtime_ns)
        grouped = _TRANSCRIPT_CHAT_CACHE.get(key)
        if grouped is None:
            text = read_text(p, max_bytes=8_000_000)
            grouped = {}
            if text:
                for gday, gmin, gtag, spk, body in parse.parse_transcript_chats(text.splitlines()):
                    grouped.setdefault(gday, []).append((gmin, gtag, spk, body))
            _TRANSCRIPT_CHAT_CACHE[key] = grouped
        for gday, items in grouped.items():
            by_day.setdefault(gday, []).extend(items)
    return by_day


def _interpolate_real_sec(gmin, anchors):
    """Interpolate real-world seconds from sorted [(game_min, real_sec), ...] anchors."""
    if len(anchors) == 1:
        a_min, a_sec = anchors[0]
        return max(0, min(86399, int(round(a_sec + (gmin - a_min) * 0.7))))
    if gmin <= anchors[0][0]:
        a_min, a_sec = anchors[0]
        return max(0, min(86399, int(round(a_sec + (gmin - a_min) * 0.7))))
    if gmin >= anchors[-1][0]:
        a_min, a_sec = anchors[-1]
        return max(0, min(86399, int(round(a_sec + (gmin - a_min) * 0.7))))
    for i in range(len(anchors) - 1):
        m0, s0 = anchors[i]
        m1, s1 = anchors[i + 1]
        if m0 <= gmin <= m1:
            if m1 == m0:
                return s0
            ratio = (gmin - m0) / (m1 - m0)
            return max(0, min(86399, int(round(s0 + ratio * (s1 - s0)))))
    return anchors[-1][1]


def _smapi_chat_by_date(smapi_log):
    """Scan SMAPI ErrorLogs and return {date_str: [chat_line, ...]} with mtime+size caching."""
    by_date = {}
    if not smapi_log:
        return by_date
    err_dir = os.path.dirname(smapi_log)
    try:
        names = sorted(
            n for n in os.listdir(err_dir)
            if n == "SMAPI-latest.txt" or re.fullmatch(r"chat-src-\d{8}-\d{6}\.txt", n)
        )
    except OSError:
        return by_date
    for name in names:
        p = os.path.join(err_dir, name)
        try:
            st = os.stat(p)
        except OSError:
            continue
        key = (p, st.st_size, st.st_mtime_ns)
        grouped = _SMAPI_CHAT_CACHE.get(key)
        if grouped is None:
            text = read_text(p, max_bytes=2_000_000)
            grouped = {}
            if text:
                mt_dt = datetime.fromtimestamp(st.st_mtime)
                mt_sec = mt_dt.hour * 3600 + mt_dt.minute * 60 + mt_dt.second
                for ln in parse.parse_smapi_chat_dated(text.splitlines(), mt_dt.strftime("%Y-%m-%d"), end_sec=mt_sec):
                    grouped.setdefault(ln[:10], []).append(ln)
            _SMAPI_CHAT_CACHE[key] = grouped
        for dt, lns in grouped.items():
            by_date.setdefault(dt, []).extend(lns)
    return by_date


def list_chat_dates(mem_dir, smapi_log=None):
    """Return sorted unique YYYY-MM-DD dates (newest first) that actually have chat messages."""
    dates = set()
    for sub in ("", "done"):
        d = os.path.join(mem_dir, "chat-logs", sub)
        try:
            for name in os.listdir(d):
                m = re.fullmatch(r"chat-(\d{4}-\d{2}-\d{2})\.log", name)
                if not m:
                    continue
                p = os.path.join(d, name)
                try:
                    if os.stat(p).st_size > 0 and read_text(p).strip():
                        dates.add(m.group(1))
                except OSError:
                    pass
        except OSError:
            pass
    dates.update(_smapi_chat_by_date(smapi_log).keys())
    return sorted(dates, reverse=True)


def read_chat_log(mem_dir, date_str, smapi_log=None, mod_log_dir=None):
    """Merge done/, active chat-DATE.log, SMAPI ErrorLogs, and anchored transcript chats chronologically."""
    raw = []
    for sub in ("done", ""):
        path = os.path.join(mem_dir, "chat-logs", sub, f"chat-{date_str}.log")
        text = read_text(path)
        if not text:
            continue
        for ln in text.splitlines():
            s = ln.strip()
            if s:
                raw.append(s)

    if smapi_log:
        raw.extend(_smapi_chat_by_date(smapi_log).get(date_str, []))

    if mod_log_dir:
        anchors_by_day = {}
        for s in raw:
            m = re.match(r"^\d{4}-\d{2}-\d{2}\s+(\d{2}:\d{2}:\d{2})\s+(\[[^\]]+\])\s+", s)
            if not m:
                continue
            gm = _GAME_TAG_RE.match(m.group(2))
            if not gm:
                continue
            hh, mm, ss = (int(x) for x in m.group(1).split(":"))
            gmin = int(gm.group(2)) * 60 + int(gm.group(3))
            anchors_by_day.setdefault(gm.group(1), []).append((gmin, hh * 3600 + mm * 60 + ss))
        if anchors_by_day:
            trans_by_day = _transcript_chats_by_game_day(mod_log_dir)
            for gday, anchors in anchors_by_day.items():
                anchors.sort()
                for gmin, gtag, spk, body in trans_by_day.get(gday, []):
                    rsec = _interpolate_real_sec(gmin, anchors)
                    rh, rem = divmod(rsec, 3600)
                    rm, rs = divmod(rem, 60)
                    raw.append(f"{date_str} {rh:02d}:{rm:02d}:{rs:02d} {gtag} {spk}: {body}")

    # Sort chronologically by HH:MM:SS and deduplicate same speaker within 20s (preferring full message & [第X年...] tag)
    parsed = []
    for idx, s in enumerate(raw):
        m = re.match(r"^(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})(?:\s+(\[[^\]]+\]))?\s+([^:：]+)\s*[:：]\s*(.+)$", s)
        if m:
            hh, mm, ss = (int(x) for x in m.group(2).split(":"))
            sec = hh * 3600 + mm * 60 + ss
            tag = m.group(3) or ""
            spk = m.group(4).strip()
            norm = " ".join(m.group(5).split())
            parsed.append((sec, -len(norm), -(1 if tag else 0), idx, m.group(1), m.group(2), tag, spk, norm, s))
        else:
            parsed.append((999999, 0, 0, idx, "", "", "", "", s, s))

    parsed.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    out = []
    kept = []  # [sec, spk, norm, tag, out_index]
    for sec, _nl, _nt, _idx, dt_s, ts_s, tag, spk, norm, s in parsed:
        if not dt_s:
            out.append(s)
            continue
        matched = None
        for item in reversed(kept):
            if sec - item[0] > 20:
                break
            if item[1] != spk:
                continue
            prev_norm = item[2]
            if norm == prev_norm or (min(len(norm), len(prev_norm)) >= 6 and (norm.startswith(prev_norm) or prev_norm.startswith(norm))):
                matched = item
                break
        if matched is not None:
            if len(norm) > len(matched[2]):
                use_tag = tag or matched[3]
                prefix = f"{dt_s} {ts_s}" + (f" {use_tag}" if use_tag else "")
                out[matched[4]] = f"{prefix} {spk}: {norm}"
                matched[2] = norm
                matched[3] = use_tag
            elif tag and not matched[3]:
                out[matched[4]] = f"{dt_s} {ts_s} {tag} {spk}: {matched[2]}"
                matched[3] = tag
            continue
        kept.append([sec, spk, norm, tag, len(out)])
        out.append(s)
    return out


def read_transcript(mod_log_dir, limit=30):
    path = latest_file(mod_log_dir, "transcript-", ".log")
    if not path:
        return None, []
    return os.path.basename(path), parse.filter_transcript(tail_lines(path, 2000), limit)


def read_transcript_events(mod_log_dir, limit=60):
    path = latest_file(mod_log_dir, "transcript-", ".log")
    if not path:
        return None, [], []
    raw_tail = tail_lines(path, 3500, max_bytes=524_288)
    lines = parse.filter_transcript(raw_tail, limit)
    events = parse.parse_thought_events(raw_tail, limit)
    return os.path.basename(path), lines, events


def list_backups(backup_dir):
    out = []
    try:
        names = os.listdir(backup_dir)
    except OSError:
        return out
    for name in names:
        if not re.fullmatch(r"stardew-saves-\d{8}-\d{6}\.tgz", name):
            continue
        try:
            st = os.stat(os.path.join(backup_dir, name))
        except OSError:
            continue
        mtime = datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(timespec="seconds")
        out.append({"file": name, "bytes": st.st_size, "mtime": mtime})
    out.sort(key=lambda b: b["file"], reverse=True)
    return out


def resolve_backup_path(backup_dir, filename):
    """Validate backup filename and return its safe realpath inside backup_dir, or None."""
    if not isinstance(filename, str) or not re.fullmatch(r"stardew-saves-\d{8}-\d{6}\.tgz", filename):
        return None
    base = os.path.realpath(backup_dir)
    target = os.path.realpath(os.path.join(base, filename))
    try:
        if os.path.commonpath([base, target]) != base:
            return None
    except ValueError:
        return None
    return target if os.path.isfile(target) else None


def list_saves(saves_dir):
    """Return valid save folder names sorted by newest SaveGameInfo/dir mtime first."""
    found = []
    try:
        entries = list(os.scandir(saves_dir))
    except OSError:
        return []
    for entry in entries:
        if not entry.is_dir():
            continue
        name = entry.name
        info_path = os.path.join(entry.path, "SaveGameInfo")
        main_path = os.path.join(entry.path, name)
        if not (os.path.isfile(info_path) or os.path.isfile(main_path)):
            continue
        try:
            target = info_path if os.path.isfile(info_path) else entry.path
            mtime = os.stat(target).st_mtime
        except OSError:
            mtime = 0.0
        found.append((mtime, name))
    found.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [name for _, name in found]


def file_size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def read_lines_from(path, offset, max_bytes=32768):
    """Read non-empty lines appended after byte offset (handles log truncation)."""
    try:
        with open(path, "rb") as f:
            size = f.seek(0, os.SEEK_END)
            start = max(0, size - max_bytes) if offset < 0 or offset > size else offset
            f.seek(start)
            text = f.read(max_bytes).decode("utf-8", "replace")
    except OSError:
        return []
    return [ln.rstrip("\r") for ln in text.splitlines() if ln.strip()]


# ---------------------------------------------------------------- Quick SL slots

def sl_dir(mem_dir):
    return os.path.join(mem_dir, "sl-slots")


def read_save_game_day(saves_dir, save_name):
    """Read <year>/<currentSeason>/<dayOfMonth> from SaveGameInfo as e.g. '4年秋17日'."""
    if not saves_dir or not save_name:
        return ""
    info_path = os.path.join(saves_dir, save_name, "SaveGameInfo")
    text = read_text(info_path, max_bytes=300_000)
    if not text:
        return ""
    ym = re.search(r"<year>(\d+)</year>", text)
    sm = re.search(r"<currentSeason>([a-z]+)</currentSeason>", text)
    dm = re.search(r"<dayOfMonth>(\d+)</dayOfMonth>", text)
    if not (ym and sm and dm):
        return ""
    season_cn = SL_SEASON_CN.get(sm.group(1).lower())
    if not season_cn:
        return ""
    return f"{ym.group(1)}年{season_cn}{dm.group(1)}日"


def is_mid_save(smapi_log):
    """Return True if SMAPI log indicates an overnight SaveGame.Save() is currently in progress."""
    lines = tail_lines(smapi_log, 20)
    before_idx = -1
    after_idx = -1
    for i, ln in enumerate(lines):
        if "Context: before save." in ln or "SaveGame.Save() called." in ln:
            before_idx = i
        if "Context: after save" in ln or "SaveGame.Save() completed" in ln:
            after_idx = i
    return before_idx > after_idx


def _load_sl_index(sl_root):
    idx_path = os.path.join(sl_root, "index.json")
    try:
        with open(idx_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    items = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        fname = str(item.get("file") or "").strip()
        if not fname or "/" in fname or "\\" in fname or ".." in fname:
            continue
        arc_path = os.path.join(sl_root, fname)
        if not os.path.isfile(arc_path):
            continue
        if not item.get("bytes"):
            try:
                item["bytes"] = os.path.getsize(arc_path)
            except OSError:
                pass
        items.append(item)
    items.sort(key=lambda x: (str(x.get("createdAt") or ""), str(x.get("id") or "")), reverse=True)
    return items


def _save_sl_index(sl_root, items):
    os.makedirs(sl_root, exist_ok=True)
    idx_path = os.path.join(sl_root, "index.json")
    tmp = idx_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    os.replace(tmp, idx_path)


def list_sl_slots(mem_dir):
    return _load_sl_index(sl_dir(mem_dir))


def create_sl_slot(mem_dir, saves_dir, save_name, note="", auto=False):
    """Archive <saves_dir>/<save_name> into <mem_dir>/sl-slots/ and prune excess slots."""
    save_name = str(save_name or "").strip()
    if not save_name or "/" in save_name or "\\" in save_name or ".." in save_name:
        raise SourceError("存档名无效")
    save_path = os.path.join(saves_dir, save_name)
    if not os.path.isdir(save_path) or not (
        os.path.isfile(os.path.join(save_path, "SaveGameInfo"))
        or os.path.isfile(os.path.join(save_path, save_name))
    ):
        raise SourceError(f"找不到有效存档目录：{save_name}")

    sl_root = sl_dir(mem_dir)
    os.makedirs(sl_root, exist_ok=True)
    slot_id = f"sl-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"
    filename = slot_id + ".tgz"
    final_path = os.path.join(sl_root, filename)
    tmp_path = final_path + ".tmp"
    try:
        with tarfile.open(tmp_path, "w:gz") as tf:
            tf.add(save_path, arcname=save_name)
        os.replace(tmp_path, final_path)
    except OSError as e:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass
        raise SourceError(f"打包存档失败：{e.strerror or e}") from None

    entry = {
        "id": slot_id,
        "file": filename,
        "save": save_name,
        "note": str(note or "").strip()[:60],
        "gameDay": read_save_game_day(saves_dir, save_name),
        "createdAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "bytes": os.path.getsize(final_path),
        "auto": bool(auto),
    }

    items = [entry] + _load_sl_index(sl_root)
    manual_kept = []
    auto_kept = []
    pruned = []
    for it in items:
        if it.get("auto"):
            if len(auto_kept) < SL_MAX_AUTO:
                auto_kept.append(it)
            else:
                pruned.append(it)
        else:
            if len(manual_kept) < SL_MAX_MANUAL:
                manual_kept.append(it)
            else:
                pruned.append(it)
    kept = manual_kept + auto_kept
    kept.sort(key=lambda x: (str(x.get("createdAt") or ""), str(x.get("id") or "")), reverse=True)
    _save_sl_index(sl_root, kept)
    for old in pruned:
        try:
            os.remove(os.path.join(sl_root, old["file"]))
        except OSError:
            pass
    return entry, kept


def delete_sl_slot(mem_dir, slot_id):
    slot_id = str(slot_id or "").strip()
    sl_root = sl_dir(mem_dir)
    items = _load_sl_index(sl_root)
    target = next((it for it in items if it.get("id") == slot_id), None)
    if target is None:
        raise SourceError("找不到该 SL 存档点")
    kept = [it for it in items if it.get("id") != slot_id]
    _save_sl_index(sl_root, kept)
    try:
        os.remove(os.path.join(sl_root, target["file"]))
    except OSError:
        pass
    return kept


def restore_sl_slot(mem_dir, saves_dir, slot_id):
    """Safely extract SL slot .tgz and atomically swap <saves_dir>/<save_name>."""
    slot_id = str(slot_id or "").strip()
    sl_root = sl_dir(mem_dir)
    items = _load_sl_index(sl_root)
    target = next((it for it in items if it.get("id") == slot_id), None)
    if target is None:
        raise SourceError("找不到该 SL 存档点")
    save_name = str(target.get("save") or "").strip()
    if not save_name or "/" in save_name or "\\" in save_name or ".." in save_name:
        raise SourceError("存档点记录异常：存档名无效")
    arc_path = os.path.join(sl_root, target["file"])
    if not os.path.isfile(arc_path):
        raise SourceError("存档压缩包已丢失")

    stage = os.path.join(saves_dir, f".sl-stage-{secrets.token_hex(4)}")
    prev = os.path.join(saves_dir, f".sl-prev-{secrets.token_hex(4)}")
    live = os.path.join(saves_dir, save_name)
    os.makedirs(stage, exist_ok=True)
    try:
        with tarfile.open(arc_path, "r:gz") as tf:
            members = tf.getmembers()
            for m in members:
                if not (m.isfile() or m.isdir()):
                    raise SourceError(f"存档包包含不安全条目类型：{m.name}")
                norm = m.name.replace("\\", "/").lstrip("./")
                if m.name.startswith("/") or m.name.startswith("\\") or ".." in norm.split("/"):
                    raise SourceError(f"存档包路径不安全：{m.name}")
                if norm != save_name and not norm.startswith(save_name + "/"):
                    raise SourceError(f"存档包内容不属于 {save_name}：{m.name}")
            if hasattr(tarfile, "data_filter"):
                tf.extractall(stage, filter="data")
            else:
                tf.extractall(stage)

        staged_save = os.path.join(stage, save_name)
        info_f = os.path.join(staged_save, "SaveGameInfo")
        main_f = os.path.join(staged_save, save_name)
        has_valid = (
            (os.path.isfile(info_f) and os.path.getsize(info_f) > 0)
            or (os.path.isfile(main_f) and os.path.getsize(main_f) > 0)
        )
        if not os.path.isdir(staged_save) or not has_valid:
            raise SourceError("解压后的存档文件不完整，已取消恢复")

        moved_live = False
        if os.path.exists(live):
            os.rename(live, prev)
            moved_live = True
        try:
            os.rename(staged_save, live)
        except OSError as e:
            if moved_live and os.path.exists(prev) and not os.path.exists(live):
                try:
                    os.rename(prev, live)
                except OSError:
                    pass
            raise SourceError(f"替换主存档失败：{e.strerror or e}") from None
        return target
    except tarfile.TarError as e:
        raise SourceError(f"存档压缩包损坏：{e}") from None
    finally:
        shutil.rmtree(stage, ignore_errors=True)
        shutil.rmtree(prev, ignore_errors=True)


# ---------------------------------------------------------------- save progress (XML)

def _norm_qid(raw):
    s = str(raw or "").strip()
    if not s:
        return ""
    if s.startswith("(") and ")" in s:
        return s
    return f"(O){s}"


def _int_text(el, default=0):
    if el is None or el.text is None:
        return default
    try:
        return int(el.text.strip())
    except ValueError:
        return default


def get_save_sig(saves_dir, save_name=None):
    saves = list_saves(saves_dir)
    if not saves:
        return None
    target = save_name if (save_name and save_name in saves) else saves[0]
    main_file = os.path.join(saves_dir, target, target)
    if not os.path.isfile(main_file):
        return None
    try:
        st = os.stat(main_file)
        return (target, main_file, st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _parse_farmer_node(f, is_host):
    uid = (f.findtext("UniqueMultiplayerID") or "").strip()
    name = (f.findtext("name") or "").strip()

    shipped = []
    el_ship = f.find("basicShipped")
    if el_ship is not None:
        for item in el_ship.findall("item"):
            k = item.findtext("./key/string")
            v = _int_text(item.find("./value/int"), 0)
            if k and v > 0:
                shipped.append(_norm_qid(k))

    fish = {}
    el_fish = f.find("fishCaught")
    if el_fish is not None:
        for item in el_fish.findall("item"):
            k = item.findtext("./key/string")
            ints = [_int_text(x, 0) for x in item.findall("./value/ArrayOfInt/int")]
            if k and ints:
                fish[_norm_qid(k)] = ints[:2]

    cooked = {}
    el_cook = f.find("recipesCooked")
    if el_cook is not None:
        for item in el_cook.findall("item"):
            k = item.findtext("./key/string")
            v = _int_text(item.find("./value/int"), 0)
            if k and v > 0:
                cooked[_norm_qid(k)] = v

    cooking_recipes = []
    el_cr = f.find("cookingRecipes")
    if el_cr is not None:
        for item in el_cr.findall("item"):
            k = item.findtext("./key/string")
            if k:
                cooking_recipes.append(k)

    crafting_recipes = {}
    el_crf = f.find("craftingRecipes")
    if el_crf is not None:
        for item in el_crf.findall("item"):
            k = item.findtext("./key/string")
            v = _int_text(item.find("./value/int"), 0)
            if k:
                crafting_recipes[k] = v

    arch = {}
    el_arch = f.find("archaeologyFound")
    if el_arch is not None:
        for item in el_arch.findall("item"):
            k = item.findtext("./key/string")
            ints = [_int_text(x, 0) for x in item.findall("./value/ArrayOfInt/int")]
            if k and ints and ints[0] > 0:
                arch[_norm_qid(k)] = ints[0]

    minerals = {}
    el_min = f.find("mineralsFound")
    if el_min is not None:
        for item in el_min.findall("item"):
            k = item.findtext("./key/string")
            v = _int_text(item.find("./value/int"), 0)
            if k and v > 0:
                minerals[_norm_qid(k)] = v

    friendship = {}
    el_fr = f.find("friendshipData")
    if el_fr is not None:
        for item in el_fr.findall("item"):
            k = item.findtext("./key/string")
            fr = item.find("./value/Friendship")
            if k and fr is not None:
                pts = _int_text(fr.find("Points"), 0)
                friendship[k] = {
                    "points": pts,
                    "hearts": pts // 250,
                    "giftsThisWeek": _int_text(fr.find("GiftsThisWeek"), 0),
                    "giftsToday": _int_text(fr.find("GiftsToday"), 0),
                }

    skills = {
        "farming": _int_text(f.find("farmingLevel"), 0),
        "fishing": _int_text(f.find("fishingLevel"), 0),
        "foraging": _int_text(f.find("foragingLevel"), 0),
        "mining": _int_text(f.find("miningLevel"), 0),
        "combat": _int_text(f.find("combatLevel"), 0),
    }
    xp_raw = [_int_text(x, 0) for x in f.findall("./experiencePoints/int")]
    xp = (xp_raw + [0, 0, 0, 0, 0])[:5]
    professions = [_int_text(x, -1) for x in f.findall("./professions/int")]
    professions = [p for p in professions if p >= 0]
    mastery_exp = 0
    mastery_spent = 0
    mastery_unlocked = []
    for item in f.findall("./stats/Values/item"):
        k = (item.findtext("./key/string") or "").strip()
        if not k:
            continue
        v_el = item.find("./value/unsignedInt")
        if v_el is None:
            v_el = item.find("./value/int")
        val = _int_text(v_el, 0)
        if k == "MasteryExp":
            mastery_exp = val
        elif k == "masteryLevelsSpent":
            mastery_spent = val
        elif k.startswith("mastery_") and val > 0:
            try:
                idx = int(k.split("_", 1)[1])
                if 0 <= idx <= 4:
                    mastery_unlocked.append(idx)
            except ValueError:
                pass
    mastery_unlocked.sort()

    stardrop_keys = {"CF_Fair", "CF_Mines", "CF_Spouse", "CF_Sewer", "CF_Statue", "CF_Fish", "museumComplete"}
    stardrops = sorted({e.text.strip() for e in f.findall("./mailReceived/string") if e.text and e.text.strip() in stardrop_keys})

    return {
        "uid": uid,
        "name": name,
        "isHost": is_host,
        "basicShipped": shipped,
        "fishCaught": fish,
        "recipesCooked": cooked,
        "cookingRecipes": cooking_recipes,
        "craftingRecipes": crafting_recipes,
        "archaeologyFound": arch,
        "mineralsFound": minerals,
        "friendship": friendship,
        "skills": skills,
        "xp": xp,
        "professions": professions,
        "mastery": {"exp": mastery_exp, "spent": mastery_spent, "unlocked": mastery_unlocked},
        "hasSpecialCharm": (f.findtext("hasSpecialCharm") or "").strip().lower() == "true",
        "stardrops": stardrops,
    }


def read_save_progress(saves_dir, save_name=None):
    """Parse save XML to extract all players' collection/friendship progress + shared museum & buildings."""
    sig = get_save_sig(saves_dir, save_name)
    if sig is None:
        raise SourceError("未找到可用的游戏存档文件")
    target, main_file, _, _ = sig
    try:
        st = os.stat(main_file)
        root = ET.parse(main_file).getroot()
    except (OSError, ET.ParseError) as e:
        raise SourceError(f"读取存档进度失败：{e}") from None

    players = []
    seen = set()
    candidates = []
    host = root.find("player")
    if host is not None:
        candidates.append((True, host))
    for fh in root.findall("./farmhands/Farmer"):
        candidates.append((False, fh))
    for fh in root.findall(".//indoors/farmhand"):
        candidates.append((False, fh))

    for is_host, node in candidates:
        uid = (node.findtext("UniqueMultiplayerID") or "").strip()
        name = (node.findtext("name") or "").strip()
        if not name or (uid and uid in seen):
            continue
        if uid:
            seen.add(uid)
        parsed = _parse_farmer_node(node, is_host)
        # Filter out untouched default placeholder slot
        if (
            not is_host
            and name == "名字"
            and not parsed["basicShipped"]
            and not parsed["fishCaught"]
            and not parsed["archaeologyFound"]
            and not parsed["mineralsFound"]
        ):
            continue
        players.append(parsed)

    players.sort(key=lambda p: (1 if p["isHost"] else 0, p["name"]))

    museum_donated = []
    xsi_type = "{http://www.w3.org/2001/XMLSchema-instance}type"
    for loc in root.iter("GameLocation"):
        if loc.attrib.get(xsi_type) == "LibraryMuseum":
            mp = loc.find("museumPieces")
            if mp is not None:
                for item in mp.findall("item"):
                    val = item.findtext("./value/string")
                    if val:
                        museum_donated.append(_norm_qid(val))
            break

    farm_buildings = {}
    for loc in root.iter("GameLocation"):
        if loc.attrib.get(xsi_type) == "Farm":
            bs = loc.find("buildings")
            if bs is not None:
                for b in bs.findall("Building"):
                    bt = (b.findtext("buildingType") or "").strip()
                    if bt:
                        farm_buildings[bt] = farm_buildings.get(bt, 0) + 1
            break

    golden_walnuts = _int_text(root.find("goldenWalnutsFound"), 0)
    collected_nuts = [e.text.strip() for e in root.findall("./collectedNutTracker/string") if e.text and e.text.strip()]
    host_mails = {e.text.strip() for e in (host.findall("./mailReceived/string") if host is not None else []) if e.text}
    cc_completed = "ccIsComplete" in host_mails
    joja_member = "JojaMember" in host_mails
    daily_luck = None
    dl_raw = (root.findtext("dailyLuck") or "").strip()
    if dl_raw:
        try:
            daily_luck = round(float(dl_raw), 3)
        except ValueError:
            daily_luck = None

    which_farm = (root.findtext("whichFarm") or "0").strip()
    game_day = read_save_game_day(saves_dir, target)
    game_id = _int_text(root.find("uniqueIDForThisGame"), 0)
    use_legacy = (root.findtext("useLegacyRandom") or "").strip().lower() == "true"
    year = _int_text(root.find("year"), 0)
    if year <= 0 and game_day:
        ym = re.match(r"(\d+)年", game_day)
        if ym:
            year = int(ym.group(1))
    bookseller_days = compute_bookseller_days(game_id, year, use_legacy=use_legacy) if (game_id > 0 and year > 0) else {}

    return {
        "saveName": target,
        "gameDay": game_day,
        "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        "players": players,
        "museumDonated": museum_donated,
        "farmBuildings": farm_buildings,
        "farmType": which_farm,
        "gameId": game_id,
        "useLegacyRandom": use_legacy,
        "booksellerDays": bookseller_days,
        "goldenWalnutsFound": golden_walnuts,
        "collectedNutTracker": collected_nuts,
        "ccCompleted": cc_completed,
        "jojaMember": joja_member,
        "dailyLuck": daily_luck,
    }


# ---------------------------------------------------------------- Phase 2: Farm Map & Chest Rules

CHEST_GROUPS = [
    {"id": "grp:crops", "label": "农作物与花", "color": "#4cc38a", "desc": "蔬菜、水果与各类花朵", "children": ["crops_veg", "crops_fruit", "flowers"]},
    {"id": "grp:seeds", "label": "种子与肥料", "color": "#94c949", "desc": "农作物种子、树苗与肥料", "children": ["seeds", "fertilizer"]},
    {"id": "grp:animal", "label": "动物与工匠", "color": "#e8d26b", "desc": "动物产品、工匠物品与树液制品", "children": ["animal_raw", "artisan", "syrup"]},
    {"id": "grp:cooking", "label": "料理与食材", "color": "#e57f5b", "desc": "成品烹饪料理与烹饪食材", "children": ["cooking", "ingredients"]},
    {"id": "grp:fish", "label": "鱼与海产", "color": "#4da3e8", "desc": "可钓鱼类、蟹笼海产、贝壳、鱼籽与藻类", "children": ["fish", "crab_sea"]},
    {"id": "grp:tackle", "label": "鱼饵与渔具", "color": "#6f92e8", "desc": "鱼饵与浮标渔具", "children": ["bait", "tackle"]},
    {"id": "grp:resources", "label": "资源与矿石", "color": "#9aa8b8", "desc": "矿石、矿锭、煤炭、木材、石头、电池等基础资源", "children": ["ores_bars", "building_res"]},
    {"id": "grp:crafting", "label": "机器与制作", "color": "#b38d66", "desc": "加工机器、洒水器、炸弹、围栏与制作物品", "children": ["machines", "crafting"]},
    {"id": "grp:minerals", "label": "宝石矿物与古物", "color": "#b57ee8", "desc": "宝石、矿物、晶球盲盒与博物馆古物", "children": ["gems", "minerals", "artifacts"]},
    {"id": "grp:monster", "label": "怪物战利品", "color": "#b8648f", "desc": "史莱姆泥、蝙蝠翅膀、精华等怪物掉落", "children": ["monster_loot"]},
    {"id": "grp:forage", "label": "野外采集", "color": "#6eb86e", "desc": "四季野菜、蘑菇、树液、苔藓等采集物", "children": ["forage"]},
    {"id": "grp:gear", "label": "装备与穿戴", "color": "#7b8fd9", "desc": "工具武器、饰品、戒指、鞋子与服饰帽子", "children": ["tools_weapons", "trinkets", "rings", "boots", "clothing"]},
    {"id": "grp:misc", "label": "杂项", "color": "#8f7bd9", "desc": "家具地板、书籍、珍品与垃圾", "children": ["furniture", "books", "special_misc", "trash"]},
]

CHEST_BUCKETS = [
    {"id": "crops_veg", "label": "蔬菜", "color": "#4cc38a", "group": "grp:crops"},
    {"id": "crops_fruit", "label": "水果", "color": "#e87e49", "group": "grp:crops"},
    {"id": "flowers", "label": "花", "color": "#e875b4", "group": "grp:crops"},
    {"id": "seeds", "label": "种子", "color": "#94c949", "group": "grp:seeds"},
    {"id": "fertilizer", "label": "肥料", "color": "#75b33d", "group": "grp:seeds"},
    {"id": "animal_raw", "label": "动物产品", "color": "#e8d26b", "group": "grp:animal"},
    {"id": "artisan", "label": "工匠物品", "color": "#d99848", "group": "grp:animal"},
    {"id": "syrup", "label": "树液制品", "color": "#c27d38", "group": "grp:animal"},
    {"id": "cooking", "label": "烹饪", "color": "#e57f5b", "group": "grp:cooking"},
    {"id": "ingredients", "label": "食材", "color": "#d99a73", "group": "grp:cooking"},
    {"id": "fish", "label": "鱼", "color": "#4da3e8", "group": "grp:fish"},
    {"id": "crab_sea", "label": "蟹笼与海产", "color": "#49c5d9", "group": "grp:fish"},
    {"id": "bait", "label": "鱼饵", "color": "#6f92e8", "group": "grp:tackle"},
    {"id": "tackle", "label": "渔具", "color": "#5b7ad1", "group": "grp:tackle"},
    {"id": "ores_bars", "label": "矿石与矿锭", "color": "#9aa8b8", "group": "grp:resources"},
    {"id": "building_res", "label": "建材资源", "color": "#a89882", "group": "grp:resources"},
    {"id": "machines", "label": "加工机器", "color": "#b38d66", "group": "grp:crafting"},
    {"id": "crafting", "label": "制作物品", "color": "#c49d56", "group": "grp:crafting"},
    {"id": "gems", "label": "宝石", "color": "#b57ee8", "group": "grp:minerals"},
    {"id": "minerals", "label": "矿物与晶球", "color": "#9478d9", "group": "grp:minerals"},
    {"id": "artifacts", "label": "古物", "color": "#c9a86a", "group": "grp:minerals"},
    {"id": "monster_loot", "label": "怪物战利品", "color": "#b8648f", "group": "grp:monster"},
    {"id": "forage", "label": "采集", "color": "#6eb86e", "group": "grp:forage"},
    {"id": "tools_weapons", "label": "工具与武器", "color": "#7b8fd9", "group": "grp:gear"},
    {"id": "trinkets", "label": "饰品", "color": "#9b7be8", "group": "grp:gear"},
    {"id": "rings", "label": "戒指", "color": "#e8c26b", "group": "grp:gear"},
    {"id": "boots", "label": "鞋子", "color": "#d97b8f", "group": "grp:gear"},
    {"id": "clothing", "label": "服饰与帽子", "color": "#e88ab4", "group": "grp:gear"},
    {"id": "furniture", "label": "家具与地板", "color": "#8f7bd9", "group": "grp:misc"},
    {"id": "books", "label": "书籍", "color": "#58a6d9", "group": "grp:misc"},
    {"id": "special_misc", "label": "珍品与特殊道具", "color": "#d9a74c", "group": "grp:misc"},
    {"id": "trash", "label": "垃圾", "color": "#788593", "group": "grp:misc"},
]

SDV_CHEST_COLORS = [
    {"id": "default", "label": "默认木色", "isDefault": True, "rgb": [166, 118, 64]},
    {"id": "sky", "label": "天蓝", "isDefault": False, "rgb": [85, 85, 255]},
    {"id": "cyan", "label": "青蓝", "isDefault": False, "rgb": [119, 191, 255]},
    {"id": "teal", "label": "蓝绿", "isDefault": False, "rgb": [0, 170, 170]},
    {"id": "mint", "label": "薄荷绿", "isDefault": False, "rgb": [0, 234, 175]},
    {"id": "green", "label": "草绿", "isDefault": False, "rgb": [0, 170, 0]},
    {"id": "lime", "label": "黄绿", "isDefault": False, "rgb": [159, 236, 0]},
    {"id": "olive", "label": "橄榄黄", "isDefault": False, "rgb": [255, 234, 18]},
    {"id": "amber", "label": "金橙", "isDefault": False, "rgb": [255, 167, 18]},
    {"id": "orange", "label": "橘红", "isDefault": False, "rgb": [255, 105, 18]},
    {"id": "red", "label": "正红", "isDefault": False, "rgb": [255, 0, 0]},
    {"id": "rose", "label": "玫红", "isDefault": False, "rgb": [135, 0, 35]},
    {"id": "pink", "label": "亮粉", "isDefault": False, "rgb": [255, 173, 199]},
    {"id": "magenta", "label": "洋红", "isDefault": False, "rgb": [255, 117, 195]},
    {"id": "purple", "label": "紫罗兰", "isDefault": False, "rgb": [172, 0, 198]},
    {"id": "indigo", "label": "靛蓝", "isDefault": False, "rgb": [143, 89, 255]},
    {"id": "navy", "label": "深蓝", "isDefault": False, "rgb": [89, 11, 142]},
    {"id": "white", "label": "纯白", "isDefault": False, "rgb": [255, 255, 255]},
    {"id": "silver", "label": "浅灰", "isDefault": False, "rgb": [180, 180, 180]},
    {"id": "gray", "label": "深灰", "isDefault": False, "rgb": [90, 90, 90]},
    {"id": "black", "label": "炭黑", "isDefault": False, "rgb": [24, 24, 24]},
]


def _mod_base_url(mcp_url):
    p = urllib.parse.urlsplit(str(mcp_url or "http://127.0.0.1:18080/mcp"))
    return f"{p.scheme}://{p.netloc}"


def _http_json(url, method="GET", payload=None, timeout=12):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _NO_PROXY.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, ValueError, TimeoutError) as e:
        raise SourceError(f"Mod 接口不可用（{e}）") from None


def chest_rules_path(mem_dir):
    return os.path.join(mem_dir, "chest-rules.json")


def load_chest_rules(mem_dir):
    default = {"version": 1, "strictMode": True, "multiChestMode": "overflow", "allowAiOrganize": False, "updatedAt": "", "chests": []}
    if not mem_dir:
        return default
    raw = read_text(chest_rules_path(mem_dir))
    if not raw:
        return default
    try:
        doc = json.loads(raw)
    except ValueError:
        return default
    if not isinstance(doc, dict):
        return default
    chests = []
    for c in doc.get("chests") or []:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("chestId") or "").strip()
        loc = "IslandWest" if str(c.get("location") or "") == "IslandWest" else "Farm"
        try:
            x, y = int(c.get("x", 0)), int(c.get("y", 0))
        except (TypeError, ValueError):
            continue
        col = c.get("color")
        rgb = [int(col[0]), int(col[1]), int(col[2])] if isinstance(col, list) and len(col) >= 3 else [166, 118, 64]
        chests.append({
            "chestId": cid,
            "location": loc,
            "x": x,
            "y": y,
            "label": str(c.get("label") or "").strip()[:40],
            "color": [max(0, min(255, v)) for v in rgb],
            "isDefaultColor": bool(c.get("isDefaultColor", True)),
            "locked": bool(c.get("locked", False)),
            "items": [str(i).strip() for i in (c.get("items") or []) if str(i).strip()],
            "buckets": [str(b).strip() for b in (c.get("buckets") or []) if str(b).strip()],
        })
    return {
        "version": int(doc.get("version") or 1),
        "strictMode": bool(doc.get("strictMode", True)),
        "multiChestMode": "split" if str(doc.get("multiChestMode") or "").strip().lower() == "split" else "overflow",
        "allowAiOrganize": bool(doc.get("allowAiOrganize", False)),
        "updatedAt": str(doc.get("updatedAt") or ""),
        "chests": chests,
    }


def _normalize_rule_token(raw):
    s = str(raw or "").strip()
    if not s:
        return ""
    if "@q" not in s:
        return s
    base, _, qpart = s.partition("@q")
    base = base.strip()
    if not base:
        return ""
    qs = sorted({int(p.strip()) for p in qpart.split(",") if p.strip() in ("0", "1", "2", "4")})
    if not qs or qs == [0, 1, 2, 4]:
        return base
    return f"{base}@q{','.join(str(x) for x in qs)}"


def save_chest_rules(mem_dir, payload):
    os.makedirs(mem_dir, exist_ok=True)
    existing = load_chest_rules(mem_dir)
    strict = bool(payload.get("strictMode", existing["strictMode"]))
    raw_multi = str(payload.get("multiChestMode", existing.get("multiChestMode", "overflow")) or "overflow").strip().lower()
    multi_mode = "split" if raw_multi == "split" else "overflow"
    allow_ai = bool(payload.get("allowAiOrganize", existing["allowAiOrganize"]))
    chests = []
    seen = set()
    for c in payload.get("chests") or []:
        if not isinstance(c, dict):
            continue
        loc = "IslandWest" if str(c.get("location") or "") == "IslandWest" else "Farm"
        try:
            x, y = int(c.get("x", 0)), int(c.get("y", 0))
        except (TypeError, ValueError):
            continue
        cid = str(c.get("chestId") or "").strip() or f"{loc}-{x}-{y}"
        if cid in seen:
            continue
        seen.add(cid)
        col = c.get("color")
        rgb = [int(col[0]), int(col[1]), int(col[2])] if isinstance(col, list) and len(col) >= 3 else [166, 118, 64]
        chests.append({
            "chestId": cid,
            "location": loc,
            "x": x,
            "y": y,
            "label": str(c.get("label") or "").strip()[:40],
            "color": [max(0, min(255, v)) for v in rgb],
            "isDefaultColor": bool(c.get("isDefaultColor", True)),
            "locked": bool(c.get("locked", False)),
            "items": list(dict.fromkeys(t for t in (_normalize_rule_token(i) for i in (c.get("items") or [])) if t)),
            "buckets": list(dict.fromkeys(t for t in (_normalize_rule_token(b) for b in (c.get("buckets") or [])) if t)),
        })
    out = {
        "version": 1,
        "strictMode": strict,
        "multiChestMode": multi_mode,
        "allowAiOrganize": allow_ai,
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "chests": chests,
    }
    p = chest_rules_path(mem_dir)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)
    return out


def read_farm_map_from_save(saves_dir, where="Farm"):
    """Read Farm or IslandWest layout, buildings, and chests from save XML as fallback."""
    target_loc = "IslandWest" if str(where or "").strip() in ("IslandWest", "island", "姜岛") else "Farm"
    saves = list_saves(saves_dir)
    if not saves:
        raise SourceError("找不到存档文件夹")
    save_name = saves[0]
    main_file = os.path.join(saves_dir, save_name, save_name)
    if not os.path.isfile(main_file):
        raise SourceError(f"找不到主存档文件：{save_name}")
    try:
        root = ET.parse(main_file).getroot()
    except (OSError, ET.ParseError) as e:
        raise SourceError(f"解析存档失败：{e}") from None

    xsi_type = "{http://www.w3.org/2001/XMLSchema-instance}type"
    loc_el = None
    for gl in root.findall("./locations/GameLocation"):
        nm = (gl.findtext("name") or "").strip()
        tp = gl.attrib.get(xsi_type, "")
        if target_loc == "Farm" and (tp == "Farm" or nm == "Farm"):
            loc_el = gl
            break
        if target_loc == "IslandWest" and (tp == "IslandWest" or nm == "IslandWest"):
            loc_el = gl
            break
    if loc_el is None:
        raise SourceError(f"存档中暂无 {target_loc} 区域数据")

    width = 80 if target_loc == "Farm" else 110
    height = 65 if target_loc == "Farm" else 90
    buildings = []
    bs = loc_el.find("buildings")
    if bs is not None:
        for b in bs.findall("Building"):
            bt = (b.findtext("buildingType") or "").strip()
            bx = _int_text(b.find("tileX"), 0)
            by = _int_text(b.find("tileY"), 0)
            bw = _int_text(b.find("tilesWide"), 3)
            bh = _int_text(b.find("tilesHigh"), 3)
            width = max(width, bx + bw + 4)
            height = max(height, by + bh + 4)
            buildings.append({"type": bt, "name": bt, "x": bx, "y": by, "w": bw, "h": bh})

    grid = [["." for _ in range(width)] for _ in range(height)]
    tf_root = loc_el.find("terrainFeatures")
    if tf_root is not None:
        for it in tf_root.findall("item"):
            tx = _int_text(it.find("./key/Vector2/X"), -1)
            ty = _int_text(it.find("./key/Vector2/Y"), -1)
            if not (0 <= tx < width and 0 <= ty < height):
                continue
            tf = it.find("./value/TerrainFeature")
            tp = tf.attrib.get(xsi_type, "") if tf is not None else ""
            if tp == "HoeDirt":
                grid[ty][tx] = "D"
            elif tp == "Flooring":
                grid[ty][tx] = "F"
            elif tp == "FruitTree":
                grid[ty][tx] = "R"
            elif tp == "Tree":
                grid[ty][tx] = "T"
            elif tp == "Grass":
                grid[ty][tx] = "G"

    chests = []
    objects = []
    objs = loc_el.find("objects")
    if objs is not None:
        for it in objs.findall("item"):
            ox = _int_text(it.find("./key/Vector2/X"), -1)
            oy = _int_text(it.find("./key/Vector2/Y"), -1)
            if ox < 0 or oy < 0:
                continue
            obj = it.find("./value/Object")
            if obj is None:
                continue
            tp = obj.attrib.get(xsi_type, "")
            if tp == "Chest":
                st = (obj.findtext("SpecialChestType") or "").strip()
                if st == "MiniShippingBin":
                    continue
                if (obj.findtext("giftbox") or "").strip().lower() == "true":
                    continue
                pcc = obj.find("playerChoiceColor")
                r = _int_text(pcc.find("R") if pcc is not None else None, 0)
                g = _int_text(pcc.find("G") if pcc is not None else None, 0)
                b_col = _int_text(pcc.find("B") if pcc is not None else None, 0)
                a_col = _int_text(pcc.find("A") if pcc is not None else None, 255)
                is_def = (r == 0 and g == 0 and b_col == 0) or a_col == 0
                chest_id = ""
                for md in obj.findall("./modData/item"):
                    if (md.findtext("./key/string") or "").strip() == "stardew-watch/chestId":
                        chest_id = (md.findtext("./value/string") or "").strip()
                        break
                items = []
                for cit in obj.findall("./items/Item"):
                    if cit is None:
                        continue
                    qid = _norm_qid(cit.findtext("QualifiedItemId") or cit.findtext("itemId") or cit.findtext("ParentSheetIndex") or "")
                    nm = (cit.findtext("DisplayName") or cit.findtext("name") or "").strip()
                    if not nm and not qid:
                        continue
                    items.append({
                        "id": qid,
                        "name": nm or qid,
                        "qty": _int_text(cit.find("stack"), 1),
                        "quality": _int_text(cit.find("quality"), 0),
                        "bucket": "special_misc",
                        "bucketLabel": "待实时识别",
                    })
                cap = 70 if st == "BigChest" else 36
                chests.append({
                    "x": ox, "y": oy, "chestId": chest_id, "big": st == "BigChest",
                    "capacity": cap, "used": len(items),
                    "isDefaultColor": is_def, "color": [r, g, b_col], "items": items,
                })
            else:
                oid = _norm_qid(obj.findtext("QualifiedItemId") or obj.findtext("itemId") or "")
                nm = (obj.findtext("DisplayName") or obj.findtext("name") or "").strip()
                if oid in ("(O)599", "(O)621", "(O)645"):
                    rad = 1 if oid == "(O)599" else 2 if oid == "(O)621" else 3
                    objects.append({"x": ox, "y": oy, "id": oid, "name": nm, "kind": "sprinkler", "radius": rad})
                elif (obj.findtext("bigCraftable") or "").strip().lower() == "true":
                    kind = "scarecrow" if "Scarecrow" in nm or oid in ("(BC)8", "(BC)167") else "machine"
                    objects.append({"x": ox, "y": oy, "id": oid, "name": nm, "kind": kind, "radius": 8 if kind == "scarecrow" else 0})

    return {
        "ok": True,
        "source": "save",
        "location": target_loc,
        "width": width,
        "height": height,
        "terrain": ["".join(r) for r in grid],
        "buildings": buildings,
        "objects": objects,
        "chests": chests,
    }


def get_farm_map(mcp_url, saves_dir, where="Farm"):
    target = "IslandWest" if str(where or "").strip() in ("IslandWest", "island", "姜岛") else "Farm"
    base = _mod_base_url(mcp_url)
    try:
        res = _http_json(f"{base}/farm-map?where={urllib.parse.quote(target)}", timeout=8)
        if isinstance(res, dict) and res.get("ok"):
            return res
    except SourceError:
        pass
    return read_farm_map_from_save(saves_dir, where=target)


def post_chest_apply(mcp_url, payload):
    base = _mod_base_url(mcp_url)
    return _http_json(f"{base}/chest-apply", method="POST", payload=payload, timeout=10)


def post_organize_chests(mcp_url, where="Farm", dry_run=True):
    base = _mod_base_url(mcp_url)
    return _http_json(
        f"{base}/organize-chests",
        method="POST",
        payload={"where": where, "dryRun": bool(dry_run)},
        timeout=25,
    )


def reconcile_chest_rules(map_data, rules):
    """Match saved rules to live chests (Tier 1: chestId; fallback: (x,y); Tier 2: orphaned candidates)."""
    loc = map_data.get("location") or "Farm"
    live_chests = map_data.get("chests") or []
    loc_rules = [r for r in (rules.get("chests") or []) if r.get("location") == loc]

    by_id = {c["chestId"]: c for c in live_chests if c.get("chestId")}
    by_xy = {(c["x"], c["y"]): c for c in live_chests}
    matched_chests = set()
    orphans = []

    for r in loc_rules:
        cid = r.get("chestId") or ""
        hit = by_id.get(cid) if cid else None
        moved_from = None
        if hit is not None:
            if hit["x"] != r["x"] or hit["y"] != r["y"]:
                moved_from = [r["x"], r["y"]]
        else:
            cand = by_xy.get((r["x"], r["y"]))
            if cand is not None and (cand["x"], cand["y"]) not in matched_chests:
                hit = cand
        if hit is not None:
            matched_chests.add((hit["x"], hit["y"]))
            hit["rule"] = r
            if not hit.get("chestId") and cid:
                hit["chestId"] = cid
            if moved_from:
                hit["movedFrom"] = moved_from
        else:
            cands = []
            for c in live_chests:
                if (c["x"], c["y"]) in matched_chests:
                    continue
                same_col = (
                    (bool(c.get("isDefaultColor")) == bool(r.get("isDefaultColor")))
                    and (bool(c.get("isDefaultColor")) or c.get("color") == r.get("color"))
                )
                dist = abs(c["x"] - r["x"]) + abs(c["y"] - r["y"])
                cands.append({
                    "x": c["x"], "y": c["y"], "chestId": c.get("chestId") or "",
                    "sameColor": same_col, "dist": dist, "used": c.get("used", 0), "capacity": c.get("capacity", 36),
                    "color": c.get("color"), "isDefaultColor": c.get("isDefaultColor"),
                })
            cands.sort(key=lambda x: (0 if x["sameColor"] else 1, x["dist"]))
            orphans.append({"rule": r, "candidates": cands[:4]})

    return {"orphanedRules": orphans}


# ---------------------------------------------------------------- Phase 3: Farm Drafts

DRAFT_GROUND_KEYS = frozenset({"crop", "path", "tree", "fruit_tree", "grass"})
DRAFT_OBJECT_KEYS = frozenset({
    "sprinkler_1", "sprinkler_2", "sprinkler_3", "sprinkler_4",
    "scarecrow", "scarecrow_deluxe", "beehouse", "chest",
    "crop_ancient", "crop_starfruit", "crop_pineapple", "crop_strawberry",
    "crop_blueberry", "crop_cranberry", "crop_pumpkin", "crop_fairy_rose",
    "crop_hops", "crop_generic",
    "keg", "jar", "dehydrator", "smoker", "oil_maker", "cheese_press",
    "mayo_machine", "loom", "furnace", "heavy_furnace", "crystalarium",
    "charcoal_kiln", "workbench", "seed_maker", "lightning_rod",
    "recycling", "bait_maker", "mushroom_log", "tapper",
})
DRAFT_TILE_KEYS = DRAFT_GROUND_KEYS | DRAFT_OBJECT_KEYS
FARM_DRAFTS_MAX = 20


def farm_drafts_path(mem_dir):
    return os.path.join(mem_dir, "farm-drafts.json")


def _sanitize_tile_dict(raw_dict, allowed):
    out = {}
    if not isinstance(raw_dict, dict):
        return out
    for k, v in raw_dict.items():
        tval = str(v or "").strip()
        if tval not in allowed:
            continue
        parts = str(k).split(",")
        if len(parts) != 2:
            continue
        try:
            tx, ty = int(parts[0]), int(parts[1])
        except ValueError:
            continue
        if 0 <= tx < 200 and 0 <= ty < 200:
            out[f"{tx},{ty}"] = tval
    return out


def _sanitize_draft(raw):
    if not isinstance(raw, dict):
        return None
    did = re.sub(r"[^a-zA-Z0-9_-]", "", str(raw.get("id") or ""))[:40]
    if not did:
        did = f"draft-{secrets.token_hex(4)}"
    loc = "IslandWest" if str(raw.get("location") or "") == "IslandWest" else "Farm"
    name = str(raw.get("name") or "未命名草图").strip()[:40] or "未命名草图"

    blds = []
    for b in raw.get("buildings") or []:
        if not isinstance(b, dict):
            continue
        btype = str(b.get("type") or "").strip()[:48]
        if not btype:
            continue
        try:
            bx = int(b.get("x", 0))
            by = int(b.get("y", 0))
            bw = max(1, min(20, int(b.get("w", 1))))
            bh = max(1, min(20, int(b.get("h", 1))))
        except (TypeError, ValueError):
            continue
        blds.append({
            "uid": str(b.get("uid") or f"b-{len(blds)}")[:32],
            "type": btype,
            "name": str(b.get("name") or btype).strip()[:40],
            "x": bx,
            "y": by,
            "w": bw,
            "h": bh,
            "fixed": bool(b.get("fixed", False)),
        })

    ground = _sanitize_tile_dict(raw.get("ground"), DRAFT_GROUND_KEYS)
    objects = _sanitize_tile_dict(raw.get("objects"), DRAFT_OBJECT_KEYS)
    tiles = _sanitize_tile_dict(raw.get("tiles"), DRAFT_TILE_KEYS)
    if not ground and not objects and tiles:
        for k, v in tiles.items():
            if v in DRAFT_GROUND_KEYS:
                ground[k] = v
            elif v in DRAFT_OBJECT_KEYS:
                objects[k] = v

    return {
        "id": did,
        "name": name,
        "location": loc,
        "updatedAt": str(raw.get("updatedAt") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"))[:32],
        "buildings": blds,
        "ground": ground,
        "objects": objects,
        "tiles": tiles,
    }


def load_farm_drafts(mem_dir):
    default = {"version": 1, "drafts": []}
    if not mem_dir:
        return default
    raw = read_text(farm_drafts_path(mem_dir))
    if not raw:
        return default
    try:
        doc = json.loads(raw)
    except ValueError:
        return default
    if not isinstance(doc, dict):
        return default
    drafts = []
    seen = set()
    for d in doc.get("drafts") or []:
        sd = _sanitize_draft(d)
        if sd and sd["id"] not in seen:
            seen.add(sd["id"])
            drafts.append(sd)
    return {"version": 1, "drafts": drafts[:FARM_DRAFTS_MAX]}


def _write_farm_drafts(mem_dir, drafts):
    os.makedirs(mem_dir, exist_ok=True)
    out = {"version": 1, "drafts": drafts[:FARM_DRAFTS_MAX]}
    p = farm_drafts_path(mem_dir)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)
    return out


def save_farm_draft(mem_dir, payload):
    existing = load_farm_drafts(mem_dir)["drafts"]
    sd = _sanitize_draft(payload)
    if sd is None:
        raise SourceError("草图数据格式无效")
    sd["updatedAt"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    next_list = [sd] + [d for d in existing if d["id"] != sd["id"]]
    out = _write_farm_drafts(mem_dir, next_list)
    return sd, out["drafts"]


def delete_farm_draft(mem_dir, draft_id):
    did = str(draft_id or "").strip()
    existing = load_farm_drafts(mem_dir)["drafts"]
    next_list = [d for d in existing if d["id"] != did]
    deleted = len(next_list) != len(existing)
    if deleted:
        _write_farm_drafts(mem_dir, next_list)
    return deleted, next_list[:FARM_DRAFTS_MAX]
