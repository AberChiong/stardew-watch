"""Pure parsing and calendar helpers for the dashboard. No I/O happens here."""
import json
import re

SEASONS = ["春", "夏", "秋", "冬"]
SEASON_EN = {"Spring": "春", "Summer": "夏", "Fall": "秋", "Winter": "冬"}
SEASON_TO_EN = {v: k for k, v in SEASON_EN.items()}
WEATHER_EN = {"Sunny": "晴", "Rainy": "雨", "Any": "不限", "Springwind": "春风"}
WEEKDAY_CN = {"Mon": "周一", "Tue": "周二", "Wed": "周三", "Thu": "周四", "Fri": "周五", "Sat": "周六", "Sun": "周日"}
MAP_CN = {
    "Farm": "农场", "FarmHouse": "农舍", "Town": "鹈鹕镇", "Beach": "海滩",
    "Mountain": "深山", "Forest": "煤矿森林", "BusStop": "巴士站",
    "SeedShop": "皮埃尔杂货店", "Blacksmith": "铁匠铺", "Mine": "矿井",
    "Greenhouse": "温室", "Coop": "鸡舍", "Barn": "畜棚", "Desert": "沙漠",
    "IslandSouth": "姜岛", "Woods": "秘密森林", "Sewer": "下水道",
    "Saloon": "星之果实餐吧", "Hospital": "诊所", "ManorHouse": "镇长庄园",
    "JoshHouse": "乔治家", "HaleyHouse": "海莉家", "LeahHouse": "莉亚家",
    "SamHouse": "山姆家", "WizardHouse": "法师塔", "ScienceHouse": "罗宾木匠铺",
    "AnimalShop": "玛妮牧场", "FishShop": "威利渔具店", "ArchaeologyHouse": "博物馆",
}
CROP_CN = {
    "Blue Jazz": "蓝爵", "Carrot": "胡萝卜", "Cauliflower": "花椰菜", "Coffee Bean": "咖啡豆",
    "Garlic": "蒜", "Green Bean": "青豆", "Kale": "甘蓝菜", "Parsnip": "防风草",
    "Potato": "土豆", "Rhubarb": "大黄", "Strawberry": "草莓", "Tulip": "郁金香",
    "Unmilled Rice": "未碾米", "Blueberry": "蓝莓", "Corn": "玉米", "Hops": "啤酒花",
    "Hot Pepper": "辣椒", "Melon": "甜瓜", "Poppy": "虞美人花", "Radish": "萝卜",
    "Red Cabbage": "红叶卷心菜", "Starfruit": "杨桃", "Summer Spangle": "夏季亮片",
    "Summer Squash": "金皮西葫芦", "Sunflower": "向日葵", "Tomato": "西红柿",
    "Wheat": "小麦", "Amaranth": "苋菜", "Artichoke": "洋蓟", "Beet": "甜菜",
    "Bok Choy": "小白菜", "Broccoli": "西兰花", "Cranberries": "蔓越莓",
    "Eggplant": "茄子", "Fairy Rose": "玫瑰仙子", "Grape": "葡萄",
    "Pumpkin": "南瓜", "Yam": "山药", "Powdermelon": "霜瓜",
    "Ancient Fruit": "上古水果", "Cactus Fruit": "仙人掌果子", "Fiber": "纤维",
    "Pineapple": "菠萝", "Taro Root": "芋头", "Sweet Gem Berry": "宝石甜莓",
    "Tea Leaves": "茶叶",
}
FISH_CN = {
    "Pufferfish": "河豚", "Anchovy": "鳀鱼", "Tuna": "金枪鱼", "Sardine": "沙丁鱼",
    "Bream": "鲷鱼", "Largemouth Bass": "大嘴鲈鱼", "Smallmouth Bass": "小嘴鲈鱼",
    "Rainbow Trout": "虹鳟鱼", "Salmon": "鲑鱼", "Walleye": "大眼鱼",
    "Perch": "河鲈", "Carp": "鲤鱼", "Catfish": "鲶鱼", "Pike": "狗鱼",
    "Sunfish": "太阳鱼", "Red Mullet": "红鲻鱼", "Herring": "鲱鱼", "Eel": "鳗鱼",
    "Octopus": "章鱼", "Red Snapper": "红鲷鱼", "Squid": "鱿鱼",
    "Sea Cucumber": "海参", "Super Cucumber": "大海参", "Ghostfish": "鬼鱼",
    "Stonefish": "石鱼", "Ice Pip": "冰柱鱼", "Lava Eel": "岩浆鳗鱼",
    "Sandfish": "沙鱼", "Scorpion Carp": "蝎鲤鱼", "Flounder": "比目鱼",
    "Midnight Carp": "午夜鲤鱼", "Sturgeon": "鲟鱼", "Tiger Trout": "虎纹鳟鱼",
    "Bullhead": "大头鱼", "Tilapia": "罗非鱼", "Chub": "鲢鱼", "Dorado": "麻哈脂鲤",
    "Albacore": "青花鱼", "Shad": "西鲱", "Lingcod": "蛇齿单线鱼",
    "Halibut": "大比目鱼", "Woodskip": "木跃鱼", "Void Salmon": "虚空鲑鱼",
    "Slimejack": "史莱姆鱼", "Stingray": "黄貂鱼", "Lionfish": "狮子鱼",
    "Blue Discus": "蓝铁饼鱼", "Goby": "虾虎鱼", "Midnight Squid": "午夜鱿鱼",
    "Spook Fish": "幽灵鱼", "Blobfish": "水滴鱼", "Crimsonfish": "绯红鱼",
    "Angler": "鮟鱇鱼", "Legend": "传说之鱼", "Glacierfish": "冰川鱼",
    "Mutant Carp": "变种鲤鱼", "Son of Crimsonfish": "绯红鱼之子",
    "Ms. Angler": "雌鮟鱇鱼", "Legend II": "传说之鱼二代",
    "Glacierfish Jr.": "小冰川鱼", "Radioactive Carp": "放射性鲤鱼",
    "Clam": "蛤", "Lobster": "龙虾", "Crayfish": "小龙虾", "Crab": "螃蟹",
    "Cockle": "鸟蛤", "Mussel": "蚌", "Shrimp": "虾", "Snail": "蜗牛",
    "Periwinkle": "玉黍螺", "Oyster": "牡蛎",
}
LOCATION_CN = {
    "Desert": "沙漠",
    "East Pier on The Beach. Requires level 5 fishing.": "海滩东码头（需钓鱼 5 级）",
    "Forest Farm": "森林农场",
    "Forest Pond": "森林池塘",
    "Forest River": "森林河流",
    "Forest Waterfalls": "森林瀑布",
    "Freshwater": "淡水",
    "Ghost Drops": "幽灵掉落",
    "Ginger Island Oceans": "姜岛海洋",
    "Ginger Island Rivers": "姜岛河流",
    "Mines (Floor 100)": "矿井 100 层",
    "Mines (Floor 20)": "矿井 20 层",
    "Mines (Floor 60)": "矿井 60 层",
    "Mines (Floors 20 & 60)": "矿井 20/60 层",
    "Mountain Lake": "深山湖",
    "Mutant Bug Lair": "突变虫穴",
    "Near the waterfall north of JojaMart. Requires level 3 fishing.": "Joja 超市北瀑布（需钓鱼 3 级）",
    "Night Market (submarine)": "夜市潜水艇",
    "Ocean": "海洋",
    "Pirate Cove (Ginger Island)": "姜岛海盗湾",
    "Requires fishing level 4": "需钓鱼 4 级",
    "Secret Woods": "秘密森林",
    "Sewers": "下水道",
    "South end of Arrowhead Island in Cindersap Forest. Requires level 6 fishing.": "煤矿森林箭头岛南端（需钓鱼 6 级）",
    "The Mountain Lake near the log. Requires level 10 fishing.": "深山湖圆木旁（需钓鱼 10 级）",
    "The Sewers": "下水道",
    "Town River": "城镇河流",
    "Volcano Caldera": "火山口",
    "Witch's Swamp": "女巫沼泽",
}
DEFAULT_DAYS_PER_SEASON = 28
INJECTION_MARKER = "【你记得的事"

_TIME_RE = re.compile(
    r"^时间：第(\d+)年(春|夏|秋|冬)(\d+)日\s*(\d{1,2}:\d{2})"
    r"(?:[（(]([A-Za-z]+)[）)])?"
    r"(?:[，,]\s*天气：([^，,\n]+))?"
    r"(?:[，,]\s*明天天气：([^，,\n]+))?",
    re.M,
)
_LAST_STATE_RE = re.compile(r"(\d+)年(春|夏|秋|冬)(\d+)日")
_CROP_SUMMARY_RE = re.compile(r"农场概况：共\s*(\d+)\s*株作物[，,]\s*需浇水\s*(\d+)[，,]\s*可收获\s*(\d+)")
_JOURNAL_RE = re.compile(r"^## (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})[^\n]*$", re.M)
_SMAPI_CHAT_RE = re.compile(r"^\[(\d{2}:\d{2}:\d{2})\s+[A-Za-z]+\s+ChatCommand\]\s*(.*)$")
_SMAPI_TS_RE = re.compile(r"^\[(\d{2}):(\d{2}):(\d{2})\s+[A-Za-z]+\s+")
_SMAPI_START_RE = re.compile(
    r"^\[(\d{2}):(\d{2}):(\d{2})\s+TRACE\s+SMAPI\]\s+Log started at\s+(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):(\d{2})\s+UTC"
)


def strip_injection(text):
    """Drop the leading 【玩家的额外要求】/【你记得的事…】 blocks, which hold stale dates."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n")
    m = re.search(r"^## 基本状态[ \t]*$", text, re.M)
    if m:
        return text[m.start():]
    if text.lstrip().startswith("【"):
        m = re.search(r"^(?:## |时间：)", text, re.M)
        return text[m.start():] if m else ""
    return text


def split_sections(text):
    """Map '## heading' -> body text."""
    sections = {}
    name = None
    buf = []
    for line in text.split("\n"):
        if line.startswith("## "):
            if name is not None:
                sections[name] = "\n".join(buf).strip("\n")
            name = line[3:].strip()
            buf = []
        elif name is not None:
            buf.append(line)
    if name is not None:
        sections[name] = "\n".join(buf).strip("\n")
    return sections


def _section(sections, prefix):
    for key, body in sections.items():
        if key.startswith(prefix):
            return body
    return None


def parse_time_line(text):
    """Read date/weather only from the line that starts with '时间：'."""
    m = _TIME_RE.search(text)
    if not m:
        return None
    year, season, day, clock, weekday, weather, tomorrow = m.groups()
    return {
        "year": int(year),
        "season": season,
        "day": int(day),
        "time": clock,
        "weekday": weekday,
        "weather": weather.strip() if weather else None,
        "tomorrowWeather": tomorrow.strip() if tomorrow else None,
    }


def parse_vitals(text):
    out = {"luck": None, "money": None, "energy": None, "health": None}
    m = re.search(r"今日运气：([+-]?\d+(?:\.\d+)?)", text)
    if m:
        out["luck"] = float(m.group(1))
    m = re.search(r"金钱：(-?\d+)", text)
    if m:
        out["money"] = int(m.group(1))
    m = re.search(r"体力：(\d+(?:\.\d+)?/\d+(?:\.\d+)?)", text)
    if m:
        out["energy"] = m.group(1)
    m = re.search(r"生命：(\d+(?:\.\d+)?/\d+(?:\.\d+)?)", text)
    if m:
        out["health"] = m.group(1)
    return out


def parse_skills(text):
    m = re.search(r"^技能等级：(.*)$", text, re.M)
    if not m:
        return None
    return {name: int(level) for name, level in re.findall(r"([^\d\s]+)(\d+)", m.group(1))}


def parse_players(text):
    """Names of other online players ('联机中，现在只有你在线' -> [])."""
    m = re.search(r"^联机中，其他玩家：(.+)$", text, re.M)
    if not m:
        return []
    names = []
    for part in re.split(r"[、;；，]", m.group(1)):
        part = part.strip()
        if not part:
            continue
        nm = re.match(r"^(.+?)在\s*\S", part)
        names.append((nm.group(1) if nm else part).strip())
    return names


def parse_interface(sections):
    body = _section(sections, "当前界面")
    if body is None:
        return None, None
    first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
    if not first or first.startswith("无"):
        return False, None
    return True, body.strip()[:300]


def parse_crops(sections, text):
    body = _section(sections, "作物")
    m = _CROP_SUMMARY_RE.search(body if body is not None else text)
    if not m:
        return None
    total, need_water, ready = (int(g) for g in m.groups())
    return {"total": total, "needWater": need_water, "ready": ready}


def parse_quests(sections):
    body = _section(sections, "任务")
    quests = []
    for line in (body or "").splitlines():
        s = line.strip()
        if not s.startswith("- "):
            continue
        t = s[2:].strip()
        done = bool(re.search(r"[（(]已完成[）)]", t))
        t = re.sub(r"[（(]已完成[）)]", "", t).strip()
        quests.append({"text": t, "done": done})
    return quests


def _clean_name(raw):
    name = re.sub(r"【[^】]*】|[（(][^）)]*[）)]|[✓✔]", "", raw)
    return name.strip()


def parse_birthdays(sections):
    """Names carrying the 【生日】 marker in the 人物 section (only the marker)."""
    body = _section(sections, "人物")
    names = []
    for line in (body or "").splitlines():
        if "【生日】" not in line:
            continue
        s = line.strip()
        if s.startswith("- "):
            m = re.match(r"^-\s*([^（(\s]+)", s)
            cands = [m.group(1)] if m else []
        else:
            tail = s.split("：", 1)[1] if "：" in s else s
            cands = [seg for seg in tail.split("、") if "【生日】" in seg]
        for seg in cands:
            name = _clean_name(seg)
            if name and name not in names:
                names.append(name)
    return names


def parse_location(sections):
    body = _section(sections, "位置")
    if not body:
        return None, None
    m = re.search(r"^地点：([^（(，,\s]+)(?:[（(]([^）)]*)[）)])?", body, re.M)
    if not m:
        return None, None
    farm = m.group(2) if m.group(2) and "农场" in m.group(2) else None
    return m.group(1), farm


def parse_backpack_free(text):
    m = re.search(r"背包空位：(\d+)", text)
    return int(m.group(1)) if m else None


def parse_backpack_max(text):
    m = re.search(r"背包空位：\d+ 个（共 (\d+) 格）", text or "")
    return int(m.group(1)) if m else None


_INV_LINE_RE = re.compile(r"^\s*(\d+)\s*[:：]\s*(.+?)\s*$")


def parse_inventory(sections):
    """'## 背包（序号: 物品）' -> [{'slot': 0, 'name': '竹鱼竿（手持）'}, ...]"""
    body = _section(sections, "背包") or ""
    items = []
    for line in body.splitlines():
        m = _INV_LINE_RE.match(line)
        if m:
            items.append({"slot": int(m.group(1)), "name": m.group(2)})
    return items


def parse_equipment(sections):
    """'## 穿戴' -> {'boots': ..., 'rings': [...], 'hat': ..., 'hints': [...]}"""
    body = _section(sections, "穿戴") or ""
    gear = {"boots": None, "rings": [], "hat": None, "hints": []}
    for raw in body.splitlines():
        line = raw.strip()
        if line.startswith("鞋子："):
            gear["boots"] = line[len("鞋子："):]
        elif line.startswith("戒指："):
            gear["rings"] = [p.strip() for p in line[len("戒指："):].split("、") if p.strip()]
        elif line.startswith("帽子："):
            gear["hat"] = line[len("帽子："):]
        elif line:
            gear["hints"].append(line)
    return gear


def festival_on(calendar, season, day):
    """Festival dict covering (season, day), or None."""
    for fest in (calendar or {}).get("festivals", []):
        if fest.get("season") == season and day in fest.get("days", []):
            return fest
    return None


def _festival_brief(fest):
    if not fest:
        return None
    out = {"name": fest.get("name"), "note": fest.get("note"), "location": fest.get("location")}
    if fest.get("guide"):
        out["guide"] = fest.get("guide")
    return out


def parse_state(text, calendar=None):
    """Normalize the get_state text. Never raises on odd input."""
    body = strip_injection(text or "")
    sections = split_sections(body)
    basic = _section(sections, "基本状态")
    head = basic if basic is not None else body
    when = parse_time_line(head) or parse_time_line(body)
    if when is None:
        return {"ok": True, "raw": True, "rawText": body[:4000], "world": None}
    location, farm = parse_location(sections)
    interface_open, interface_text = parse_interface(sections)
    players = parse_players(head)
    world = dict(when)
    world.update(parse_vitals(head))
    loc_cn = MAP_CN.get(location) if location else None
    if not loc_cn and location:
        if location.startswith("Cabin"):
            loc_cn = "联机小屋"
        elif location.startswith("Barn"):
            loc_cn = "畜棚"
        elif location.startswith("Coop"):
            loc_cn = "鸡舍"
        else:
            loc_cn = location
    mode = "hybrid"
    m_mode = re.search(r"【联机模式：([^】]+)】", body)
    if m_mode:
        lbl = m_mode.group(1)
        if "自己玩" in lbl and "做完" not in lbl:
            mode = "solo"
        elif "主要听指令" in lbl:
            mode = "command"
    world.update({
        "weekdayCn": WEEKDAY_CN.get(when.get("weekday") or "", when.get("weekday")),
        "location": location,
        "locationCn": loc_cn,
        "playersOnline": len(players),
        "players": players,
        "interfaceOpen": interface_open,
        "interfaceText": interface_text,
    })
    return {
        "ok": True,
        "raw": False,
        "farmName": farm,
        "companionMode": mode,
        "world": world,
        "ai": {"running": False, "reason": "内置 AI 停着"},
        "crops": parse_crops(sections, body),
        "quests": parse_quests(sections),
        "birthdaysToday": parse_birthdays(sections),
        "festivalToday": _festival_brief(festival_on(calendar, when["season"], when["day"])),
        "skills": parse_skills(head),
        "backpackFree": parse_backpack_free(body),
        "backpackMax": parse_backpack_max(body),
        "inventory": parse_inventory(sections),
        "equipment": parse_equipment(sections),
    }


def parse_last_state(text):
    """'1年夏13日' -> {'year':1,'season':'夏','day':13} or None."""
    m = _LAST_STATE_RE.search(text or "")
    if not m:
        return None
    return {"year": int(m.group(1)), "season": m.group(2), "day": int(m.group(3))}


def ai_running_from_error(message):
    return "内置 AI 正在运行" in (message or "")

def ai_state_from_text(text):
    """'内置 AI 正在运行…' -> True; '内置 AI 停着…' -> False; 其他 -> None."""
    t = text or ""
    if "内置 AI 正在运行" in t:
        return True
    if "内置 AI 停着" in t or "还没启动" in t:
        return False
    return None



# ---------------------------------------------------------------- calendar

def _days_per_season(calendar):
    value = (calendar or {}).get("days_per_season")
    return value if isinstance(value, int) and value > 0 else DEFAULT_DAYS_PER_SEASON


def _birthday_map(calendar):
    out = {}
    for b in (calendar or {}).get("birthdays", []):
        out.setdefault((b.get("season"), b.get("day")), []).append(b)
    return out


def _birthday_entry(b):
    cn = b.get("name_cn") or b.get("name")
    return {"name": cn, "name_cn": cn, "en": b.get("name")}


def next_events(calendar, today, limit=3, horizon=14):
    """Next events after today (birthdays + first day of each festival), wrapping seasons."""
    if not today or today.get("season") not in SEASONS:
        return []
    dps = _days_per_season(calendar)
    births = _birthday_map(calendar)
    start = SEASONS.index(today["season"]) * dps + (today["day"] - 1)
    events = []
    for offset in range(1, horizon + 1):
        idx = (start + offset) % (len(SEASONS) * dps)
        season, day = SEASONS[idx // dps], idx % dps + 1
        fest = festival_on(calendar, season, day)
        if fest and day == min(fest["days"]):
            events.append({"inDays": offset, "kind": "festival", "season": season, "day": day,
                           "text": f"{fest['name']}（{season} {day}）"})
        for b in births.get((season, day), []):
            cn = b.get("name_cn") or b.get("name")
            events.append({"inDays": offset, "kind": "birthday", "season": season, "day": day,
                           "text": f"{cn} 生日（{season} {day}）"})
    return events[:limit]


def build_grid(calendar, season, today):
    dps = _days_per_season(calendar)
    births = _birthday_map(calendar)
    today_idx = SEASONS.index(today["season"]) if today and today.get("season") in SEASONS else None
    this_idx = SEASONS.index(season)
    grid = []
    for day in range(1, dps + 1):
        is_today = bool(today_idx is not None and today_idx == this_idx and today["day"] == day)
        if today_idx is None:
            is_past = False
        elif this_idx != today_idx:
            is_past = this_idx < today_idx
        else:
            is_past = day < today["day"]
        grid.append({
            "day": day,
            "festival": _festival_brief(festival_on(calendar, season, day)),
            "birthdays": [_birthday_entry(b) for b in births.get((season, day), [])],
            "isToday": is_today,
            "isPast": is_past,
            "seasonEnd": day == dps,
        })
    return grid


def crop_gold_per_day(crop):
    """(sell - seed) / days; regrowing crops use the regrow interval. None when not computable."""
    sell = crop.get("harvest_sell_price")
    seed = crop.get("seed_buy_price") or 0
    days = crop.get("growth_days")
    if crop.get("regrows"):
        days = crop.get("regrow_days") or days
    if sell is None or not days:
        return None
    return round((sell - seed) / days, 1)


def season_crops(crops, season):
    en = SEASON_TO_EN.get(season)
    out = []
    for c in crops or []:
        if en not in (c.get("seasons") or []):
            continue
        name = c.get("name")
        out.append({
            "name": name,
            "nameCn": CROP_CN.get(name, name),
            "growthDays": c.get("growth_days"),
            "regrow": bool(c.get("regrows")),
            "regrowDays": c.get("regrow_days"),
            "seedPrice": c.get("seed_buy_price"),
            "sellPrice": c.get("harvest_sell_price"),
            "goldPerDay": crop_gold_per_day(c),
        })
    out.sort(key=lambda r: (r["goldPerDay"] is None, -(r["goldPerDay"] or 0)))
    return out


def weather_cn(weather):
    parts = str(weather or "Any").split()
    return "、".join(WEATHER_EN.get(p, p) for p in parts)


def _hm24(hour_str, ampm):
    h = int(hour_str)
    ap = ampm.lower()
    if ap == "am":
        h = 0 if h == 12 else h
    else:
        h = 12 if h == 12 else h + 12
    return f"{h:02d}:00"


def time_cn(t):
    s = str(t or "").strip()
    if not s or s.lower() in ("any", "any time", "anytime"):
        return "全天"
    segs = re.findall(r"(\d{1,2})\s*(am|pm)\s*[–\-—~]+\s*(\d{1,2})\s*(am|pm)", s, re.I)
    if segs:
        return " / ".join(f"{_hm24(a, ap1)}–{_hm24(b, ap2)}" for a, ap1, b, ap2 in segs)
    return s


def location_cn(loc):
    return LOCATION_CN.get(loc, loc)


def season_fish(fish, season):
    en = SEASON_TO_EN.get(season)
    out = []
    for f in fish or []:
        if en not in (f.get("seasons") or []):
            continue
        name = f.get("name")
        locs = f.get("locations") or []
        out.append({
            "name": name,
            "nameCn": FISH_CN.get(name, name),
            "time": f.get("time"),
            "timeCn": time_cn(f.get("time")),
            "weather": f.get("weather"),
            "weatherCn": weather_cn(f.get("weather")),
            "difficulty": f.get("difficulty"),
            "locations": locs,
            "locationsCn": [location_cn(l) for l in locs],
        })
    return out


def build_calendar(calendar, crops, fish, season, today=None):
    if season not in SEASONS:
        raise ValueError(f"unknown season: {season}")
    return {
        "season": season,
        "today": ({"season": today["season"], "day": today["day"], "year": today.get("year")}
                  if today else None),
        "daysPerSeason": _days_per_season(calendar),
        "grid": build_grid(calendar, season, today),
        "nextEvents": next_events(calendar, today),
        "seasonCrops": season_crops(crops, season),
        "seasonFish": season_fish(fish, season),
    }


# ---------------------------------------------------------------- MCP / text sources

def parse_mcp_response(body):
    """JSON-RPC envelope from a plain JSON body or an SSE body ('data:' lines)."""
    body = (body or "").strip()
    if not body:
        raise ValueError("empty MCP response")
    if body.startswith("{"):
        try:
            return json.loads(body)
        except ValueError:
            pass
    found = None
    for line in body.splitlines():
        if not line.startswith("data:"):
            continue
        try:
            obj = json.loads(line[5:].strip())
        except ValueError:
            continue
        if isinstance(obj, dict):
            if "result" in obj or "error" in obj:
                return obj
            found = obj
    if found is None:
        raise ValueError("no JSON payload in MCP response")
    return found


def mcp_result_text(envelope):
    """(text, failed) from a tools/call envelope; '失败：' prefixed text counts as failed."""
    err = envelope.get("error")
    if err:
        msg = err.get("message") if isinstance(err, dict) else str(err)
        return str(msg or "MCP 返回了错误"), True
    result = envelope.get("result") or {}
    parts = [c.get("text", "") for c in result.get("content") or []
             if isinstance(c, dict) and c.get("type", "text") == "text"]
    text = "\n".join(parts)
    return text, bool(result.get("isError")) or text.startswith("失败")


def filter_transcript(lines, limit=30, cap=300):
    """Last `limit` non-empty lines, minus toggle_ai polling noise and prompt dumps, each capped to `cap` chars."""
    out = []
    in_prompt = False
    for raw in lines:
        s = raw.strip()
        if s == "=== PROMPT ===":
            in_prompt = True
            continue
        if in_prompt:
            if s.startswith("请简短说明判断和计划"):
                in_prompt = False
            continue
        if not s or "toggle_ai({})" in s:
            continue
        if len(s) > cap:
            s = s[:cap - 1] + "…"
        out.append(s)
    return out[-limit:] if limit else out


_EVENT_LINE_RE = re.compile(r"^\[([^\]]+)\]\s*(.+)$")
_TOOL_LINE_RE = re.compile(r"^([a-z][a-z0-9_]*)\((.*?)\)\s*→\s*(.+)$")


def parse_thought_events(lines, limit=60):
    """Structured AI activity events (deduped from === PROMPT === dumps)."""
    filtered = filter_transcript(lines, limit=limit, cap=360)
    events = []
    for ln in filtered:
        m = _EVENT_LINE_RE.match(ln)
        if not m:
            events.append({"stamp": "", "kind": "info", "tool": "", "text": ln})
            continue
        stamp, rest = m.group(1), m.group(2).strip()
        if rest.startswith("想法："):
            events.append({"stamp": stamp, "kind": "thought", "tool": "", "text": rest[3:].strip()})
            continue
        tm = _TOOL_LINE_RE.match(rest)
        if tm:
            tool, args, res = tm.group(1), tm.group(2), tm.group(3)
            if tool == "say" or "💬" in res:
                kind = "chat"
            elif res.startswith("失败"):
                kind = "fail"
            else:
                kind = "action"
            events.append({"stamp": stamp, "kind": kind, "tool": tool, "text": f"{tool}({args}) → {res}"})
        else:
            kind = "chat" if "💬" in rest else "info"
            events.append({"stamp": stamp, "kind": kind, "tool": "", "text": rest})
    return events


def parse_journal(text, limit=5):
    """Entries ('## YYYY-MM-DD HH:MM:SS'), newest first."""
    matches = list(_JOURNAL_RE.finditer(text or ""))
    entries = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        entries.append({"ts": m.group(1), "text": text[m.end():end].strip()})
    entries.sort(key=lambda e: e["ts"], reverse=True)
    return entries[:limit]


def _extract_smapi_entries(lines):
    """Parse SMAPI lines into timestamped entries, joining multi-line wrapped chat messages."""
    entries = []
    start_info = None
    pending_chat = None
    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        if start_info is None:
            sm = _SMAPI_START_RE.match(line)
            if sm:
                lh, lm, ls = int(sm.group(1)), int(sm.group(2)), int(sm.group(3))
                utc_date, uh, um, us = sm.group(4), int(sm.group(5)), int(sm.group(6)), int(sm.group(7))
                start_info = (lh * 3600 + lm * 60 + ls, utc_date, uh * 3600 + um * 60 + us)
        tm = _SMAPI_TS_RE.match(line)
        if tm:
            pending_chat = None
            sec = int(tm.group(1)) * 3600 + int(tm.group(2)) * 60 + int(tm.group(3))
            ts_str = f"{tm.group(1)}:{tm.group(2)}:{tm.group(3)}"
            cm = _SMAPI_CHAT_RE.match(line)
            if cm:
                body = cm.group(2).strip()
                if body and "Not a command message" not in body and not body.startswith("> "):
                    sp = re.match(r"^([^:：\s]+)\s*[:：]\s*(.+)$", body)
                    if sp:
                        entry = [sec, ts_str, True, sp.group(1), [sp.group(2)]]
                        entries.append(entry)
                        pending_chat = entry
                        continue
            entries.append([sec, ts_str, False, "", None])
        elif pending_chat is not None and line.strip():
            pending_chat[4].append(line.strip())
    return start_info, entries


def parse_smapi_chat(lines, date_str):
    """Chat lines from the SMAPI log, formatted like chat-logs ('DATE HH:MM:SS Name: text')."""
    _, entries = _extract_smapi_entries(lines)
    return [
        f"{date_str} {ts_str} {spk}: {''.join(parts)}"
        for _sec, ts_str, is_chat, spk, parts in entries
        if is_chat
    ]


def parse_smapi_chat_dated(lines, end_date_str, end_sec=None):
    """Parse SMAPI ChatCommand lines and assign calendar dates across midnight rollovers."""
    from datetime import datetime, timedelta
    start_info, entries = _extract_smapi_entries(lines)
    if not any(e[2] for e in entries):
        return []

    if start_info is not None:
        local_sec, utc_date_str, utc_sec = start_info
        try:
            utc_dt = datetime.strptime(utc_date_str, "%Y-%m-%d").date()
            diff = local_sec - utc_sec
            if diff <= -43200:
                diff += 86400
            elif diff > 50400:
                diff -= 86400
            start_dt = datetime.combine(utc_dt, datetime.min.time()) + timedelta(seconds=utc_sec + diff)
            cur_date = start_dt.date()
            prev_sec = local_sec
            out = []
            for sec, ts_str, is_chat, spk, parts in entries:
                if sec < prev_sec - 300:
                    cur_date = cur_date + timedelta(days=1)
                prev_sec = sec
                if is_chat:
                    out.append(f"{cur_date.strftime('%Y-%m-%d')} {ts_str} {spk}: {''.join(parts)}")
            return out
        except ValueError:
            pass

    try:
        cur_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
    except ValueError:
        return []
    if end_sec is not None and entries[-1][0] > end_sec + 300:
        cur_date = cur_date - timedelta(days=1)
    dates = [None] * len(entries)
    next_sec = entries[-1][0]
    for i in range(len(entries) - 1, -1, -1):
        sec = entries[i][0]
        if i < len(entries) - 1 and sec > next_sec + 300:
            cur_date = cur_date - timedelta(days=1)
        dates[i] = cur_date
        next_sec = sec
    return [
        f"{dates[i].strftime('%Y-%m-%d')} {ts_str} {spk}: {''.join(parts)}"
        for i, (_sec, ts_str, is_chat, spk, parts) in enumerate(entries)
        if is_chat
    ]


_TRANSCRIPT_STAMP_RE = re.compile(r"^\[(第\s*\d+\s*年\s*[春夏秋冬]\s*\d+\s*日)\s*(\d{2}):(\d{2})\]")
_TRANSCRIPT_SAY_RE = re.compile(r"say\(\s*(\{.*?\})\s*\)")
_TRANSCRIPT_SAY_FALLBACK_RE = re.compile(r'"text"\s*:\s*"((?:\\.|[^"\\])*)"')
_TRANSCRIPT_TELL_RE = re.compile(r"💬\s*(\S+?)对你说：(.+)$")


def parse_transcript_chats(lines):
    """Extract (game_day, game_min, gtag, speaker, text) chat tuples from BlindWhaleFarmer transcript logs."""
    in_prompt = False
    out = []
    seen = set()
    for raw in lines:
        s = raw.strip()
        if s == "=== PROMPT ===":
            in_prompt = True
            continue
        if in_prompt:
            if s.startswith("请简短说明判断和计划"):
                in_prompt = False
            continue
        gm = _TRANSCRIPT_STAMP_RE.match(s)
        if not gm:
            continue
        game_day = re.sub(r"\s+", "", gm.group(1))
        hh, mm = int(gm.group(2)), int(gm.group(3))
        game_min = hh * 60 + mm
        gtag = f"[{game_day} {hh:02d}:{mm:02d}]"

        sm = _TRANSCRIPT_SAY_RE.search(raw)
        if sm:
            say_txt = ""
            try:
                data = json.loads(sm.group(1))
                if isinstance(data, dict):
                    say_txt = str(data.get("text") or "").strip()
            except (ValueError, TypeError):
                fm = _TRANSCRIPT_SAY_FALLBACK_RE.search(sm.group(1))
                if fm:
                    say_txt = fm.group(1).replace('\\"', '"').strip()
            if say_txt:
                key = (game_day, game_min, "Boss", say_txt)
                if key not in seen:
                    seen.add(key)
                    out.append((game_day, game_min, gtag, "Boss", say_txt))

        tm = _TRANSCRIPT_TELL_RE.search(raw)
        if tm:
            spk = tm.group(1).strip()
            body = re.split(r"\s*(?:🌿|📍|⚠)\s*", tm.group(2))[0].strip()
            if spk and body:
                key = (game_day, game_min, spk, body)
                if key not in seen:
                    seen.add(key)
                    out.append((game_day, game_min, gtag, spk, body))
    return out


def split_instructions(extra):
    """The static rules that precede the injected memory block in extraInstructions."""
    extra = extra or ""
    idx = extra.find(INJECTION_MARKER)
    return (extra[:idx] if idx >= 0 else extra).strip()
