#!/usr/bin/env python3
"""Build dashboard/data/wiki.json, enriched calendar.json, and PNG sprite atlases from extracted SDV 1.6 assets."""
import json
import math
import os
import re
import struct
import sys
import zlib

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
IMG_DIR = os.path.join(BASE_DIR, "static", "img")

SALAD_ID = "(O)196"
SALAD_PRICE = 110
SALAD_ENERGY = 113
SALAD_HEALTH = 50
SALAD_GPE = SALAD_PRICE / SALAD_ENERGY   # 0.97345...
SALAD_GPH = SALAD_PRICE / SALAD_HEALTH   # 2.20

SEASONS_CN = {0: "春", 1: "夏", 2: "秋", 3: "冬", "spring": "春", "summer": "夏", "fall": "秋", "winter": "冬", "Spring": "春", "Summer": "夏", "Fall": "秋", "Winter": "冬"}
WEATHER_CN = {"Sunny": "晴", "Rainy": "雨", "Both": "不限", "Any": "不限", "sunny": "晴", "rainy": "雨", "both": "不限"}

MAP_CN = {
    "Farm": "农场", "FarmHouse": "农舍", "Town": "鹈鹕镇", "Beach": "海滩",
    "Mountain": "深山", "Forest": "煤矿森林", "BusStop": "巴士站",
    "SeedShop": "皮埃尔杂货店", "Blacksmith": "铁匠铺", "Mine": "矿井入口",
    "Greenhouse": "温室", "Desert": "沙漠", "SandyHouse": "绿洲商店",
    "IslandSouth": "姜岛南端", "IslandNorth": "姜岛北部", "IslandWest": "姜岛西部",
    "IslandEast": "姜岛东部", "IslandHut": "雷欧小屋", "Woods": "秘密森林",
    "Sewer": "下水道", "Saloon": "星之果实餐吧", "Hospital": "哈维诊所",
    "ManorHouse": "镇长庄园", "JoshHouse": "乔治/艾芙琳家", "HaleyHouse": "海莉/艾米丽家",
    "LeahHouse": "莉亚小屋", "SamHouse": "山姆/乔迪家", "WizardHouse": "法师塔",
    "ScienceHouse": "罗宾木匠铺", "AnimalShop": "玛妮牧场", "FishShop": "威利渔具店",
    "ArchaeologyHouse": "博物馆", "JojaMart": "Joja超市", "CommunityCenter": "社区中心",
    "SebastianRoom": "塞巴斯蒂安房间", "ElliottHouse": "艾利欧特小屋", "HarveyRoom": "哈维房间",
    "Sunroom": "卡洛琳日光室", "Trailer": "潘妮房车", "Trailer_Big": "潘姆大房子",
    "Tent": "莱纳斯帐篷", "BathHouse_Pool": "温泉泳池", "BathHouse_WomensLocker": "温泉女更衣室",
    "BathHouse_MensLocker": "温泉男更衣室", "Railroad": "火车站", "Backwoods": "农场北小路",
    "AdventureGuild": "探险家公会", "Dwarf": "矿井矮人商店", "IslandSouthEastCave": "海盗湾",
    "bed": "回家睡觉", "MovieTheater": "电影院",
}

FISH_LOCATION_CN = {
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

NON_FISH_IDS = {"152", "153", "157"}

VIRTUAL_CATEGORIES = {
    "-4": {"id": "cat:-4", "name": "任意鱼类", "desc": "任意可在水中钓到或蟹笼捕获的鱼类"},
    "-5": {"id": "cat:-5", "name": "任意蛋类", "desc": "鸡、鸭、恐龙或鸵鸟产下的任意蛋类"},
    "-6": {"id": "cat:-6", "name": "任意奶类", "desc": "奶牛或山羊产下的任意奶类"},
    "-75": {"id": "cat:-75", "name": "任意蔬菜", "desc": "任意蔬菜类农产品"},
    "-79": {"id": "cat:-79", "name": "任意水果", "desc": "任意水果类农产品"},
    "-81": {"id": "cat:-81", "name": "任意采集品", "desc": "野外采集获得的任意植物"},
    "-777": {"id": "cat:-777", "name": "任意野生种子", "desc": "任意季节的野生采集种子"},
}

BUFF_LABELS = {
    "FarmingLevel": "耕种",
    "FishingLevel": "钓鱼",
    "MiningLevel": "采矿",
    "LuckLevel": "运气",
    "ForagingLevel": "采集",
    "MaxStamina": "最大体力",
    "MagneticRadius": "磁力范围",
    "Speed": "速度",
    "Defense": "防御",
    "Attack": "攻击",
    "CombatLevel": "战斗",
    "Immunity": "免疫",
}

SKILL_CN = {
    "Farming": "耕种", "Fishing": "钓鱼", "Mining": "采矿",
    "Foraging": "采集", "Combat": "战斗", "Luck": "运气",
}

ANIMAL_NAME_CN = {
    "White Chicken": "白鸡", "Brown Chicken": "棕鸡", "Blue Chicken": "蓝鸡",
    "Void Chicken": "虚空鸡", "Golden Chicken": "金鸡", "Duck": "鸭",
    "Rabbit": "兔子", "Dinosaur": "恐龙", "White Cow": "白奶牛",
    "Brown Cow": "棕奶牛", "Goat": "山羊", "Sheep": "绵羊",
    "Pig": "猪", "Ostrich": "鸵鸟",
}

FESTIVAL_GUIDES = {
    "复活节": {
        "time": "09:00 – 14:00 进入镇上广场",
        "summary": "参加彩蛋寻宝比赛，50 秒内捡到至少 9 个彩蛋即可赢过阿比盖尔。",
        "tips": [
            "首次获胜奖品为「草帽」，之后每年获胜奖励 1,000g。",
            "皮埃尔摊位可买【草莓种子】（100g/颗，春季高收益王者），建议提前备好现金。",
            "14:00 前进场，结束后自动回到农场 22:00，当天剩余体力注意提前用掉。"
        ],
        "shop": ["草莓种子 (100g)", "毛绒兔子 (2,000g)", "草坪火烈鸟 (400g)"]
    },
    "沙漠节": {
        "time": "全天（06:00 – 次日 02:00，春 15–17 日连开 3 天）",
        "summary": "1.6 新增大型节日：巴士免费直达，在沙漠刷三色蛋换稀有商品、接沙漠钓鱼/下矿挑战、吃免费增益料理。",
        "tips": [
            "每天找厨师点一道「免费组合菜」（加攻/防/速/运），可与普通食物 Buff 叠加！",
            "马龙有沙漠矿层数挑战、威利有钓鱼挑战，完成给大量「三色蛋」。",
            "每天会有 2 位村民摆限定摊位，卖专属武器/家具/种子（如潘妮、艾米丽、山姆等）。"
        ],
        "shop": ["魔法糖冰棍（限定）", "村民专属摊位物品", "沙漠神秘盒/卡利科雕像"]
    },
    "花舞节": {
        "time": "09:00 – 14:00 进入煤矿森林",
        "summary": "与可结婚村民共舞（需该角色好感度达到 4 颗心），共舞可直接增加 1 颗心（250 好感）。",
        "tips": [
            "皮埃尔摊位卖「木桶花盆」配方（250g）和「珍稀稻草人 #5」（2,500g）。",
            "如果还没找舞伴但有高心 NPC，进场后先对话邀请再找镇长开始跳舞。"
        ],
        "shop": ["木桶花盆配方 (250g)", "珍稀稻草人 #5 (2,500g)", "蒲公英 / 韭葱"]
    },
    "夏威夷宴会": {
        "time": "09:00 – 14:00 进入海滩",
        "summary": "全镇每人往大锅里放 1 样食材，州长品尝后决定全镇村民好感度增减（完美汤+120 好感）。",
        "tips": [
            "联机模式下「每位在线玩家」都要往锅里放东西！",
            "推荐放：金星/铱星【紫蘑菇】【大海参】【松露】【奶酪】【杨桃】【花椰菜】，稳拿最高评价。",
            "千万不要放毒蘑菇（红蘑菇）、河豚或镇长的紫色短裤（会触发恶搞剧情且不加好感）。"
        ],
        "shop": ["海滩装饰/夏威夷图腾柱"]
    },
    "鳟鱼大赛": {
        "time": "06:10 – 次日 02:00 煤矿森林河边（夏 20–21 日）",
        "summary": "1.6 新增钓鱼节：全天在煤矿森林河里钓虹鳟鱼，有 33% 概率额外钓到「黄金标签」。",
        "tips": [
            "只在「煤矿森林」的河流/湖泊中能钓到黄金标签，提前准备好鱼饵和高级鱼竿。",
            "黄金标签可找门口帐篷兑换：10 个账篷帐（Tent Kit）、农场传送图腾、钻石、高级洒水器等。",
            "节日不停时间，注意留时间回家睡觉或带上在当地用的露营帐篷。"
        ],
        "shop": ["黄金标签兑换：帐篷 / 钻石 / 高级洒水器 / 蟹笼 / 传送图腾"]
    },
    "月光水母之舞": {
        "time": "22:00 – 24:00 进入海滩",
        "summary": "夏末夜晚观赏荧光水母游过海滩，氛围向节日，结束时直接回到农场 24:00。",
        "tips": [
            "22:00 才开门，白天可以正常安排下矿或干农活，晚上 10 点后再过去。",
            "皮埃尔摊位可买「海盗旗」和「水母火把」。"
        ],
        "shop": ["海盗旗 (1,500g)", "水母火把 (500g)", "夏威夷花环"]
    },
    "鱿鱼节": {
        "time": "06:10 – 次日 02:00 海滩（秋 12–13 日）",
        "summary": "1.6 新增海滩钓鱼节：全天全时段在海滩都能钓到「鱿鱼」，按累计钓到数量领奖。",
        "tips": [
            "秋 12/13 日两天即使晴天白天也能钓到鱿鱼，建议搭配「鱿鱼诱饵」或「高级鱼饵」。",
            "第一天钓满 10 条 / 第二天钓满 10 条分别有 4 个档位奖励（含谜之盒、海沫布丁、鱿鱼帽、珍珠等）。"
        ],
        "shop": ["按当日累计钓鱿鱼数免费领 4 档奖品（含海沫布丁/珍珠/鱿鱼帽）"]
    },
    "星露谷展览会": {
        "time": "09:00 – 15:00 进入镇上广场",
        "summary": "摆放 9 件展示品参与农产品评比（拿 90+ 分得 1,000 星币），并用星币兑换商店大奖。",
        "tips": [
            "评比计分覆盖 6 大类（动物制品/工匠/料理/鱼/采集/矿物/水果/蔬菜），选 9 件不同类别的金/铱星高价物轻松破 100 分。",
            "缺星币可去绿色转盘小游戏：压「绿色」长期期望为正（大约 75% 胜率），几分钟就能刷满。",
            "必买：星之果实（2,000 星币，永久+34体力上限，限一次）和珍稀稻草人 #1。"
        ],
        "shop": ["星之果实 (2,000 星币)", "珍稀稻草人 #1 (800 星币)", "软呢帽 (1,000 星币)"]
    },
    "万灵节": {
        "time": "22:00 – 23:50 进入镇上广场",
        "summary": "探索镇上的黑暗迷宫拿尽头的「黄金南瓜」（售价 2,500g，全镇通用最爱礼物之一）。",
        "tips": [
            "奇数年与偶数年迷宫路线不同：尽头问号牌后方通常有隐藏穿墙通道（走树篱左上方）。",
            "皮埃尔摊位卖「珍稀稻草人 #2」（2,000g）和「南瓜灯配方」（2,000g）。"
        ],
        "shop": ["珍稀稻草人 #2 (2,000g)", "南瓜灯配方 (2,000g)", "墓碑/墓地装饰"]
    },
    "冰雪节": {
        "time": "09:00 – 14:00 进入煤矿森林",
        "summary": "参加冰钓比赛，2 分钟内钓到至少 5 条鱼即可击败威利赢得冠军。",
        "tips": [
            "首次夺冠奖励：水手帽 + 带刺铁钩 + 磁铁 + 精装旋式鱼饵；之后每年夺冠给 2,000g。",
            "旅行货车在冰雪节也有摊位，记得顺路看一下有没有稀有种子或收集品。"
        ],
        "shop": ["旅行货车摊位随机商品"]
    },
    "夜市": {
        "time": "17:00 – 次日 02:00 海滩（冬 15–17 日）",
        "summary": "连续三晚的大型海上集市，每天都有免费咖啡、潜水艇深海钓鱼、美人鱼表演和不同画作/种子摊。",
        "tips": [
            "必去「潜水艇」（1,000g 下潜）：全游戏唯一能钓到「午夜鱿鱼」「幽灵鱼」「水滴鱼」的地方！",
            "「美人鱼船」可看表演并按顺序敲贝壳领 1 颗「珍珠」（1-5-4-2-3）。",
            "魔法师摊位第一晚卖春季种子、第二晚卖夏季种子、第三晚卖秋季种子，可提前囤货。"
        ],
        "shop": ["潜水艇深海垂钓 (1,000g)", "跨季全套种子", "咖啡商免费咖啡", "限定画作与稻草人 #7/#8"]
    },
    "冬日星盛宴": {
        "time": "09:00 – 14:00 进入镇上广场",
        "summary": "圣诞节活动：给抽签指定的神秘朋友送一份礼物（好感加成 ×5 倍！），并收到另一位村民回礼。",
        "tips": [
            "在 18 号刘易斯来信里能看到你的神秘送礼对象，带上他的「铱星最爱礼物」直接加 400+ 好感（超过 1.5 颗心）。",
            "茶具（Tea Set）是本节日专属极低概率回礼。"
        ],
        "shop": ["皮埃尔冬日星装饰摊"]
    }
}


def load_json(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def write_png(path, width, height, rgba_bytes):
    """Write an RGBA PNG using stdlib zlib + struct (no PIL required)."""
    raw = bytearray()
    stride = width * 4
    mv = memoryview(rgba_bytes)
    for y in range(height):
        raw.append(0)  # filter type 0
        raw.extend(mv[y * stride:(y + 1) * stride])
    compressed = zlib.compress(bytes(raw), level=9)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def crop_rgba(src, src_w, src_h, sx, sy, sw, sh):
    out = bytearray(sw * sh * 4)
    for y in range(sh):
        ry = sy + y
        if ry < 0 or ry >= src_h:
            continue
        for x in range(sw):
            rx = sx + x
            if rx < 0 or rx >= src_w:
                continue
            si = (ry * src_w + rx) * 4
            di = (y * sw + x) * 4
            out[di:di + 4] = src[si:si + 4]
    return bytes(out)


def scale_nearest_into_cell(src, sw, sh, cell_size=96, pad=4):
    """Scale (sw, sh) with nearest-neighbor to fit inside cell_size x cell_size, bottom-centered."""
    avail = cell_size - pad * 2
    scale = min(avail / max(1, sw), avail / max(1, sh))
    dw = max(1, int(round(sw * scale)))
    dh = max(1, int(round(sh * scale)))
    ox = (cell_size - dw) // 2
    oy = cell_size - pad - dh
    cell = bytearray(cell_size * cell_size * 4)
    for y in range(dh):
        sy = min(sh - 1, int(y * sh / dh))
        for x in range(dw):
            sx = min(sw - 1, int(x * sw / dw))
            si = (sy * sw + sx) * 4
            di = ((oy + y) * cell_size + (ox + x)) * 4
            cell[di:di + 4] = src[si:si + 4]
    return bytes(cell)


def blit_cell(atlas, atlas_w, cell_bytes, cw, ch, col, row):
    ox = col * cw
    oy = row * ch
    for y in range(ch):
        si = y * cw * 4
        di = ((oy + y) * atlas_w + ox) * 4
        atlas[di:di + cw * 4] = cell_bytes[si:si + cw * 4]


class StringResolver:
    def __init__(self, json_root):
        self.tables = {}
        strings_dir = os.path.join(json_root, "Strings")
        if os.path.isdir(strings_dir):
            for fn in os.listdir(strings_dir):
                if not fn.endswith(".json"):
                    continue
                name = fn[:-5]
                try:
                    self.tables[name] = load_json(os.path.join(strings_dir, fn))
                except Exception:
                    pass

    def lookup(self, asset, key):
        # Prefer .zh-CN table
        for cand in (f"{asset}.zh-CN", asset):
            tbl = self.tables.get(cand)
            if isinstance(tbl, dict) and key in tbl:
                return str(tbl[key])
        return None

    def resolve(self, text):
        if not text:
            return ""
        s = str(text)
        def repl(m):
            inner = m.group(1)
            if ":" not in inner:
                return inner
            asset_part, key = inner.split(":", 1)
            asset_name = asset_part.replace("\\", "/").split("/")[-1]
            found = self.lookup(asset_name, key)
            return found if found is not None else inner
        # Handle nested or single LocalizedText
        for _ in range(3):
            ns = re.sub(r"\[LocalizedText ([^\]]+)\]", repl, s)
            if ns == s:
                break
            s = ns
        return s.strip()


def norm_item_id(raw):
    raw = str(raw or "").strip()
    if not raw:
        return ""
    if raw.startswith("(") and ")" in raw:
        return raw
    if raw.startswith("-"):
        return f"cat:{raw}"
    return f"(O){raw}"


def _fmt_hhmm(raw):
    v = int(raw)
    h, m = v // 100, v % 100
    return f"{h:02d}:{m:02d}"


def _hm_ampm_to_24(h_str, ampm):
    h = int(h_str)
    if ampm.lower() == "am":
        h = 0 if h == 12 else h
    else:
        h = 12 if h == 12 else h + 12
    return f"{h:02d}:00"


def format_fish_time_cn(raw):
    s = str(raw or "").strip()
    if not s or s.lower() in ("anytime", "any", "600 2600"):
        return "全天"
    parts = s.split()
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        return f"{_fmt_hhmm(parts[0])}–{_fmt_hhmm(parts[1])}"
    if len(parts) >= 4 and all(p.isdigit() for p in parts[:4]):
        return f"{_fmt_hhmm(parts[0])}–{_fmt_hhmm(parts[1])}、{_fmt_hhmm(parts[2])}–{_fmt_hhmm(parts[3])}"
    wins = re.findall(r"(\d{1,2})\s*(am|pm)\s*[–-]\s*(\d{1,2})\s*(am|pm)", s, re.I)
    if wins:
        return "、".join(f"{_hm_ampm_to_24(a, b)}–{_hm_ampm_to_24(c, d)}" for a, b, c, d in wins)
    return s


def parse_unlock(cond, strings, is_cooking=False):
    cond = (cond or "").strip()
    if not cond or cond == "default":
        return "初始"
    parts = cond.split()
    kind = parts[0]
    if kind == "f" and len(parts) >= 3:
        npc = strings.lookup("NPCNames", parts[1]) or parts[1]
        return f"{npc} {parts[2]}心"
    if kind == "s" and len(parts) >= 3:
        sk = SKILL_CN.get(parts[1], parts[1])
        return f"{sk} Lv.{parts[2]}"
    if kind == "l":
        if is_cooking:
            return "酱料女皇 / 餐吧"
        return "初始" if len(parts) >= 2 and parts[1] == "0" else "商店 / 技能"
    if kind == "Quest":
        return "任务解锁"
    if cond.lower() in ("null", "none"):
        return "酱料女皇 / 餐吧" if is_cooking else "商店 / 任务"
    return "特殊解锁"


def clean_map_note(raw):
    return re.sub(r'"[^"]*"', "", raw).strip()


def parse_schedules(sched_dict):
    out = {}
    for k, raw in (sched_dict or {}).items():
        if k.startswith("marriage_") or not isinstance(raw, str) or raw.startswith("GOTO "):
            if isinstance(raw, str) and raw.startswith("GOTO "):
                out[k] = {"goto": raw[5:].strip()}
            continue
        steps = []
        for seg in raw.split("/"):
            seg = seg.strip()
            if not seg or seg.startswith("MAIL "):
                continue
            if seg.startswith("GOTO "):
                steps.append({"goto": seg[5:].strip()})
                continue
            toks = clean_map_note(seg).split()
            if len(toks) < 2:
                continue
            t_raw = toks[0]
            if not t_raw.isdigit():
                continue
            t_val = int(t_raw)
            hh, mm = t_val // 100, t_val % 100
            time_str = f"{hh:02d}:{mm:02d}"
            loc = toks[1]
            if loc == "bed":
                map_cn = "回家睡觉"
            else:
                map_cn = MAP_CN.get(loc, loc)
            steps.append({"time": time_str, "t": t_val, "map": loc, "mapCn": map_cn})
        if steps:
            out[k] = steps
    return out


def compute_edibility(price, edibility):
    if edibility is None or edibility <= 0:
        return None
    energy = math.ceil(edibility * 2.5)
    health = math.floor(energy * 0.45)
    gpe = round(price / energy, 2) if energy > 0 else None
    gph = round(price / health, 2) if health > 0 else None
    better_e = (price / energy) <= SALAD_GPE + 1e-9 if energy > 0 else False
    better_h = (price / health) <= SALAD_GPH + 1e-9 if health > 0 else False
    verdict = "eat" if (better_e or better_h) else "sell"
    return {
        "edibility": edibility,
        "energy": energy,
        "health": health,
        "goldPerEnergy": gpe,
        "goldPerHealth": gph,
        "eatBetterEnergy": better_e,
        "eatBetterHealth": better_h,
        "eatVerdict": verdict,
    }


def parse_buffs(raw_buffs):
    if not raw_buffs:
        return []
    out = []
    for b in raw_buffs:
        dur = int(b.get("Duration") or 0)
        attrs = b.get("CustomAttributes") or {}
        effects = []
        for ak, lbl in BUFF_LABELS.items():
            val = attrs.get(ak) or 0
            if val:
                v_int = int(val) if float(val).is_integer() else round(float(val), 1)
                effects.append({"stat": ak, "label": lbl, "value": v_int})
        if effects:
            mins, secs = divmod(dur, 60)
            dur_str = f"{mins}分{secs:02d}秒" if mins else f"{secs}秒"
            out.append({"durationSec": dur, "durationText": dur_str, "effects": effects})
    return out


def build(sdv_out_dir):
    json_dir = os.path.join(sdv_out_dir, "json")
    tex_dir = os.path.join(sdv_out_dir, "tex")
    tex_meta = {t["rel"]: t for t in load_json(os.path.join(sdv_out_dir, "textures.json"))}
    strings = StringResolver(json_dir)

    # 1. Copy/build PNG sprite sheets
    sprites = {}
    sheet_specs = [
        ("objects", "Maps/springobjects", 16, 16),
        ("objects2", "TileSheets/Objects_2", 16, 16),
        ("weapons", "TileSheets/weapons", 16, 16),
        ("craftables", "TileSheets/Craftables", 16, 32),
        ("tools", "TileSheets/tools", 16, 16),
        ("hats", "Characters/Farmer/hats", 20, 20),
    ]
    for key, rel, tw, th in sheet_specs:
        meta = tex_meta[rel]
        rgba = open(os.path.join(tex_dir, rel + ".rgba"), "rb").read()
        out_png = os.path.join(IMG_DIR, f"{key}.png")
        write_png(out_png, meta["w"], meta["h"], rgba)
        sprites[key] = {
            "url": f"/static/img/{key}.png",
            "tileW": tw, "tileH": th,
            "cols": meta["w"] // tw,
            "sheetW": meta["w"], "sheetH": meta["h"],
        }

    # 2. Load core data JSONs
    objs_raw = load_json(os.path.join(json_dir, "Data/Objects.json"))
    bigs_raw = load_json(os.path.join(json_dir, "Data/BigCraftables.json"))
    crops_raw = load_json(os.path.join(json_dir, "Data/Crops.json"))
    fish_raw = load_json(os.path.join(json_dir, "Data/Fish.json"))
    cook_raw = load_json(os.path.join(json_dir, "Data/CookingRecipes.json"))
    craft_raw = load_json(os.path.join(json_dir, "Data/CraftingRecipes.json"))
    blds_raw = load_json(os.path.join(json_dir, "Data/Buildings.json"))
    weap_raw = load_json(os.path.join(json_dir, "Data/Weapons.json"))
    boots_en = load_json(os.path.join(json_dir, "Data/Boots.json"))
    boots_zh = load_json(os.path.join(json_dir, "Data/Boots.zh-CN.json"))
    hats_en = load_json(os.path.join(json_dir, "Data/hats.json"))
    hats_zh = load_json(os.path.join(json_dir, "Data/hats.zh-CN.json"))
    tools_raw = load_json(os.path.join(json_dir, "Data/Tools.json"))
    gifts_zh = load_json(os.path.join(json_dir, "Data/NPCGiftTastes.zh-CN.json"))
    chars_raw = load_json(os.path.join(json_dir, "Data/Characters.json"))
    animals_raw = load_json(os.path.join(json_dir, "Data/FarmAnimals.json"))
    shops_raw = load_json(os.path.join(json_dir, "Data/Shops.json"))
    ench_cn = load_json(os.path.join(json_dir, "Strings/EnchantmentNames.zh-CN.json"))
    s16_cn = load_json(os.path.join(json_dir, "Strings/1_6_Strings.zh-CN.json"))
    ui_cn = load_json(os.path.join(json_dir, "Strings/UI.zh-CN.json"))

    # Existing dashboard crop & fish CN tables for extra rich fields
    cal_data = load_json(os.path.join(DATA_DIR, "calendar.json"))
    existing_crops = {c["name"]: c for c in load_json(os.path.join(DATA_DIR, "crops.json"))}
    existing_fish = {f["name"]: f for f in load_json(os.path.join(DATA_DIR, "fish.json"))}

    items = {}

    def ensure_item(qid, base_dict):
        if qid not in items:
            items[qid] = base_dict
        return items[qid]

    # Objects -> (O)<key>
    for raw_id, obj in objs_raw.items():
        qid = f"(O){raw_id}"
        tex = obj.get("Texture") or ""
        sheet = "objects2" if "Objects_2" in tex else "objects"
        idx = int(obj.get("SpriteIndex") or 0)
        name = strings.resolve(obj.get("DisplayName")) or obj.get("Name") or raw_id
        desc = strings.resolve(obj.get("Description"))
        price = int(obj.get("Price") or 0)
        ed = compute_edibility(price, obj.get("Edibility"))
        buffs = parse_buffs(obj.get("Buffs"))
        typ = obj.get("Type") or ""
        cat = int(obj.get("Category") or 0)
        shippable = (
            not obj.get("ExcludeFromShippingCollection", False)
            and typ not in ("Quest", "Arch", "Minerals", "Ring", "Litter", "asdf")
            and cat not in (-9, -999, 0)
        )
        # Note: in SDV 1.6 shipping collection uses Object.isPotentialBasicShipped(id, cat, type)
        QUALITY_4_CATS = {-75, -79, -80, -81, -4, -5, -6, -18, -26, -27}
        has_q = "2" if (typ == "Cooking" or cat == -7) else ("4" if cat in QUALITY_4_CATS else None)
        item = {
            "id": qid,
            "rawId": raw_id,
            "name": name,
            "en": obj.get("Name") or raw_id,
            "desc": desc,
            "icon": [sheet, idx],
            "kind": typ,
            "category": cat,
            "price": price,
            "hasQuality": has_q,
            "isDrink": bool(obj.get("IsDrink")),
            "edible": ed,
            "buffs": buffs,
            "usedInCook": [],
            "usedInCraft": [],
            "usedInBuildings": [],
            "usedInMachines": [],
            "usedInUpgrade": [],
            "lovedBy": [],
            "likedBy": [],
        }
        items[qid] = item

    # Refine shippable exact list using SDV 1.6 rules:
    # Basic shipped = Type in (Basic, Fish, Cooking, Seeds, Minerals?, Artisan?) -- actually SDV Object.isPotentialBasicShipped excludes:
    # category == 0 or category in (-999,-103,-102,-99,-98,-97,-96,-95,-94,-24,-22,-21,-20,-19,-16,-12,-9,-8,-7,-2), plus ExcludeFromShippingCollection, plus type == "Arch"/"Minerals"/"Quest"/"Crafting"/"Ring"
    # Wait: crops, forage, fish? Fish has its own tab! Cooking has its own tab! Let's compute exact Full Shipment set:
    EXCLUDED_SHIP_CATS = {0, -999, -103, -102, -99, -98, -97, -96, -95, -94, -24, -22, -21, -20, -19, -16, -12, -9, -8, -7, -4, -2}
    # Wait: -4 is Fish (excluded from BasicShipped collection!), -7 is Cooking (excluded!), -2 is Minerals, -12 is Gems, -74 is Seeds!
    EXCLUDED_SHIP_CATS.add(-74)
    EXCLUDED_SHIP_TYPES = {"Arch", "Minerals", "Cooking", "Fish", "Quest", "Ring", "Seeds", "Crafting", "asdf", "Litter"}
    # Also exclude 1.6 special non-shipped items like Golden Walnut (73), Qi Gem (858), Qi Fruit? No, Qi Fruit (890) IS ExcludeFromShippingCollection=true.
    shippable_ids = []
    for qid, it in items.items():
        raw = objs_raw.get(it["rawId"])
        if not raw:
            continue
        if raw.get("ExcludeFromShippingCollection"):
            continue
        if it["category"] in EXCLUDED_SHIP_CATS or it["kind"] in EXCLUDED_SHIP_TYPES:
            continue
        if it["price"] <= 0 and it["rawId"] not in ("388", "390"):
            continue
        if it["rawId"] in ("73", "858", "926", "928", "872"):
            continue
        it["shippable"] = True
        shippable_ids.append(qid)

    # BigCraftables -> (BC)<key>
    for raw_id, bc in bigs_raw.items():
        qid = f"(BC){raw_id}"
        idx = int(bc.get("SpriteIndex") or 0)
        items[qid] = {
            "id": qid,
            "rawId": raw_id,
            "name": strings.resolve(bc.get("DisplayName")) or bc.get("Name") or raw_id,
            "en": bc.get("Name") or raw_id,
            "desc": strings.resolve(bc.get("Description")),
            "icon": ["craftables", idx],
            "kind": "BigCraftable",
            "category": -9,
            "price": int(bc.get("Price") or 0),
            "edible": None,
            "buffs": [],
            "usedInCook": [],
            "usedInCraft": [],
            "usedInBuildings": [],
            "usedInMachines": [],
            "lovedBy": [],
            "likedBy": [],
        }

    # Weapons -> (W)<key>
    WEAP_TYPE_CN = {0: "剑", 1: "匕首", 2: "锤/棍", 3: "剑", 4: "弹弓"}
    for raw_id, wp in weap_raw.items():
        qid = f"(W){raw_id}"
        idx = int(wp.get("SpriteIndex") or 0)
        wtype = int(wp.get("Type") or 0)
        items[qid] = {
            "id": qid,
            "rawId": raw_id,
            "name": strings.resolve(wp.get("DisplayName")) or wp.get("Name") or raw_id,
            "en": wp.get("Name") or raw_id,
            "desc": strings.resolve(wp.get("Description")),
            "icon": ["weapons", idx],
            "kind": "Weapon",
            "category": -98,
            "price": 0,
            "edible": None,
            "buffs": [],
            "equip": {
                "slot": "weapon",
                "slotCn": WEAP_TYPE_CN.get(wtype, "武器"),
                "minDmg": wp.get("MinDamage"),
                "maxDmg": wp.get("MaxDamage"),
                "speed": wp.get("Speed"),
                "defense": wp.get("Defense"),
                "critChance": wp.get("CritChance"),
                "critMult": wp.get("CritMultiplier"),
                "knockback": wp.get("Knockback"),
                "area": wp.get("AreaOfEffect"),
                "mineLevel": wp.get("MineMinLevel"),
            },
            "usedInCook": [], "usedInCraft": [], "usedInBuildings": [], "usedInMachines": [], "usedInUpgrade": [], "lovedBy": [], "likedBy": [],
        }

    # Boots -> (B)<key>
    for raw_id, val in boots_en.items():
        parts_en = str(val).split("/")
        parts_zh = str(boots_zh.get(raw_id, val)).split("/")
        name = parts_zh[6] if len(parts_zh) > 6 else (parts_zh[0] if parts_zh else raw_id)
        en = parts_en[6] if len(parts_en) > 6 else parts_en[0]
        desc = parts_zh[1] if len(parts_zh) > 1 else ""
        price = int(parts_en[2]) if len(parts_en) > 2 and parts_en[2].isdigit() else 0
        defense = int(parts_en[3]) if len(parts_en) > 3 and parts_en[3].lstrip("-").isdigit() else 0
        immunity = int(parts_en[4]) if len(parts_en) > 4 and parts_en[4].lstrip("-").isdigit() else 0
        # Boots share icons on springobjects index? Actually Boots in Data/Boots use ColorIndex + sprite 504..515 / 804 / 853..878
        obj_icon_idx = int(raw_id) if raw_id.isdigit() and int(raw_id) < 1000 else 504
        items[f"(B){raw_id}"] = {
            "id": f"(B){raw_id}",
            "rawId": raw_id,
            "name": name,
            "en": en,
            "desc": desc,
            "icon": ["objects", obj_icon_idx if obj_icon_idx < 936 else 504],
            "kind": "Boots",
            "category": -97,
            "price": price,
            "edible": None,
            "buffs": [],
            "equip": {"slot": "boots", "slotCn": "鞋子", "defense": defense, "immunity": immunity},
            "usedInCook": [], "usedInCraft": [], "usedInBuildings": [], "usedInMachines": [], "lovedBy": [], "likedBy": [],
        }

    # Rings already exist in Objects with Type == "Ring"
    for qid, it in items.items():
        if it.get("kind") == "Ring" and "equip" not in it:
            it["equip"] = {"slot": "ring", "slotCn": "戒指"}

    # Tools -> (T)<key>
    for raw_id, tl in tools_raw.items():
        qid = f"(T){raw_id}"
        menu_idx = int(tl.get("MenuSpriteIndex") if tl.get("MenuSpriteIndex") is not None else -1)
        spr_idx = int(tl.get("SpriteIndex") or 0)
        idx = menu_idx if menu_idx >= 0 else spr_idx
        items[qid] = {
            "id": qid,
            "rawId": raw_id,
            "name": strings.resolve(tl.get("DisplayName")) or tl.get("Name") or raw_id,
            "en": tl.get("Name") or raw_id,
            "desc": strings.resolve(tl.get("Description")),
            "icon": ["tools", idx],
            "kind": "Tool",
            "category": -99,
            "price": int(tl.get("SalePrice") or 0),
            "edible": None,
            "buffs": [],
            "equip": {"slot": "tool", "slotCn": "工具"},
            "usedInCook": [], "usedInCraft": [], "usedInBuildings": [], "usedInMachines": [], "usedInUpgrade": [], "lovedBy": [], "likedBy": [],
        }

    # Hats -> (H)<id>
    for raw_id, val in hats_en.items():
        if not str(raw_id).isdigit():
            continue
        hid_int = int(raw_id)
        parts_en = str(val).split("/")
        parts_zh = str(hats_zh.get(raw_id, val)).split("/")
        name = parts_zh[5] if len(parts_zh) > 5 and parts_zh[5] else parts_zh[0]
        en = parts_en[0] if parts_en else raw_id
        desc = parts_zh[1] if len(parts_zh) > 1 else ""
        # Front-facing hat sprite in hats.png (12 cols, each hat uses 4 rows of 12 cols)
        hat_idx = (hid_int // 12) * 4 * 12 + (hid_int % 12)
        items[f"(H){raw_id}"] = {
            "id": f"(H){raw_id}",
            "rawId": raw_id,
            "name": name,
            "en": en,
            "desc": desc,
            "icon": ["hats", hat_idx],
            "kind": "Hat",
            "category": -95,
            "price": 0,
            "edible": None,
            "buffs": [],
            "usedInCook": [], "usedInCraft": [], "usedInBuildings": [], "usedInMachines": [], "usedInUpgrade": [], "lovedBy": [], "likedBy": [],
        }

    # Upgrade chains for Tools, Scythes, Fishing Rods, and Galaxy -> Infinity Weapons
    def register_chain(steps):
        chain_ids = [s["id"] for s in steps if s["id"] in items]
        for idx, st in enumerate(steps):
            sid = st["id"]
            if sid not in items:
                continue
            prev_id = steps[idx - 1]["id"] if idx > 0 and steps[idx - 1]["id"] in items else None
            next_id = steps[idx + 1]["id"] if idx + 1 < len(steps) and steps[idx + 1]["id"] in items else None
            mats = st.get("materials") or []
            items[sid]["upgrade"] = {
                "prev": prev_id,
                "next": next_id,
                "chain": chain_ids,
                "cost": st.get("cost") or 0,
                "materials": mats,
                "venue": st.get("venue") or "",
                "note": st.get("note") or "",
            }
            for m in mats:
                mid = m["id"]
                if mid in items:
                    u = items[mid].setdefault("usedInUpgrade", [])
                    if sid not in [x["id"] for x in u]:
                        u.append({"id": sid, "name": items[sid]["name"], "qty": m["qty"]})

    bs_tiers = [
        ("Copper", 2000, "(O)334"),
        ("Steel", 5000, "(O)335"),
        ("Gold", 10000, "(O)336"),
        ("Iridium", 25000, "(O)337"),
    ]
    for base in ("Pickaxe", "Axe", "Hoe", "WateringCan"):
        steps = [{"id": f"(T){base}", "cost": 0, "materials": [], "venue": "初始工具", "note": ""}]
        for pref, cost, bar in bs_tiers:
            steps.append({"id": f"(T){pref}{base}", "cost": cost, "materials": [{"id": bar, "qty": 5}], "venue": "铁匠铺 (2天)", "note": ""})
        register_chain(steps)

    tc_steps = [{"id": f"(T){pref}TrashCan", "cost": cost // 2, "materials": [{"id": bar, "qty": 5}], "venue": "铁匠铺 (2天)", "note": "回收丢弃物品价值"} for pref, cost, bar in bs_tiers]
    register_chain(tc_steps)

    pan_steps = [{"id": "(T)Pan", "cost": 0, "materials": [], "venue": "鱼缸收集包解锁", "note": ""}]
    for pref, cost, bar in bs_tiers[1:]:
        pan_steps.append({"id": f"(T){pref}Pan", "cost": cost, "materials": [{"id": bar, "qty": 5}], "venue": "铁匠铺 (2天)", "note": ""})
    register_chain(pan_steps)

    register_chain([
        {"id": "(T)TrainingRod", "cost": 25, "materials": [], "venue": "威利渔具店", "note": "仅能钓普通鱼"},
        {"id": "(T)BambooPole", "cost": 500, "materials": [], "venue": "威利赠予 / 渔具店", "note": ""},
        {"id": "(T)FiberglassRod", "cost": 1800, "materials": [], "venue": "渔具店 (钓鱼 Lv.2)", "note": "可装鱼饵"},
        {"id": "(T)IridiumRod", "cost": 7500, "materials": [], "venue": "渔具店 (钓鱼 Lv.6)", "note": "可装鱼饵+浮标"},
        {"id": "(T)AdvancedIridiumRod", "cost": 0, "materials": [], "venue": "精通山洞 (钓鱼精通)", "note": "可装 2 个浮标"},
    ])

    register_chain([
        {"id": "(W)47", "cost": 0, "materials": [], "venue": "初始武器", "note": ""},
        {"id": "(W)53", "cost": 0, "materials": [], "venue": "采石场矿洞尽头", "note": "割草更高概率出干草"},
        {"id": "(W)66", "cost": 0, "materials": [], "venue": "精通山洞 (耕种精通)", "note": "可直接收割所有作物"},
    ])

    inf_mats = [{"id": "(O)896", "qty": 3}, {"id": "(O)848", "qty": 60}]
    register_chain([
        {"id": "(W)4", "cost": 0, "materials": [{"id": "(O)74", "qty": 1}], "venue": "沙漠三柱中心献祭", "note": "解锁后探险家公会也可 50,000g 购买"},
        {"id": "(W)62", "cost": 0, "materials": inf_mats, "venue": "姜岛火山锻造台", "note": "3次银河之魂锻造合成为无限之刃"},
    ])
    register_chain([
        {"id": "(W)29", "cost": 75000, "materials": [], "venue": "探险家公会 (需已解锁银河剑)", "note": ""},
        {"id": "(W)63", "cost": 0, "materials": inf_mats, "venue": "姜岛火山锻造台", "note": "3次银河之魂锻造合成为无限之锤"},
    ])
    register_chain([
        {"id": "(W)23", "cost": 35000, "materials": [], "venue": "探险家公会 (需已解锁银河剑)", "note": ""},
        {"id": "(W)64", "cost": 0, "materials": inf_mats, "venue": "姜岛火山锻造台", "note": "3次银河之魂锻造合成为无限匕首"},
    ])

    # Crops metadata -> attach to harvest item
    for seed_raw, crop in crops_raw.items():
        hid = norm_item_id(crop.get("HarvestItemId"))
        if hid not in items:
            continue
        days = crop.get("DaysInPhase") or []
        growth = sum(days)
        regrow = crop.get("RegrowDays") or -1
        seasons = [SEASONS_CN.get(s, s) for s in (crop.get("Seasons") or [])]
        seed_id = norm_item_id(seed_raw)
        seed_item = items.get(seed_id)
        seed_price = seed_item["price"] * 2 if seed_item and seed_item["price"] > 0 else None
        ec = existing_crops.get(items[hid]["en"])
        if ec and ec.get("seed_buy_price") is not None:
            seed_price = ec["seed_buy_price"]
        items[hid]["crop"] = {
            "seasons": seasons,
            "growthDays": growth,
            "regrowDays": regrow if regrow > 0 else None,
            "seedId": seed_id if seed_id in items else None,
            "seedName": seed_item["name"] if seed_item else "",
            "seedPrice": seed_price,
            "harvestMin": int(crop.get("HarvestMinStack") or 1),
            "harvestMax": int(crop.get("HarvestMaxStack") or 1),
            "extraChance": float(crop.get("ExtraHarvestChance") or 0.0),
            "isRaised": bool(crop.get("IsRaised", False)),
            "isPaddy": bool(crop.get("IsPaddyCrop", False)),
        }

    # Fish metadata -> attach to fish item
    fish_collection_ids = []
    for fish_raw_id, fstr in fish_raw.items():
        if fish_raw_id in NON_FISH_IDS:
            continue
        qid = f"(O){fish_raw_id}"
        if qid not in items:
            continue
        it = items[qid]
        raw_obj = objs_raw.get(fish_raw_id, {})
        if not raw_obj.get("ExcludeFromFishingCollection", False):
            fish_collection_ids.append(qid)
        parts = str(fstr).split("/")
        ef = existing_fish.get(it["en"]) or {}
        if parts[1] == "trap":
            locs = ef.get("locations") or ["Ocean"]
            it["fish"] = {
                "trap": True,
                "difficulty": 0,
                "behavior": "crabpot",
                "seasons": ["春", "夏", "秋", "冬"],
                "time": "全天（蟹笼）",
                "weather": "不限",
                "locations": locs,
                "locationsCn": [FISH_LOCATION_CN.get(l, l) for l in locs],
                "water": parts[4] if len(parts) > 4 else "ocean",
            }
        else:
            diff = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
            beh = parts[2] if len(parts) > 2 else ""
            weather = WEATHER_CN.get(parts[7], parts[7]) if len(parts) > 7 else "不限"
            seasons_raw = parts[6].split() if len(parts) > 6 else []
            seasons = [SEASONS_CN.get(s, s) for s in seasons_raw] or ["春", "夏", "秋", "冬"]
            if ef.get("seasons"):
                seasons = [SEASONS_CN.get(s, s) for s in ef["seasons"]]
            locs = ef.get("locations") or []
            it["fish"] = {
                "trap": False,
                "difficulty": diff,
                "behavior": beh,
                "seasons": seasons,
                "time": format_fish_time_cn(ef.get("time") or (parts[5] if len(parts) > 5 else "")),
                "weather": weather,
                "locations": locs,
                "locationsCn": [FISH_LOCATION_CN.get(l, l) for l in locs],
            }

    # CookingRecipes
    cooking_list = []
    for rkey, rstr in cook_raw.items():
        parts = str(rstr).split("/")
        if len(parts) < 4:
            continue
        ing_tokens = parts[0].split()
        ings = []
        for i in range(0, len(ing_tokens) - 1, 2):
            iid = norm_item_id(ing_tokens[i])
            qty = int(ing_tokens[i + 1]) if ing_tokens[i + 1].isdigit() else 1
            ings.append({"id": iid, "qty": qty})
        out_tokens = parts[2].split()
        out_id = norm_item_id(out_tokens[0])
        out_qty = int(out_tokens[1]) if len(out_tokens) > 1 and out_tokens[1].isdigit() else 1
        unlock = parse_unlock(parts[3], strings, is_cooking=True)
        if out_id in items:
            items[out_id]["cook"] = {"recipeKey": rkey, "ingredients": ings, "qty": out_qty, "unlock": unlock}
            for ing in ings:
                if ing["id"] in items and out_id not in items[ing["id"]]["usedInCook"]:
                    items[ing["id"]]["usedInCook"].append(out_id)
            cooking_list.append({"recipeKey": rkey, "itemId": out_id})

    # CraftingRecipes
    crafting_list = []
    for rkey, rstr in craft_raw.items():
        parts = str(rstr).split("/")
        if len(parts) < 5:
            continue
        ing_tokens = parts[0].split()
        ings = []
        for i in range(0, len(ing_tokens) - 1, 2):
            iid = norm_item_id(ing_tokens[i])
            qty = int(ing_tokens[i + 1]) if ing_tokens[i + 1].isdigit() else 1
            ings.append({"id": iid, "qty": qty})
        is_bc = parts[3].strip().lower() == "true"
        out_tokens = parts[2].split()
        out_raw = out_tokens[0]
        out_id = f"(BC){out_raw}" if is_bc else norm_item_id(out_raw)
        out_qty = int(out_tokens[1]) if len(out_tokens) > 1 and out_tokens[1].isdigit() else 1
        unlock = parse_unlock(parts[4], strings, is_cooking=False)
        if out_id in items:
            items[out_id]["craft"] = {"recipeKey": rkey, "ingredients": ings, "qty": out_qty, "unlock": unlock, "isBigCraftable": is_bc}
            for ing in ings:
                if ing["id"] in items and out_id not in items[ing["id"]]["usedInCraft"]:
                    items[ing["id"]]["usedInCraft"].append(out_id)
            crafting_list.append({"recipeKey": rkey, "itemId": out_id})

    # Museum (all Arch + Minerals except excluded? Let's verify exact 95 items!)
    # In SDV 1.6 LibraryMuseum.isItemSuitableForDonation: Type in ("Arch", "Minerals") and id != "(O)858" etc. Let's check exact count.
    museum_ids = []
    for qid, it in items.items():
        if it["kind"] in ("Arch", "Minerals"):
            # Check if donated in typical 95 museum collection (all 42 Arch + 53 Minerals = 95!)
            museum_ids.append(qid)
            it["museum"] = {"group": "古物" if it["kind"] == "Arch" else "矿物"}

    # Buildings + atlas
    blds_out = []
    bld_keys = [k for k, b in blds_raw.items() if b.get("Builder") in ("Robin", "Wizard") or k in ("Greenhouse", "Shipping Bin", "Farmhouse")]
    cell_sz = 96
    bcols = 6
    brows = math.ceil(len(bld_keys) / bcols)
    bld_atlas = bytearray(bcols * cell_sz * brows * cell_sz * 4)
    for idx, bkey in enumerate(bld_keys):
        b = blds_raw[bkey]
        tex_rel = (b.get("Texture") or f"Buildings/{bkey}").replace("\\", "/")
        cell_bytes = bytearray(cell_sz * cell_sz * 4)
        if tex_rel in tex_meta:
            m = tex_meta[tex_rel]
            rgba = open(os.path.join(tex_dir, tex_rel + ".rgba"), "rb").read()
            sr = b.get("SourceRect") or {"X": 0, "Y": 0, "Width": m["w"], "Height": m["h"]}
            sx, sy = int(sr.get("X") or 0), int(sr.get("Y") or 0)
            sw = int(sr.get("Width") or m["w"])
            sh = int(sr.get("Height") or m["h"])
            if sw <= 0 or sw > m["w"]:
                sw = m["w"]
            if sh <= 0 or sh > m["h"]:
                sh = m["h"]
            cropped = crop_rgba(rgba, m["w"], m["h"], sx, sy, sw, sh)
            cell_bytes = scale_nearest_into_cell(cropped, sw, sh, cell_sz, 4)
        blit_cell(bld_atlas, bcols * cell_sz, cell_bytes, cell_sz, cell_sz, idx % bcols, idx // bcols)
        mats = []
        for mat in (b.get("BuildMaterials") or []):
            mid = norm_item_id(mat.get("ItemId"))
            qty = int(mat.get("Amount") or 1)
            mats.append({"id": mid, "qty": qty})
            if mid in items and bkey not in [u["id"] for u in items[mid]["usedInBuildings"]]:
                items[mid]["usedInBuildings"].append({"id": bkey, "name": strings.resolve(b.get("Name")) or bkey, "qty": qty})
        sz = b.get("Size") or {}
        up_from = b.get("BuildingToUpgrade")
        up_from_cn = strings.resolve(blds_raw[up_from].get("Name")) if up_from and up_from in blds_raw else up_from
        blds_out.append({
            "id": bkey,
            "name": strings.resolve(b.get("Name")) or bkey,
            "desc": strings.resolve(b.get("Description")),
            "builder": b.get("Builder") or "",
            "builderCn": "罗宾木匠铺" if b.get("Builder") == "Robin" else ("法师塔" if b.get("Builder") == "Wizard" else "农场自带/解锁"),
            "cost": int(b.get("BuildCost") or 0),
            "buildDays": int(b.get("BuildDays") or 0),
            "size": f"{sz.get('X', '?')}×{sz.get('Y', '?')}",
            "upgradeFrom": up_from,
            "upgradeFromCn": up_from_cn,
            "materials": mats,
            "icon": ["buildings", idx],
        })
    write_png(os.path.join(IMG_DIR, "buildings.png"), bcols * cell_sz, brows * cell_sz, bytes(bld_atlas))
    sprites["buildings"] = {
        "url": "/static/img/buildings.png",
        "tileW": cell_sz, "tileH": cell_sz,
        "cols": bcols,
        "sheetW": bcols * cell_sz, "sheetH": brows * cell_sz,
    }

    # Villagers (34 giftable from calendar birthdays) + portrait atlas
    uni_loves = [norm_item_id(x) for x in str(gifts_zh.get("Universal_Love", "")).split() if x.lstrip("-").isdigit()]
    uni_likes = [norm_item_id(x) for x in str(gifts_zh.get("Universal_Like", "")).split() if x.lstrip("-").isdigit()]
    villagers = []
    v_births = cal_data.get("birthdays", [])
    p_sz = 64
    p_cols = 6
    p_rows = math.ceil(len(v_births) / p_cols)
    p_atlas = bytearray(p_cols * p_sz * p_rows * p_sz * 4)

    for idx, bentry in enumerate(v_births):
        vid = bentry["name"]
        vname = bentry["name_cn"]
        tex_rel = "Portraits/ParrotBoy" if vid == "Leo" else f"Portraits/{vid}"
        if tex_rel in tex_meta:
            m = tex_meta[tex_rel]
            rgba = open(os.path.join(tex_dir, tex_rel + ".rgba"), "rb").read()
            cell = crop_rgba(rgba, m["w"], m["h"], 0, 0, p_sz, p_sz)
            blit_cell(p_atlas, p_cols * p_sz, cell, p_sz, p_sz, idx % p_cols, idx // p_cols)

        graw = str(gifts_zh.get(vid, ""))
        gparts = graw.split("/")
        loves = [norm_item_id(x) for x in (gparts[1].split() if len(gparts) > 1 else []) if x.lstrip("-").isdigit()]
        likes = [norm_item_id(x) for x in (gparts[3].split() if len(gparts) > 3 else []) if x.lstrip("-").isdigit()]

        for gid in loves:
            if gid in items and vid not in [u["id"] for u in items[gid]["lovedBy"]]:
                items[gid]["lovedBy"].append({"id": vid, "name": vname})
        for gid in likes:
            if gid in items and vid not in [u["id"] for u in items[gid]["likedBy"]]:
                items[gid]["likedBy"].append({"id": vid, "name": vname})

        ch = chars_raw.get(vid) or {}
        sched_path = os.path.join(json_dir, f"Characters/schedules/{vid}.json")
        schedules = parse_schedules(load_json(sched_path)) if os.path.isfile(sched_path) else {}
        if vid == "Wizard":
            schedules = {"default": [{"time": "06:00", "t": 600, "map": "WizardHouse", "mapCn": "法师塔（全天）"}]}
        elif vid == "Krobus":
            schedules = {"default": [{"time": "06:00", "t": 600, "map": "Sewer", "mapCn": "下水道（全天）"}]}
        elif vid == "Dwarf":
            schedules = {"default": [{"time": "06:00", "t": 600, "map": "Dwarf", "mapCn": "矿井右侧石墙内（全天）"}]}
        elif vid == "Sandy":
            schedules = {"default": [{"time": "09:00", "t": 900, "map": "SandyHouse", "mapCn": "沙漠绿洲商店（09:00-23:50）"}]}

        villagers.append({
            "id": vid,
            "name": vname,
            "icon": ["portraits", idx],
            "birthday": f"{bentry['season']}{bentry['day']}日",
            "season": bentry["season"],
            "day": bentry["day"],
            "marriageable": bool(ch.get("CanBeRomanced")),
            "home": MAP_CN.get(ch.get("HomeRegion") or "", ch.get("HomeRegion") or ""),
            "loves": loves,
            "likes": likes,
            "schedules": schedules,
        })

    write_png(os.path.join(IMG_DIR, "portraits.png"), p_cols * p_sz, p_rows * p_sz, bytes(p_atlas))
    sprites["portraits"] = {
        "url": "/static/img/portraits.png",
        "tileW": p_sz, "tileH": p_sz,
        "cols": p_cols,
        "sheetW": p_cols * p_sz, "sheetH": p_rows * p_sz,
    }

    # Artisan / Machine processing recipes (curated + exact prices)
    artisan = [
        {"machineId": "(BC)12", "inputId": "(O)268", "inputLabel": "杨桃", "outputId": "(O)348", "outputLabel": "杨桃果酒", "timeText": "约 7 天", "formula": "水果基础价 × 3（工匠 × 1.4 = 3,150g）", "basePrice": 2250, "artisanPrice": 3150},
        {"machineId": "(BC)12", "inputId": "(O)454", "inputLabel": "上古水果", "outputId": "(O)348", "outputLabel": "上古水果果酒", "timeText": "约 7 天", "formula": "水果基础价 × 3（工匠 × 1.4 = 2,310g）", "basePrice": 1650, "artisanPrice": 2310},
        {"machineId": "(BC)12", "inputId": "(O)304", "inputLabel": "啤酒花", "outputId": "(O)303", "outputLabel": "淡啤酒", "timeText": "约 1.5 天", "formula": "固定 300g（工匠 420g）", "basePrice": 300, "artisanPrice": 420},
        {"machineId": "(BC)12", "inputId": "(O)262", "inputLabel": "小麦", "outputId": "(O)346", "outputLabel": "啤酒", "timeText": "约 1 天", "formula": "固定 200g（工匠 280g）", "basePrice": 200, "artisanPrice": 280},
        {"machineId": "(BC)12", "inputId": "(O)433", "inputLabel": "咖啡豆 (×5)", "outputId": "(O)395", "outputLabel": "咖啡", "timeText": "2 小时", "formula": "150g（可喝+1速度，或 3 杯合成三倍浓缩）", "basePrice": 150, "artisanPrice": 150},
        {"machineId": "(BC)12", "inputId": "(O)815", "inputLabel": "茶叶", "outputId": "(O)614", "outputLabel": "绿茶", "timeText": "3 小时", "formula": "100g（工匠 140g）", "basePrice": 100, "artisanPrice": 140},
        {"machineId": "(BC)15", "inputId": "(O)276", "inputLabel": "南瓜", "outputId": "(O)342", "outputLabel": "腌菜（南瓜）", "timeText": "2–3 天", "formula": "蔬菜基础价 × 2 + 50（工匠 × 1.4）", "basePrice": 690, "artisanPrice": 966},
        {"machineId": "(BC)15", "inputId": "(O)400", "inputLabel": "草莓", "outputId": "(O)344", "outputLabel": "果酱（草莓）", "timeText": "2–3 天", "formula": "水果基础价 × 2 + 50（工匠 × 1.4）", "basePrice": 290, "artisanPrice": 406},
        {"machineId": "(BC)15", "inputId": "(O)812", "inputLabel": "鱼籽", "outputId": "(O)447", "outputLabel": "腌鱼籽", "timeText": "2–3 天", "formula": "鱼籽价 × 2（鲟鱼籽进罐头瓶变鱼子酱）", "basePrice": 500, "artisanPrice": 700},
        {"machineId": "(BC)16", "inputId": "(O)186", "inputLabel": "大壶牛奶", "outputId": "(O)424", "outputLabel": "金星奶酪", "timeText": "3.3 小时", "formula": "大壶奶直接出金星（345g，工匠 483g），高回血好手", "basePrice": 345, "artisanPrice": 483},
        {"machineId": "(BC)16", "inputId": "(O)438", "inputLabel": "大瓶羊奶", "outputId": "(O)426", "outputLabel": "金星山羊奶酪", "timeText": "3.3 小时", "formula": "大瓶羊奶直接出金星（600g，工匠 840g）", "basePrice": 600, "artisanPrice": 840},
        {"machineId": "(BC)24", "inputId": "(O)174", "inputLabel": "大鸡蛋", "outputId": "(O)306", "outputLabel": "金星蛋黄酱", "timeText": "3 小时", "formula": "大蛋出金星（285g，工匠 399g）", "basePrice": 285, "artisanPrice": 399},
        {"machineId": "(BC)24", "inputId": "(O)442", "inputLabel": "鸭蛋", "outputId": "(O)307", "outputLabel": "鸭蛋黄酱", "timeText": "3 小时", "formula": "375g（工匠 525g）", "basePrice": 375, "artisanPrice": 525},
        {"machineId": "(BC)24", "inputId": "(O)305", "inputLabel": "虚空蛋", "outputId": "(O)308", "outputLabel": "虚空蛋黄酱", "timeText": "3 小时", "formula": "275g（工匠 385g）", "basePrice": 275, "artisanPrice": 385},
        {"machineId": "(BC)24", "inputId": "(O)107", "inputLabel": "恐龙蛋", "outputId": "(O)807", "outputLabel": "恐龙蛋黄酱", "timeText": "3 小时", "formula": "800g（工匠 1,120g）", "basePrice": 800, "artisanPrice": 1120},
        {"machineId": "(BC)19", "inputId": "(O)430", "inputLabel": "松露", "outputId": "(O)432", "outputLabel": "松露油", "timeText": "6 小时", "formula": "1,065g（工匠 1,491g；注意铱星松露本身 1,250g 若无工匠技能别榨油）", "basePrice": 1065, "artisanPrice": 1491},
        {"machineId": "(BC)19", "inputId": "(O)270", "inputLabel": "玉米", "outputId": "(O)247", "outputLabel": "油", "timeText": "16.7 小时", "formula": "100g（食用油基础售价）", "basePrice": 100, "artisanPrice": 100},
        {"machineId": "(BC)19", "inputId": "(O)421", "inputLabel": "向日葵", "outputId": "(O)247", "outputLabel": "油", "timeText": "1 小时", "formula": "100g（加工速度最快）", "basePrice": 100, "artisanPrice": 100},
        {"machineId": "(BC)19", "inputId": "(O)431", "inputLabel": "向日葵种子", "outputId": "(O)247", "outputLabel": "油", "timeText": "3.2 天", "formula": "100g", "basePrice": 100, "artisanPrice": 100},
        {"machineId": "(BC)17", "inputId": "(O)440", "inputLabel": "动物毛", "outputId": "(O)428", "outputLabel": "布料", "timeText": "4 小时", "formula": "470g（工匠 658g，高星毛有概率出双份）", "basePrice": 470, "artisanPrice": 658},
        {"machineId": "(BC)Dehydrator", "inputId": "(O)418", "inputLabel": "任意水果 ×5", "outputId": "(O)DriedFruit", "outputLabel": "水果干", "timeText": "隔夜（次日早）", "formula": "1.6 新增：5×基础价 × 1.5 + 25（工匠 × 1.4），快速消化低星水果神器", "basePrice": 0, "artisanPrice": 0},
        {"machineId": "(BC)Dehydrator", "inputId": "(O)398", "inputLabel": "葡萄 ×5", "outputId": "(O)Raisins", "outputLabel": "葡萄干", "timeText": "隔夜（次日早）", "formula": "1.6 新增：600g（工匠 840g），祝尼魔小屋双倍收获神器", "basePrice": 600, "artisanPrice": 840},
        {"machineId": "(BC)Dehydrator", "inputId": "(O)420", "inputLabel": "任意蘑菇 ×5", "outputId": "(O)DriedMushrooms", "outputLabel": "蘑菇干", "timeText": "隔夜（次日早）", "formula": "1.6 新增：5×基础价 × 1.5 + 25，紫蘑菇干极其值钱", "basePrice": 0, "artisanPrice": 0},
        {"machineId": "(BC)FishSmoker", "inputId": "(O)163", "inputLabel": "任意鱼 + 1 煤炭", "outputId": "(O)SmokedFish", "outputLabel": "熏鱼", "timeText": "50 分钟", "formula": "1.6 新增：鱼售价 × 2（保留原品质！叠加垂钓者+工匠双加成极强）", "basePrice": 0, "artisanPrice": 0},
        {"machineId": "(BC)163", "inputId": "(O)348", "inputLabel": "果酒 / 奶酪", "outputId": "(O)348", "outputLabel": "铱星陈酿果酒", "timeText": "56 天（地窖木桶）", "formula": "果酒售价翻倍（×2），杨桃酒铱星工匠达 6,300g", "basePrice": 4500, "artisanPrice": 6300},
        {"machineId": "(BC)10", "inputId": "cat:-80", "inputLabel": "附近种玫瑰仙子", "outputId": "(O)340", "outputLabel": "玫瑰仙子蜂蜜", "timeText": "每 4 天", "formula": "680g（工匠 952g，秋季花蜜之王）", "basePrice": 680, "artisanPrice": 952},
        {"machineId": "(BC)105", "inputId": "(O)309", "inputLabel": "橡树挂树脂器", "outputId": "(O)725", "outputLabel": "橡树树脂", "timeText": "7–8 天", "formula": "150g（做小桶必需原料！）", "basePrice": 150, "artisanPrice": 150},
        {"machineId": "(BC)13", "inputId": "(O)378", "inputLabel": "铜矿石 ×5 (+1煤)", "outputId": "(O)334", "outputLabel": "铜锭", "timeText": "30 分钟", "formula": "60g（矿物学 +50%）", "basePrice": 60, "artisanPrice": 90},
        {"machineId": "(BC)13", "inputId": "(O)380", "inputLabel": "铁矿石 ×5 (+1煤)", "outputId": "(O)335", "outputLabel": "铁锭", "timeText": "2 小时", "formula": "120g（矿物学 +50%）", "basePrice": 120, "artisanPrice": 180},
        {"machineId": "(BC)13", "inputId": "(O)384", "inputLabel": "金矿石 ×5 (+1煤)", "outputId": "(O)336", "outputLabel": "金锭", "timeText": "5 小时", "formula": "250g（矿物学 +50%）", "basePrice": 250, "artisanPrice": 375},
        {"machineId": "(BC)13", "inputId": "(O)386", "inputLabel": "铱矿石 ×5 (+1煤)", "outputId": "(O)337", "outputLabel": "铱锭", "timeText": "8 小时", "formula": "1,000g（矿物学 +50%）", "basePrice": 1000, "artisanPrice": 1500},
        {"machineId": "(BC)HeavyFurnace", "inputId": "(O)386", "inputLabel": "铱矿石 ×25 (+3煤)", "outputId": "(O)337", "outputLabel": "铱锭 ×5–6", "timeText": "8 小时", "formula": "1.6 新增：一次熔炼 5 份，省煤且有概率暴击多出 1 锭", "basePrice": 1000, "artisanPrice": 1500},
        {"machineId": "(BC)114", "inputId": "(O)388", "inputLabel": "木材 ×10", "outputId": "(O)382", "outputLabel": "煤炭", "timeText": "30 分钟", "formula": "木材换煤炭（15g）", "basePrice": 15, "artisanPrice": 15},
        {"machineId": "(BC)20", "inputId": "(O)168", "inputLabel": "垃圾", "outputId": "(O)382", "outputLabel": "煤炭/矿石/石头", "timeText": "1 小时", "formula": "回收垃圾变资源", "basePrice": 0, "artisanPrice": 0},
        {"machineId": "(BC)20", "inputId": "(O)169", "inputLabel": "浮木", "outputId": "(O)388", "outputLabel": "木材 / 煤炭", "timeText": "1 小时", "formula": "75% 木材×1–3 / 25% 煤炭×2–3", "basePrice": 0, "artisanPrice": 0},
        {"machineId": "(BC)20", "inputId": "(O)170", "inputLabel": "破损的眼镜", "outputId": "(O)338", "outputLabel": "精炼石英", "timeText": "1 小时", "formula": "50g", "basePrice": 50, "artisanPrice": 50},
        {"machineId": "(BC)20", "inputId": "(O)171", "inputLabel": "破损的 CD", "outputId": "(O)338", "outputLabel": "精炼石英", "timeText": "1 小时", "formula": "50g", "basePrice": 50, "artisanPrice": 50},
        {"machineId": "(BC)20", "inputId": "(O)172", "inputLabel": "湿透的报纸", "outputId": "(O)428", "outputLabel": "布料 / 火把", "timeText": "1 小时", "formula": "10% 出布料、90% 出火把×3", "basePrice": 0, "artisanPrice": 0},
        {"machineId": "(BC)BaitMaker", "inputId": "(O)163", "inputLabel": "任意鱼", "outputId": "(O)SpecificBait", "outputLabel": "针对性鱼饵", "timeText": "10 分钟", "formula": "1.6 新增：大幅提高对应鱼上钩率", "basePrice": 0, "artisanPrice": 0},
        {"machineId": "(BC)90", "inputId": "(O)881", "inputLabel": "骨头碎片 ×5", "outputId": "(O)466", "outputLabel": "生长激素/树肥", "timeText": "4 小时", "formula": "随机产出初级/高级生长激素、树肥或施肥器", "basePrice": 0, "artisanPrice": 0},
    ]
    for a in artisan:
        for fid in (a["machineId"], a["inputId"], a["outputId"]):
            if fid in items:
                entry = {"machineId": a["machineId"], "inputId": a["inputId"], "inputLabel": a["inputLabel"], "outputId": a["outputId"], "outputLabel": a["outputLabel"], "timeText": a["timeText"]}
                if entry not in items[fid]["usedInMachines"]:
                    items[fid]["usedInMachines"].append(entry)

    # Animals
    animals_out = []
    for ak, a in animals_raw.items():
        prod = [norm_item_id(x.get("ItemId")) for x in (a.get("ProduceItemIds") or [])]
        dprod = [norm_item_id(x.get("ItemId")) for x in (a.get("DeluxeProduceItemIds") or [])]
        animals_out.append({
            "id": ak,
            "name": ANIMAL_NAME_CN.get(ak, strings.resolve(a.get("DisplayName")) or ak),
            "house": "鸡舍" if a.get("House") == "Coop" else "畜棚",
            "price": int(a.get("PurchasePrice") or 0),
            "daysToProduce": int(a.get("DaysToProduce") or 1),
            "harvestMethod": "地面拾取/自动采集器" if a.get("HarvestType") == 0 else "挤奶桶/剪刀/自动采集器",
            "produceIds": [p for p in prod if p in items],
            "deluxeProduceIds": [p for p in dprod if p in items],
        })

    # Name index for Overview backpack/gear sprite lookup
    name_index = {}
    for qid, it in items.items():
        nm = it["name"]
        if nm and nm not in name_index:
            name_index[nm] = qid

    # Enchantment catalog (SDV 1.6 official zh-CN names & exact rules)
    enchantments = {
        "weaponMain": {
            "materialId": "(O)74",
            "shardQty": 20,
            "rule": "所有近战武器可用；随机获得，不与最近 2 次重复",
            "entries": [
                {"name": ench_cn.get("Artful", "巧妙"), "en": "Artful", "desc": "武器特殊技冷却时间 -50%（与杂技演员职业叠乘达 -75%）"},
                {"name": ench_cn.get("Bug Killer", "虫子杀手"), "en": "Bug Killer", "desc": "对虫/蛆/苍蝇/蜘蛛/岩石蟹伤害 ×2，且可击杀装甲虫"},
                {"name": ench_cn.get("Crusader", "十字军"), "en": "Crusader", "desc": "对木乃伊/幽灵/骷髅/虚空怪伤害 +50%，可直接击杀木乃伊无需炸弹"},
                {"name": ench_cn.get("Haymaker", "干草"), "en": "Haymaker", "desc": "割草掉落更多纤维，并有概率直接收集干草进筒仓或背包"},
                {"name": ench_cn.get("Vampiric", "吸血"), "en": "Vampiric", "desc": "击杀怪物时 9% 概率按怪物最大生命值回复血量"},
            ],
        },
        "weaponInnate": {
            "materialId": "(O)852",
            "shardQty": 10,
            "rule": "仅限等级 ≤ 15 的近战武器（银河/无限武器不可用；须在宝石锻造前洗以免超 15 级）。每次必出 1 条主词条，有概率额外附带 1 条副词条",
            "primary": [
                {"name": s16_cn.get("AttackEnchantment", "+{0} 攻击").replace("{0}", "1~5"), "desc": "角色攻击 +1~+5（实际伤害约 +3~+15）"},
                {"name": s16_cn.get("SpeedEnchantment", "+{0} 速度").replace("{0}", "1~12"), "desc": "每级加快 10% 挥速（剑/匕首总速上限 +4，锤类最高 +12）"},
                {"name": s16_cn.get("CritEnchantment", "+{0} 暴击率").replace("{0}", "1~3"), "desc": "暴击率乘算 ×1.02 / ×1.04 / ×1.06"},
                {"name": s16_cn.get("CritPowerEnchantment", "+{0} 暴击威力").replace("{0}", "25~75"), "desc": "暴击伤害倍率 +25 / +50 / +75"},
                {"name": s16_cn.get("SlimeSlayerEnchantment", "史莱姆专杀"), "desc": "对史莱姆伤害提高 33% + 1（对大史莱姆无效）"},
            ],
            "secondary": [
                {"name": s16_cn.get("DefenseEnchantment", "+{0} 防御").replace("{0}", "1~2"), "desc": "角色防御 +1~+2（仅限武器等级 ≤ 10）"},
                {"name": s16_cn.get("LightweightEnchantment", "-{0} 重量").replace("{0}", "1~5"), "desc": "击退力度降低 10%~50%（减少把怪打飞）"},
                {"name": s16_cn.get("SlimeGathererEnchantment", "史莱姆刮泥"), "desc": "击杀史莱姆时额外掉落史莱姆泥"},
            ],
        },
        "toolFamilies": [
            {
                "key": "pickaxe",
                "label": "十字镐",
                "repId": "(T)Pickaxe",
                "ids": ["(T)Pickaxe", "(T)CopperPickaxe", "(T)SteelPickaxe", "(T)GoldPickaxe", "(T)IridiumPickaxe"],
                "shardQty": 20,
                "entries": [
                    {"name": ench_cn.get("Efficient", "省力"), "en": "Efficient", "desc": "使用不消耗体力"},
                    {"name": ench_cn.get("Powerful", "强力"), "en": "Powerful", "desc": "挖矿威力 +1 级（更快敲碎高耐久岩石与矿石）"},
                    {"name": ench_cn.get("Swift", "迅捷"), "en": "Swift", "desc": "挥动速度加快 33%"},
                ],
            },
            {
                "key": "axe",
                "label": "斧头",
                "repId": "(T)Axe",
                "ids": ["(T)Axe", "(T)CopperAxe", "(T)SteelAxe", "(T)GoldAxe", "(T)IridiumAxe"],
                "shardQty": 20,
                "entries": [
                    {"name": ench_cn.get("Efficient", "省力"), "en": "Efficient", "desc": "使用不消耗体力"},
                    {"name": ench_cn.get("Powerful", "强力"), "en": "Powerful", "desc": "砍伐威力 +2 级（减少砍树与硬木桩所需次数）"},
                    {"name": ench_cn.get("Shaving", "木屑"), "en": "Shaving", "desc": "砍树/大树桩/巨型作物时额外掉落木材、硬木或作物"},
                    {"name": ench_cn.get("Swift", "迅捷"), "en": "Swift", "desc": "挥动速度加快 33%"},
                ],
            },
            {
                "key": "hoe",
                "label": "锄头",
                "repId": "(T)Hoe",
                "ids": ["(T)Hoe", "(T)CopperHoe", "(T)SteelHoe", "(T)GoldHoe", "(T)IridiumHoe"],
                "shardQty": 20,
                "entries": [
                    {"name": ench_cn.get("Archaeologist", "考古学家"), "en": "Archaeologist", "desc": "远古斑点挖出古物和骨头碎片的概率翻倍"},
                    {"name": ench_cn.get("Efficient", "省力"), "en": "Efficient", "desc": "使用不消耗体力"},
                    {"name": ench_cn.get("Generous", "丰富"), "en": "Generous", "desc": "50% 概率在挖掘时获得双倍物品"},
                    {"name": ench_cn.get("Expansive", "范围"), "en": "Expansive", "desc": "蓄力最大耕地范围扩大至 5×5（铱锄头）"},
                    {"name": ench_cn.get("Swift", "迅捷"), "en": "Swift", "desc": "挥动与蓄力速度加快 33%"},
                ],
            },
            {
                "key": "wateringCan",
                "label": "喷壶",
                "repId": "(T)WateringCan",
                "ids": ["(T)WateringCan", "(T)CopperWateringCan", "(T)SteelWateringCan", "(T)GoldWateringCan", "(T)IridiumWateringCan"],
                "shardQty": 20,
                "entries": [
                    {"name": ench_cn.get("Bottomless", "无底洞"), "en": "Bottomless", "desc": "拥有无限水量，无需再打水"},
                    {"name": ench_cn.get("Efficient", "省力"), "en": "Efficient", "desc": "使用不消耗体力"},
                    {"name": ench_cn.get("Expansive", "范围"), "en": "Expansive", "desc": "蓄力最大浇水范围扩大至 5×5（铱喷壶）"},
                    {"name": ench_cn.get("Swift", "迅捷"), "en": "Swift", "desc": "挥动与蓄力速度加快 33%"},
                ],
            },
            {
                "key": "fishingRod",
                "label": "鱼竿",
                "repId": "(T)IridiumRod",
                "ids": ["(T)TrainingRod", "(T)BambooPole", "(T)FiberglassRod", "(T)IridiumRod", "(T)AdvancedIridiumRod"],
                "shardQty": 20,
                "entries": [
                    {"name": ench_cn.get("Auto-Hook", "自动上钩"), "en": "Auto-Hook", "desc": "鱼咬钩时自动收杆进入钓鱼小游戏"},
                    {"name": ench_cn.get("Efficient", "省力"), "en": "Efficient", "desc": "抛竿不消耗体力"},
                    {"name": ench_cn.get("Master", "精通"), "en": "Master", "desc": "手持钓鱼时钓鱼等级 +1（加长绿条）"},
                    {"name": ench_cn.get("Preserving", "耐用"), "en": "Preserving", "desc": "50% 概率不消耗鱼饵与浮标耐久"},
                ],
            },
            {
                "key": "pan",
                "label": "淘盘",
                "repId": "(T)Pan",
                "ids": ["(T)Pan", "(T)SteelPan", "(T)GoldPan", "(T)IridiumPan"],
                "shardQty": 20,
                "entries": [
                    {"name": ench_cn.get("Archaeologist", "考古学家"), "en": "Archaeologist", "desc": "淘出古物宝藏（4×）、古物（3.5×）与骨头碎片（2×）概率大增"},
                    {"name": ench_cn.get("Fisher", "捕鱼"), "en": "Fisher", "desc": "淘金时有 10% 概率额外获得当前水域可钓到的鱼"},
                    {"name": ench_cn.get("Generous", "丰富"), "en": "Generous", "desc": "增加单次淘金获得额外矿石与稀有物品（如幸运戒指）的次数"},
                    {"name": ench_cn.get("Expansive", "范围"), "en": "Expansive", "desc": "扩大淘金作用距离，可够到更远的水面闪光点"},
                ],
            },
        ],
        "forgeGems": {
            "(O)64": {"title": "武器强化：+10% 攻击力", "desc": "第 1/2/3 次需 10/15/20 火山晶石", "shardQty": 10},
            "(O)60": {"title": "武器强化：+10% 速度", "desc": "第 1/2/3 次需 10/15/20 火山晶石", "shardQty": 10},
            "(O)62": {"title": "武器强化：+4.6% 暴击率", "desc": "第 1/2/3 次需 10/15/20 火山晶石", "shardQty": 10},
            "(O)66": {"title": "武器强化：+10% 击退", "desc": "第 1/2/3 次需 10/15/20 火山晶石", "shardQty": 10},
            "(O)68": {"title": "武器强化：+1 防御", "desc": "第 1/2/3 次需 10/15/20 火山晶石", "shardQty": 10},
            "(O)70": {"title": "武器强化：+10% 暴击伤害", "desc": "第 1/2/3 次需 10/15/20 火山晶石", "shardQty": 10},
            "(O)72": {"title": "武器随机强化 3 项", "desc": "一次性随机填满剩余全部强化槽位", "shardQty": 10},
        },
        "forgeTargets": ["(O)852", "(O)74", "(O)896", "(O)64", "(O)60", "(O)62", "(O)66", "(O)68", "(O)70", "(O)72"],
    }

    def prof_entry(pid, key):
        return {
            "id": pid,
            "name": ui_cn.get(f"LevelUp_ProfessionName_{key}", key),
            "desc": ui_cn.get(f"LevelUp_ProfessionDescription_{key}", "").replace("\n", " ").strip(),
        }

    skills_data = {
        "xpThresholds": [0, 100, 380, 770, 1300, 2150, 3300, 4800, 6900, 10000, 15000],
        "masteryThresholds": [10000, 25000, 45000, 70000, 100000],
        "trees": [
            {
                "key": "farming", "idx": 0, "name": "耕种", "icon": "(O)24",
                "branches": [
                    {"lv5": prof_entry(0, "Rancher"), "lv10": [prof_entry(2, "Coopmaster"), prof_entry(3, "Shepherd")]},
                    {"lv5": prof_entry(1, "Tiller"), "lv10": [prof_entry(4, "Artisan"), prof_entry(5, "Agriculturist")]},
                ],
            },
            {
                "key": "fishing", "idx": 1, "name": "钓鱼", "icon": "(T)IridiumRod",
                "branches": [
                    {"lv5": prof_entry(6, "Fisher"), "lv10": [prof_entry(8, "Angler"), prof_entry(9, "Pirate")]},
                    {"lv5": prof_entry(7, "Trapper"), "lv10": [prof_entry(10, "Mariner"), prof_entry(11, "Luremaster")]},
                ],
            },
            {
                "key": "foraging", "idx": 2, "name": "采集", "icon": "(O)16",
                "branches": [
                    {"lv5": prof_entry(12, "Forester"), "lv10": [prof_entry(14, "Lumberjack"), prof_entry(15, "Tapper")]},
                    {"lv5": prof_entry(13, "Gatherer"), "lv10": [prof_entry(16, "Botanist"), prof_entry(17, "Tracker")]},
                ],
            },
            {
                "key": "mining", "idx": 3, "name": "采矿", "icon": "(T)IridiumPickaxe",
                "branches": [
                    {"lv5": prof_entry(18, "Miner"), "lv10": [prof_entry(20, "Blacksmith"), prof_entry(21, "Prospector")]},
                    {"lv5": prof_entry(19, "Geologist"), "lv10": [prof_entry(22, "Excavator"), prof_entry(23, "Gemologist")]},
                ],
            },
            {
                "key": "combat", "idx": 4, "name": "战斗", "icon": "(W)4",
                "branches": [
                    {"lv5": prof_entry(24, "Fighter"), "lv10": [prof_entry(26, "Brute"), prof_entry(27, "Defender")]},
                    {"lv5": prof_entry(25, "Scout"), "lv10": [prof_entry(28, "Acrobat"), prof_entry(29, "Desperado")]},
                ],
            },
        ],
        "mastery": [
            {
                "idx": 0, "name": s16_cn.get("0_Mastery", "耕种精通"),
                "perk": s16_cn.get("Farming_Mastery", ""),
                "unlockItems": ["(W)66", "(BC)StatueOfBlessings", "(O)GoldenAnimalCracker"],
                "extra": "铱镰刀可一键收割全部作物；祝福雕像每日随机强力增益",
            },
            {
                "idx": 1, "name": s16_cn.get("1_Mastery", "钓鱼精通"),
                "perk": s16_cn.get("Fishing_Mastery", ""),
                "unlockItems": ["(T)AdvancedIridiumRod", "(O)ChallengeBait"],
                "extra": "高级铱金鱼竿可同时装备 2 个浮标；挑战鱼饵最多一次钓 3 条",
            },
            {
                "idx": 2, "name": s16_cn.get("2_Mastery", "采集精通"),
                "perk": s16_cn.get("Foraging_Mastery", ""),
                "unlockItems": ["(O)MysticTreeSeed", "(O)TreasureTotem", "(O)GoldenMysteryBox"],
                "extra": "解锁神秘树种（树液产神秘糖浆）与宝藏图腾",
            },
            {
                "idx": 3, "name": s16_cn.get("3_Mastery", "采矿精通"),
                "perk": s16_cn.get("Mining_Mastery", ""),
                "unlockItems": ["(BC)StatueOfTheDwarfKing", "(BC)HeavyFurnace"],
                "extra": "矮人之王雕像每日矿洞二选一增益；重型熔炉一次炼 5 锭省煤",
            },
            {
                "idx": 4, "name": s16_cn.get("4_Mastery", "战斗精通"),
                "perk": "解锁饰品槽位，可装备战斗饰品（仙女盒/魔法箭筒/青蛙蛋/黄金马刺/鹦鹉蛋等）",
                "unlockItems": ["(BC)Anvil", "(BC)MiniForge"],
                "extra": "铁砧可用 3 铱锭重洗饰品属性；迷你锻造台可在家直接锻造",
            },
        ],
    }

    npc_cn = {v["id"]: v["name"] for v in villagers}

    def _pct_str(raw_p):
        val = float(raw_p) * 100.0
        if abs(val - round(val)) < 0.05:
            return f"{round(val)}%"
        return f"{val:.1f}".rstrip("0").rstrip(".") + "%"

    def cond_cn(cond_str):
        if not cond_str:
            return ""
        parts = []
        s = str(cond_str)

        # Multi-season or single-season
        sm = re.search(r"\bSEASON\s+((?:(?:spring|summer|fall|winter)\s*)+)", s, re.I)
        if sm:
            s_map = {"spring": "春", "summer": "夏", "fall": "秋", "winter": "冬"}
            s_list = [s_map[x.lower()] for x in sm.group(1).split() if x.lower() in s_map]
            if s_list:
                parts.append("/".join(s_list))
        else:
            for en, cn in [("spring", "春"), ("summer", "夏"), ("fall", "秋"), ("winter", "冬")]:
                if re.search(rf"\b{en}\b", s, re.I):
                    parts.append(cn)

        if "!YEAR 2" in s:
            parts.append("第1年")
        else:
            ym = re.search(r"\bYEAR\s+(\d+)", s)
            if ym:
                parts.append(f"第{ym.group(1)}年起")

        for en, cn in [("Sunday", "周日"), ("Monday", "周一"), ("Tuesday", "周二"), ("Wednesday", "周三"), ("Thursday", "周四"), ("Friday", "周五"), ("Saturday", "周六")]:
            if en in s:
                parts.append(cn)

        if "DAY_OF_MONTH even" in s:
            parts.append("偶数日")
        elif "DAY_OF_MONTH odd" in s:
            parts.append("奇数日")
        else:
            dm = re.search(r"\bDAY_OF_MONTH\s+(\d+)", s)
            if dm:
                parts.append(f"每季 {dm.group(1)} 日")

        dp = re.search(r"\bDAYS_PLAYED\s+(\d+)", s)
        if dp:
            parts.append(f"第{dp.group(1)}天起")

        hm = re.search(r"PLAYER_STAT\s+Current\s+hardModeMonstersKilled\s+(\d+)", s)
        if hm:
            parts.append(f"击杀 ≥{hm.group(1)} 只危险怪物")
        if "PLAYER_STAT Current Book_Speed 1" in s:
            parts.append("需先读《风之道 第一部分》")
        if "PLAYER_STAT Current mastery_1 1" in s:
            parts.append("需解锁钓鱼精通")
        tp = re.search(r"PLAYER_STAT\s+Current\s+ticketPrizesClaimed\s+(\d+)", s)
        if tp:
            parts.append(f"兑奖机领奖 ≥{tp.group(1)} 次")

        gw = re.search(r"WORLD_STATE_FIELD\s+GoldenWalnutsFound\s+(\d+)", s)
        if gw:
            parts.append(f"找到 ≥{gw.group(1)} 颗金核桃")
        if "WORLD_STATE_FIELD GoldenCoconutCracked true" in s:
            parts.append("砸开过金色椰子")
        if "WORLD_STATE_FIELD VisitsUntilY1Guarantee 0 0" in s:
            parts.append("第1年保底刷新")

        ml = re.search(r"MINE_LOWEST_LEVEL_REACHED\s+(\d+)", s)
        if ml:
            parts.append(f"矿井到达 {ml.group(1)} 层")
        fl = re.search(r"PLAYER_BASE_FISHING_LEVEL\s+Current\s+(\d+)", s)
        if fl:
            parts.append(f"钓鱼 ≥{fl.group(1)} 级")
        fm = re.search(r"PLAYER_BASE_FARMING_LEVEL\s+Current\s+(\d+)", s)
        if fm:
            parts.append(f"耕种 ≥{fm.group(1)} 级")
        fh = re.search(r"PLAYER_FARMHOUSE_UPGRADE\s+Current\s+(\d+)", s)
        if fh:
            parts.append(f"农舍 {fh.group(1)} 级")

        if "PLAYER_HAS_MAIL Current galaxySword" in s:
            parts.append("曾获得银河剑")
        if "PLAYER_HAS_MAIL Host ccFishTank" in s:
            parts.append("完成鱼缸收集包")
        if "PLAYER_HAS_MAIL Current WillyTropicalFish" in s:
            parts.append("完成威利热带鱼任务")
        if re.search(r"!PLAYER_HAS_MAIL\s+Current\s+(?:CF_Sewer|ReturnScepter|gotFirstJunimoChest|gotMissingStocklist)\b", s) or "!PLAYER_HAS_TOWN_KEY" in s:
            parts.append("限购 1 次")
        if re.search(r"PLAYER_HAS_MAIL\s+(?:Host|Current)\s+Farm_Eternal\b", s):
            parts.append("达成完美后")
        if "Island_FirstParrot" in s and "Island_VolcanoShortcutOut" in s:
            parts.append("解锁姜岛全部设施后")
        if "!PLAYER_HAS_CRAFTING_RECIPE Current" in s:
            parts.append("未学配方时限购")
        elif "PLAYER_HAS_CRAFTING_RECIPE Current" in s:
            parts.append("需先学会前置配方")

        hrt = re.search(r"PLAYER_HEARTS\s+Current\s+([A-Za-z]+)\s+(\d+)", s)
        if hrt:
            who = "可婚对象" if hrt.group(1) == "AnyDateable" else npc_cn.get(hrt.group(1), hrt.group(1))
            parts.append(f"{who} ≥{hrt.group(2)} 心")
        if "!PLAYER_NPC_RELATIONSHIP Current Any Engaged Married" in s:
            parts.append("未婚/未订婚")
        if "IS_COMMUNITY_CENTER_COMPLETE" in s or "IS_JOJA_MART_COMPLETE" in s:
            parts.append("完成社区中心/Joja")
        if "IS_MULTIPLAYER" in s:
            parts.append("联机模式")

        sr = re.search(r"(?<!!)SYNCED_RANDOM\s+day\s+\S+\s+([0-9.]+)", s)
        if sr:
            parts.append(f"每日 {_pct_str(sr.group(1))} 概率刷新")
        else:
            rm = re.search(r"\bRANDOM\s+([0-9.]+)", s)
            if rm:
                parts.append(f"随机刷新 ({_pct_str(rm.group(1))})")

        # Deduplicate while preserving order
        seen_p = set()
        out_p = []
        for p in parts:
            if p not in seen_p:
                seen_p.add(p)
                out_p.append(p)
        return " · ".join(out_p)

    SHOP_META = [
        {"id": "SeedShop", "name": "皮埃尔的杂货店", "zone": "Town", "hours": "09:00–17:00", "closedBeforeCC": ["Wed"], "closedAfterCC": [], "currency": "g", "note": "常规种子、果树苗、肥料、背包扩容（社区中心完成后周三照常营业）"},
        {"id": "Carpenter", "name": "罗宾木匠铺", "zone": "Mountain", "hours": "09:00–17:00", "closed": ["Tue"], "currency": "g", "note": "建造/升级农场建筑、房屋扩建、售卖木材/石头/工作台（周五 16:00 提前下班）"},
        {"id": "AnimalShop", "name": "玛妮牧场", "zone": "Forest", "hours": "09:00–16:00", "closed": ["Mon", "Tue"], "currency": "g", "note": "购买牛羊鸡鸭猪兔与干草/挤奶桶/剪刀（读动物目录后可随时自购）"},
        {"id": "Blacksmith", "name": "克林特铁匠铺", "zone": "Town", "hours": "09:00–16:00", "closedBeforeCC": [], "closedAfterCC": ["Fri"], "currency": "g", "note": "砸晶球（25g）、升级工具、售卖铜铁金矿石与煤炭（社区中心完成后周五休假）"},
        {"id": "FishShop", "name": "威利渔具店", "zone": "Beach", "hours": "09:00–17:00", "closed": ["Sat"], "currency": "g", "note": "售卖鱼竿/鱼饵/蟹笼/浮标；修好后船舱可 1,000g 乘船前往姜岛（雨天周六照常营业）"},
        {"id": "Hospital", "name": "哈维诊所", "zone": "Town", "hours": "09:00–15:00", "closed": [], "currency": "g", "note": "售卖能量滋补水（1,000g）与肌肉回复药（1,000g）"},
        {"id": "Saloon", "name": "星之果实餐吧", "zone": "Town", "hours": "12:00–24:00", "closed": [], "currency": "g", "note": "每日特价菜、沙拉、咖啡、啤酒与多张常驻料理配方"},
        {"id": "AdventureShop", "name": "探险家公会", "zone": "Mountain", "hours": "14:00–02:00", "closed": [], "currency": "g", "note": "购买武器/鞋子/戒指、领取杀怪目标奖励、付费找回矿洞昏迷遗失物品"},
        {"id": "Bookseller", "name": "书摊", "zone": "Town", "hours": "06:00–02:00（每季随机2天）", "closed": [], "scheduleType": "bookseller", "currency": "g", "note": "1.6 新增：每季按存档种子随机2天出现在 Joja 东北高地（春 11/12/21/22/25 · 夏 9/12/18/25/27 · 秋 4/7/8/9/12/19/22/25 · 冬 5/11/12/19/22/24，日历标气球🎈）。售能力书与随机 1–3 本技能书（5,000/8,000/10,000g），第3年起随机卖1本能力书（20,000g），也可用已读书籍换物。"},
        {"id": "Sandy", "name": "绿洲商店（桑迪）", "zone": "Desert", "hours": "09:00–23:50", "closed": [], "currency": "g", "note": "售卖杨桃、大黄、甜菜种子及每日轮换特产"},
        {"id": "DesertTrade", "name": "沙漠商人", "zone": "Desert", "hours": "全天", "closed": [], "currency": "trade", "note": "以物易物：周日翡翠换楼梯、红宝石换香辣鳗鱼、钻石换三倍浓缩咖啡"},
        {"id": "ShadowShop", "name": "科罗布斯（下水道）", "zone": "Sewer", "hours": "全天", "closed": [], "currency": "g", "note": "周五卖铱洒水器（10,000g），售卖星之果实、虚空蛋、回程魔杖"},
        {"id": "Dwarf", "name": "矿井矮人商店", "zone": "Mountain", "hours": "全天", "closed": [], "currency": "g", "note": "矿井入口右侧（需钢镐或炸弹破墙），售卖樱桃/普通/超级炸弹与矿工特供"},
        {"id": "IslandTrade", "name": "姜岛商人", "zone": "IslandNorth", "hours": "全天", "closed": [], "currency": "trade", "note": "全天以物易物（骨头碎片/火山晶石/芋头/龙牙/蚌/熔岩菇/黄貂鱼等）。周一/三/五轮换帽子，周二/四/六/日及偶数日轮换热带家具与墙纸；每季 28 日用 10 放射性矿锭换银河之魂（需击杀 ≥51 只危险怪物）。"},
        {"id": "VolcanoShop", "name": "火山 5 层矮人", "zone": "IslandNorth", "hours": "全天", "closed": [], "currency": "g", "note": "火山地牢第 5 层补给点，卖炸弹、熔岩菇与姜岛特色商品"},
        {"id": "QiGemShop", "name": "齐先生核桃房", "zone": "IslandWest", "hours": "全天", "closed": [], "currency": "qi", "note": "100 金核桃解锁，用齐钻兑换银河之魂、压力喷嘴、加农炮与高级配方"},
        {"id": "Traveler", "name": "旅行货车（猪车）", "zone": "Forest", "hours": "06:00–20:00", "openDays": ["Fri", "Sun"], "currency": "g", "note": "每周五、周日出现在煤矿森林池塘上方，随机刷新稀有种子与收集包物品"},
    ]

    shops_catalog = []
    for sm in SHOP_META:
        sid = sm["id"]
        raw_shop = shops_raw.get(sid) or {}
        shop_items = []
        seen_keys = set()
        for entry in raw_shop.get("Items") or []:
            raw_iid = entry.get("ItemId") or ""
            if not raw_iid or "RANDOM" in raw_iid.upper():
                continue
            iid = norm_item_id(raw_iid)
            if iid not in items:
                continue
            is_rec = bool(entry.get("IsRecipe", False))
            trade_raw = entry.get("TradeItemId")
            trade_id = norm_item_id(trade_raw) if trade_raw else None
            if trade_id and trade_id not in items:
                trade_id = None
            trade_qty = int(entry.get("TradeItemAmount") or 1)
            raw_price = int(entry.get("Price") if entry.get("Price") is not None else -1)
            if trade_id:
                price = 0
            elif raw_price >= 0:
                price = raw_price
            elif entry.get("UseObjectDataPrice"):
                price = items[iid]["price"]
            else:
                price = items[iid]["price"] * 2
            c_txt = cond_cn(entry.get("Condition"))
            dkey = (iid, is_rec, trade_id, price, c_txt)
            if dkey in seen_keys:
                continue
            seen_keys.add(dkey)
            shop_items.append({
                "id": iid,
                "price": price,
                "tradeId": trade_id,
                "tradeQty": trade_qty if trade_id else 0,
                "isRecipe": is_rec,
                "cond": c_txt,
            })
            if len(shop_items) >= 70:
                break
        if sid == "Traveler" and not shop_items:
            shop_items = [
                {"id": "(O)347", "price": 1000, "tradeId": None, "tradeQty": 0, "isRecipe": False, "cond": "稀有种子(随机)"},
                {"id": "(O)485", "price": 500, "tradeId": None, "tradeQty": 0, "isRecipe": False, "cond": "随机种子"},
                {"id": "(O)724", "price": 600, "tradeId": None, "tradeQty": 0, "isRecipe": False, "cond": "随机收集包物品"},
            ]
        shops_catalog.append({**sm, "items": shop_items})

    world_atlas = {
        "shops": [
            {"id": "SeedShop", "name": "皮埃尔的杂货店", "zone": "Town", "hours": "09:00–17:00", "closedBeforeCC": ["Wed"], "closedAfterCC": [], "note": "常规种子、果树苗、肥料、背包扩容（社区中心完成后周三照常营业）", "keyItems": ["(O)472", "(O)480", "(O)490", "(O)419"]},
            {"id": "Carpenter", "name": "罗宾木匠铺", "zone": "Mountain", "hours": "09:00–17:00", "closed": ["Tue"], "note": "建造/升级农场建筑、房屋扩建、售卖木材/石头/工作台（周五 16:00 提前下班）", "keyItems": ["(O)388", "(O)390", "(BC)21"]},
            {"id": "AnimalShop", "name": "玛妮牧场", "zone": "Forest", "hours": "09:00–16:00", "closed": ["Mon", "Tue"], "note": "购买牛羊鸡鸭猪兔与干草/挤奶桶/剪刀（读动物目录后可随时自购）", "keyItems": ["(O)178", "(T)MilkPail", "(T)Shears"]},
            {"id": "Blacksmith", "name": "克林特铁匠铺", "zone": "Town", "hours": "09:00–16:00", "closedBeforeCC": [], "closedAfterCC": ["Fri"], "note": "砸晶球（25g）、升级工具、售卖铜铁金矿石与煤炭（社区中心完成后周五休假）", "keyItems": ["(O)378", "(O)380", "(O)382", "(O)384"]},
            {"id": "FishShop", "name": "威利渔具店", "zone": "Beach", "hours": "09:00–17:00", "closed": ["Sat"], "note": "售卖鱼竿/鱼饵/蟹笼/浮标；修好后船舱可 1,000g 乘船前往姜岛（雨天周六照常营业）", "keyItems": ["(T)IridiumRod", "(O)685", "(O)694"]},
            {"id": "Hospital", "name": "哈维诊所", "zone": "Town", "hours": "09:00–15:00", "closed": [], "note": "售卖能量滋补水（1,000g）与肌肉回复药（1,000g）", "keyItems": ["(O)349", "(O)351"]},
            {"id": "Saloon", "name": "星之果实餐吧", "zone": "Town", "hours": "12:00–24:00", "closed": [], "note": "每日特价菜、沙拉、咖啡、啤酒与多张常驻料理配方", "keyItems": ["(O)196", "(O)395", "(O)346"]},
            {"id": "AdventureShop", "name": "探险家公会", "zone": "Mountain", "hours": "14:00–02:00", "closed": [], "note": "购买武器/鞋子/戒指、领取杀怪目标奖励、付费找回矿洞昏迷遗失物品", "keyItems": ["(W)4", "(W)29", "(W)23"]},
            {"id": "Bookseller", "name": "书摊", "zone": "Town", "hours": "06:00–02:00（每季随机2天）", "closed": [], "scheduleType": "bookseller", "note": "1.6 新增，每季按存档种子随机 2 天（日历标气球🎈）出现在 Joja 超市东北高地，卖技能书与能力书", "keyItems": ["(O)Book_Trash", "(O)Book_Speed"]},
            {"id": "Traveler", "name": "旅行货车（猪车）", "zone": "Forest", "hours": "06:00–20:00", "openDays": ["Fri", "Sun"], "note": "每周五、周日出现在煤矿森林池塘上方，刷新罕见种子与收集包物品", "keyItems": ["(O)347", "(O)485"]},
            {"id": "Sandy", "name": "绿洲商店 & 沙漠商人", "zone": "Desert", "hours": "09:00–23:50", "closed": [], "note": "桑迪售卖杨桃/大黄/甜菜种子；沙漠商人用翡翠换楼梯(周日)、红宝石换香辣鳗鱼", "keyItems": ["(O)486", "(O)70", "(O)226"]},
            {"id": "ShadowShop", "name": "科罗布斯 & 矿井矮人", "zone": "Sewer", "hours": "全天", "closed": [], "note": "科罗布斯周五卖铱洒水器(10,000g)与回程魔杖；矿井矮人售卖各色炸弹", "keyItems": ["(O)645", "(O)287", "(O)288"]},
            {"id": "IslandTrade", "name": "姜岛商人 & 火山矮人", "zone": "IslandNorth", "hours": "全天", "closed": [], "note": "姜岛商人以物易物（每季28日可用10放射性矿锭换银河之魂）；火山5层矮人卖炸弹；核桃房换银河之魂", "keyItems": ["(O)896", "(O)848", "(O)852"]},
        ],
        "zones": [
            {
                "id": "Town", "name": "鹈鹕镇", "short": "鹈鹕镇", "group": "mainland",
                "worldPos": [57, 51], "mapImg": "/static/img/maps/town.png",
                "desc": "农场向东穿过巴士站就能进镇。镇中心有皮埃尔的杂货店，铁匠铺和博物馆在河东岸。",
                "mapKeys": ["Town", "SeedShop", "Saloon", "Blacksmith", "Hospital", "ManorHouse", "CommunityCenter", "ArchaeologyHouse", "JojaMart", "MovieTheater"],
                "fastTravel": ["矿车直达（小镇）"],
                "pois": ["皮埃尔杂货店", "克林特铁匠铺", "博物馆（捐赠全集）", "社区中心 / 电影院", "星之果实餐吧", "1.6 书摊"],
                "fishLocs": ["Town River"],
                "forageBySeason": {"春": ["(O)22"], "夏": ["(O)398", "(O)402"], "秋": ["(O)408", "(O)410"], "冬": ["(O)414"]},
                "subPoints": [
                    {"id": "SeedShop", "name": "皮埃尔的杂货店", "x": 35, "y": 47, "kind": "shop", "shopId": "SeedShop", "desc": "广场北侧，卖常规种子、果树苗、肥料与背包扩容（社区中心完成后周三不休息）。"},
                    {"id": "CommunityCenter", "name": "社区中心", "x": 42, "y": 17, "kind": "poi", "desc": "从广场向北上台阶，社区中心在喷泉东侧；完成献祭解锁矿车、巴士、温室与各区捷径。"},
                    {"id": "Saloon", "name": "星之果实餐吧", "x": 36, "y": 61, "kind": "shop", "shopId": "Saloon", "desc": "广场南侧，12:00 起营业，售卖沙拉、咖啡、啤酒与多张常驻料理配方。"},
                    {"id": "Blacksmith", "name": "铁匠铺", "x": 71, "y": 70, "kind": "shop", "shopId": "Blacksmith", "desc": "河东岸中段，升级铜/铁/金/铱工具、砸晶球（25g）、售卖矿石与煤炭。"},
                    {"id": "Museum", "name": "博物馆与图书馆", "x": 76, "y": 79, "kind": "poi", "jumpTab": "museum", "desc": "河东岸最南端，捐赠古物与矿物；累计捐满 60 件获得生锈的钥匙解锁下水道。"},
                    {"id": "JojaMart", "name": "Joja超市 / 电影院", "x": 72, "y": 42, "kind": "poi", "desc": "河东岸北段；社区中心完成后可在此建造电影院邀请村民看电影。"},
                    {"id": "Bookseller", "name": "书摊", "x": 82, "y": 22, "kind": "shop", "shopId": "Bookseller", "desc": "1.6 新增，每月日历标注气球日出现在 Joja 东北高地，出售技能书与能力书。"},
                    {"id": "Hospital", "name": "哈维诊所", "x": 29, "y": 47, "kind": "shop", "shopId": "Hospital", "desc": "皮埃尔杂货店西邻，售卖能量滋补水与肌肉回复药。"},
                ],
                "exits": [
                    {"label": "← 巴士站 / 农场", "target": "Farm", "x": 6, "y": 50},
                    {"label": "↑ 深山与矿井", "target": "Mountain", "x": 74, "y": 6},
                    {"label": "↓ 海滩", "target": "Beach", "x": 46, "y": 94},
                    {"label": "↙ 煤矿森林", "target": "Forest", "x": 7, "y": 86},
                    {"label": "↓ 下水道", "target": "Sewer", "x": 36, "y": 93},
                ],
            },
            {
                "id": "Farm", "name": "自家农场", "short": "农场", "group": "mainland",
                "worldPos": [35, 45], "mapImg": "/static/img/maps/farm.png",
                "desc": "你的四角农场主基地。左上角有爷爷神龛，北侧山路通深山，东侧通巴士站与小镇。",
                "mapKeys": ["Farm", "FarmHouse", "Greenhouse", "Backwoods"],
                "fastTravel": ["农场传送图腾", "回程魔杖"],
                "pois": ["农舍与温室", "爷爷神龛（第3年评价拿完美雕像）", "洞穴（蘑菇/水果）", "四角采石区"],
                "fishLocs": ["Forest Farm"],
                "forageBySeason": {"春": [], "夏": [], "秋": [], "冬": []},
                "subPoints": [
                    {"id": "FarmHouse", "name": "农舍与出货箱", "x": 72, "y": 18, "kind": "poi", "desc": "夜间睡觉保存进度、厨房做菜；门口出货箱每日自动结算收益。"},
                    {"id": "Greenhouse", "name": "温室", "x": 48, "y": 20, "kind": "poi", "desc": "四季恒温且无乌鸦侵扰，最适合全天候种植上古水果或杨桃。"},
                    {"id": "GrandpaShrine", "name": "爷爷的神龛", "x": 14, "y": 15, "kind": "poi", "desc": "第 3 年初评价达 4 盏蜡烛后，交互可领取每日产铱矿石的完美雕像。"},
                    {"id": "QuarryCorner", "name": "四角农场采石区", "x": 74, "y": 78, "kind": "poi", "desc": "右下象限专属采石区，定期刷新普通矿石与晶球。"},
                ],
                "exits": [
                    {"label": "→ 巴士站 / 鹈鹕镇", "target": "Town", "x": 92, "y": 44},
                    {"label": "↑ 深山捷径", "target": "Mountain", "x": 54, "y": 5},
                    {"label": "↓ 煤矿森林", "target": "Forest", "x": 50, "y": 94},
                ],
            },
            {
                "id": "Mountain", "name": "深山与矿井", "short": "深山", "group": "mainland",
                "worldPos": [66, 24], "mapImg": "/static/img/maps/mountain.png",
                "desc": "小镇北面高地，汇集罗宾木匠铺、矿井 1–120 层、探险家公会与采石场。",
                "mapKeys": ["Mountain", "ScienceHouse", "Mine", "AdventureGuild", "Dwarf", "Tent"],
                "fastTravel": ["矿车直达（采矿场）", "深山传送柱"],
                "pois": ["矿井 1–120 层", "采石场 & 采石场矿井（拿金镰刀）", "罗宾木匠铺", "探险家公会", "矮人商店"],
                "fishLocs": ["Mountain Lake", "Mines (Floor 20)", "Mines (Floor 60)", "Mines (Floor 100)"],
                "forageBySeason": {"春": ["(O)16", "(O)20", "(O)22"], "夏": ["(O)396", "(O)398", "(O)402"], "秋": ["(O)406", "(O)408", "(O)422"], "冬": ["(O)412", "(O)414", "(O)416", "(O)418"]},
                "subPoints": [
                    {"id": "Carpenter", "name": "罗宾木匠铺", "x": 10, "y": 52, "kind": "shop", "shopId": "Carpenter", "desc": "建造鸡舍/畜棚/小屋/筒仓、房屋扩建，周二休息（周五 16:00 提前关门）。"},
                    {"id": "Mine", "name": "矿井入口", "x": 41, "y": 17, "kind": "mine", "mineIdx": 0, "desc": "共 120 层（电梯每 5 层记录一次），120 层宝箱拿头骨山洞钥匙。"},
                    {"id": "Dwarf", "name": "矿井矮人商店", "x": 45, "y": 24, "kind": "shop", "shopId": "Dwarf", "desc": "矿井大厅右侧炸开石壁进入（需收集齐 4 本矮人卷轴对话），卖各色炸弹。"},
                    {"id": "AdventureShop", "name": "探险家公会", "x": 56, "y": 22, "kind": "shop", "shopId": "AdventureShop", "desc": "14:00–02:00 营业，购买武器戒指、领杀怪悬赏奖励、找回矿洞遗失物品。"},
                    {"id": "Quarry", "name": "采石场与黄金镰刀洞", "x": 84, "y": 48, "kind": "poi", "desc": "桥梁修复后进入，刷矿石；左侧采石场矿井终点可拿金色镰刀。"},
                ],
                "exits": [
                    {"label": "← 自家农场", "target": "Farm", "x": 6, "y": 62},
                    {"label": "↓ 鹈鹕镇", "target": "Town", "x": 14, "y": 92},
                    {"label": "↑ 火车站 / 温泉", "target": "Railroad", "x": 18, "y": 7},
                ],
            },
            {
                "id": "Forest", "name": "煤矿森林", "short": "森林", "group": "mainland",
                "worldPos": [35, 64], "mapImg": "/static/img/maps/forest.png",
                "desc": "农场南侧森林，包含玛妮牧场、法师塔、猪车，以及右下角 1.6 精通山洞。",
                "mapKeys": ["Forest", "AnimalShop", "WizardHouse", "LeahHouse"],
                "fastTravel": ["南部通海滩捷径"],
                "pois": ["1.6 精通山洞", "玛妮牧场", "法师塔", "猪车（周五/周日）", "春季大葱刷新区"],
                "fishLocs": ["Forest River", "Forest Pond", "Forest Waterfalls"],
                "forageBySeason": {"春": ["(O)16", "(O)18", "(O)22", "(O)399"], "夏": ["(O)396", "(O)402"], "秋": ["(O)404", "(O)406", "(O)410"], "冬": ["(O)412", "(O)414", "(O)416", "(O)418"]},
                "subPoints": [
                    {"id": "AnimalShop", "name": "玛妮牧场", "x": 75, "y": 22, "kind": "shop", "shopId": "AnimalShop", "desc": "买畜牧动物、干草、挤奶桶、剪刀与自动抚摸机（周一周二不在柜台）。"},
                    {"id": "Traveler", "name": "旅行货车（猪车）", "x": 26, "y": 25, "kind": "shop", "shopId": "Traveler", "desc": "每周五、周日 06:00–20:00 停驻池塘上方，刷稀有种子与收集包物品。"},
                    {"id": "WizardTower", "name": "法师塔", "x": 8, "y": 25, "kind": "poi", "desc": "建造魔法建筑（四大传送塔、祝尼魔小屋、黄金时钟）与地下室改外观。"},
                    {"id": "MasteryCave", "name": "1.6 精通山洞", "x": 82, "y": 66, "kind": "poi", "jumpTab": "skills", "desc": "五项基础技能全部达到 10 级后解锁，累积精通经验领取五大强力精通。"},
                    {"id": "HatMouse", "name": "帽子老鼠店", "x": 30, "y": 86, "kind": "poi", "desc": "解锁成就后在此购买各种帽子与宠物装饰。"},
                ],
                "exits": [
                    {"label": "↑ 自家农场", "target": "Farm", "x": 66, "y": 6},
                    {"label": "→ 鹈鹕镇", "target": "Town", "x": 92, "y": 24},
                    {"label": "↖ 秘密森林", "target": "Woods", "x": 7, "y": 12},
                    {"label": "↘ 下水道铁栅", "target": "Sewer", "x": 86, "y": 92},
                ],
            },
            {
                "id": "Beach", "name": "海滩", "short": "海滩", "group": "mainland",
                "worldPos": [66, 79], "mapImg": "/static/img/maps/beach.jpg",
                "desc": "小镇正南方的沙滩与码头。威利渔具店在这里，修好船后可直接乘船前往姜岛。",
                "mapKeys": ["Beach", "FishShop", "ElliottHouse"],
                "fastTravel": ["海滩传送柱", "海滩图腾"],
                "pois": ["威利渔具店 & 姜岛乘船处", "东侧潮汐池（300木材修桥）", "冬季夜市"],
                "fishLocs": ["Ocean", "East Pier on The Beach. Requires level 5 fishing.", "Night Market (submarine)"],
                "forageBySeason": {"春": ["(O)372", "(O)392", "(O)393", "(O)397", "(O)718", "(O)719", "(O)723"], "夏": ["(O)372", "(O)392", "(O)393", "(O)394", "(O)397", "(O)718", "(O)719", "(O)723"], "秋": ["(O)372", "(O)392", "(O)393", "(O)397", "(O)718", "(O)719", "(O)723"], "冬": ["(O)372", "(O)392", "(O)393", "(O)397", "(O)718", "(O)719", "(O)723"]},
                "subPoints": [
                    {"id": "FishShop", "name": "威利渔具店 & 姜岛船舱", "x": 29, "y": 34, "kind": "shop", "shopId": "FishShop", "desc": "购买鱼竿/鱼饵/蟹笼/浮标；后门船舱花 1,000g 随时乘船去姜岛。"},
                    {"id": "ElliottHouse", "name": "艾利欧特小屋", "x": 49, "y": 18, "kind": "poi", "desc": "海滩中部木屋，艾利欧特住处。"},
                    {"id": "TidePools", "name": "东侧潮汐池", "x": 82, "y": 42, "kind": "poi", "desc": "花 300 木材修桥后可每日拾取珊瑚、海胆，并可在此钓绯红鱼（夏季）。"},
                ],
                "exits": [
                    {"label": "↑ 鹈鹕镇", "target": "Town", "x": 42, "y": 7},
                    {"label": "⛵ 乘船去姜岛", "target": "IslandSouth", "x": 28, "y": 54},
                ],
            },
            {
                "id": "Desert", "name": "卡利科沙漠", "short": "沙漠", "group": "mainland",
                "worldPos": [14, 14], "mapImg": "/static/img/maps/desert.png",
                "desc": "修好巴士后 500g 乘车到达。头骨山洞冲层、绿洲买杨桃种子、沙漠商人换楼梯都在这里。",
                "mapKeys": ["Desert", "SandyHouse"],
                "fastTravel": ["巴士站乘车（500g）", "沙漠传送柱", "沙漠图腾"],
                "pois": ["头骨山洞入口", "绿洲商店（桑迪）", "沙漠商人", "沙漠三柱（拿银河剑）"],
                "fishLocs": ["Desert"],
                "forageBySeason": {"春": ["(O)88", "(O)90"], "夏": ["(O)88", "(O)90"], "秋": ["(O)88", "(O)90"], "冬": ["(O)88", "(O)90"]},
                "subPoints": [
                    {"id": "Sandy", "name": "绿洲商店（桑迪）", "x": 18, "y": 72, "kind": "shop", "shopId": "Sandy", "desc": "售卖杨桃、大黄、甜菜种子与星之果实；楼上需会员卡进齐先生赌场。"},
                    {"id": "DesertTrade", "name": "沙漠商人", "x": 62, "y": 34, "kind": "shop", "shopId": "DesertTrade", "desc": "周日可用翡翠 1:1 换楼梯，日常红宝石换香辣鳗鱼、钻石换三倍咖啡。"},
                    {"id": "SkullCavern", "name": "头骨山洞入口", "x": 20, "y": 12, "kind": "mine", "mineIdx": 3, "desc": "无电梯无限层数，40 层以下铱矿与五彩碎片爆率显著升高。"},
                    {"id": "ThreePillars", "name": "沙漠三柱", "x": 78, "y": 20, "kind": "poi", "desc": "手持五彩碎片站到三柱中心，可免费换取第一把银河剑。"},
                ],
                "exits": [
                    {"label": "🚌 乘巴士回农场", "target": "Farm", "x": 46, "y": 88},
                ],
            },
            {
                "id": "Woods", "name": "秘密森林", "short": "密林", "group": "mainland",
                "worldPos": [15, 63], "mapImg": "/static/img/maps/woods.png",
                "desc": "煤矿森林西北角砍开大木桩（需钢斧）进入，每天稳定产 12 个硬木。",
                "mapKeys": ["Woods"],
                "fastTravel": ["煤矿森林西北角（需钢斧）"],
                "pois": ["每日 6 个大木桩（12 硬木）", "老大师雕像（拿星之果实）", "秘密池塘"],
                "fishLocs": ["Secret Woods"],
                "forageBySeason": {"春": ["(O)257", "(O)259"], "夏": ["(O)259", "(O)420"], "秋": ["(O)404", "(O)420", "(O)422"], "冬": ["(O)412", "(O)418"]},
                "subPoints": [
                    {"id": "Cannoli", "name": "老大师卡诺利雕像", "x": 26, "y": 36, "kind": "poi", "desc": "献祭 1 个宝石甜莓即可永久增加体力上限（星之果实）。"},
                    {"id": "HardwoodStumps", "name": "每日硬木桩区", "x": 58, "y": 52, "kind": "poi", "desc": "每天固定刷新 6 个大木桩（共 12 硬木），下方有隐蔽通道通往另外 2 个。"},
                    {"id": "WoodsPond", "name": "秘密池塘", "x": 40, "y": 74, "kind": "poi", "desc": "可钓得木跃鱼与鲶鱼（雨天）。"},
                ],
                "exits": [
                    {"label": "→ 返回煤矿森林", "target": "Forest", "x": 92, "y": 52},
                ],
            },
            {
                "id": "Railroad", "name": "火车站与温泉", "short": "温泉", "group": "mainland",
                "worldPos": [53, 12], "mapImg": None,
                "desc": "深山最北端。泡温泉极快回满体力，后期暗黑护身符任务也从此通往女巫沼泽。",
                "mapKeys": ["Railroad", "BathHouse_Pool", "BathHouse_WomensLocker", "BathHouse_MensLocker"],
                "fastTravel": ["深山北口步行"],
                "pois": ["温泉澡堂", "火车铁轨", "女巫沼泽传送点"],
                "fishLocs": [],
                "forageBySeason": {"春": [], "夏": [], "秋": [], "冬": []},
                "subPoints": [
                    {"id": "BathHouse", "name": "温泉澡堂", "x": 22, "y": 62, "kind": "poi", "desc": "下水静止不动即可极快回满体力与生命（前期缺体力神器）。"},
                    {"id": "Train", "name": "火车铁轨", "x": 54, "y": 45, "kind": "poi", "desc": "白天偶遇火车经过会掉落大量煤炭、矿石、晶球与妖精靴。"},
                    {"id": "WitchCave", "name": "女巫沼泽入口", "x": 52, "y": 22, "kind": "poi", "desc": "献祭虚空蛋黄酱后通往女巫小屋（可抹除前任记忆/变身暗黑神龛）。"},
                ],
                "exits": [
                    {"label": "↓ 返回深山", "target": "Mountain", "x": 50, "y": 90},
                ],
            },
            {
                "id": "Sewer", "name": "下水道", "short": "下水道", "group": "mainland",
                "worldPos": [53, 66], "mapImg": None,
                "desc": "博物馆捐满 60 件解锁生锈钥匙进入。科罗布斯周五卖铱洒水器，也可在此洗点换职业。",
                "mapKeys": ["Sewer", "MutantBugLair"],
                "fastTravel": ["生锈的钥匙开启（小镇南端井盖/森林南口铁栅栏）"],
                "pois": ["科罗布斯商店", "不确定雕像（洗点换职业）", "突变虫穴"],
                "fishLocs": ["Sewers", "Mutant Bug Lair"],
                "forageBySeason": {"春": [], "夏": [], "秋": [], "冬": []},
                "subPoints": [
                    {"id": "ShadowShop", "name": "科罗布斯商店", "x": 62, "y": 52, "kind": "shop", "shopId": "ShadowShop", "desc": "每周五卖 1 个铱洒水器（10,000g），并售卖回程魔杖（200万g）与星之果实。"},
                    {"id": "UncertaintyStatue", "name": "不确定雕像（洗点）", "x": 34, "y": 46, "kind": "poi", "jumpTab": "skills", "desc": "花 10,000g 重选任意一项技能的 5 级与 10 级职业分支（次日生效）。"},
                    {"id": "BugLair", "name": "突变虫穴", "x": 20, "y": 32, "kind": "poi", "desc": "每天刷大量纤维与虫肉，适合批量制作鱼饵与茶苗。"},
                ],
                "exits": [
                    {"label": "↑ 返回鹈鹕镇", "target": "Town", "x": 42, "y": 10},
                    {"label": "← 返回煤矿森林", "target": "Forest", "x": 14, "y": 84},
                ],
            },
            {
                "id": "IslandWest", "name": "姜岛西部·农场", "short": "西部农场", "group": "island",
                "islandPos": [25, 52], "mapImg": "/static/img/maps/island_west.png",
                "desc": "姜岛核心耕作区，相当于超大露天温室（四季可种无乌鸦）；西北角有齐先生核桃房。",
                "mapKeys": ["IslandWest"],
                "fastTravel": ["姜岛图腾", "姜岛传送柱"],
                "pois": ["姜岛农场（约 700+ 格可耕地）", "齐先生核桃房", "美食青蛙洞（15金核桃）"],
                "fishLocs": ["Ginger Island Oceans"],
                "forageBySeason": {"春": ["(O)829", "(O)830"], "夏": ["(O)829", "(O)830"], "秋": ["(O)829", "(O)830"], "冬": ["(O)829", "(O)830"]},
                "subPoints": [
                    {"id": "IslandFarm", "name": "姜岛农场与农舍", "x": 68, "y": 52, "kind": "poi", "desc": "全年四季皆可种植任意季节作物且无乌鸦；修复姜岛农舍后可在此过夜。"},
                    {"id": "QiGemShop", "name": "齐先生核桃房", "x": 16, "y": 28, "kind": "shop", "shopId": "QiGemShop", "desc": "累计找到 100 颗金核桃开门，接取齐钻周常委托并用齐钻换银河之魂/压力喷嘴。"},
                    {"id": "FrogCave", "name": "美食青蛙洞", "x": 78, "y": 30, "kind": "poi", "desc": "在姜岛农场种出甜瓜、小麦、大蒜不要收割，回来找青蛙对话可得 3×5=15 颗金核桃。"},
                ],
                "exits": [
                    {"label": "→ 姜岛南部·码头", "target": "IslandSouth", "x": 92, "y": 54},
                ],
            },
            {
                "id": "IslandNorth", "name": "姜岛北部·火山", "short": "北部火山", "group": "island",
                "islandPos": [53, 28], "mapImg": "/static/img/maps/island_north.png",
                "desc": "最北端火山地牢 10 层是附魔锻造台；左侧是蜗牛教授挖掘场；山脚有姜岛商人。",
                "mapKeys": ["IslandNorth"],
                "fastTravel": ["姜岛鹦鹉快线（火山口）"],
                "pois": ["火山地牢（10层锻造台）", "姜岛商人", "挖掘场与蜗牛教授帐篷"],
                "fishLocs": ["Ginger Island Rivers", "Volcano Caldera"],
                "forageBySeason": {"春": ["(O)829"], "夏": ["(O)829"], "秋": ["(O)829"], "冬": ["(O)829"]},
                "subPoints": [
                    {"id": "VolcanoEntrance", "name": "火山地牢 & 10层锻造台", "x": 50, "y": 14, "kind": "mine", "mineIdx": 4, "desc": "喷壶浇水铺路过岩浆河；10 层锻造台用火山晶石/五彩石/龙牙强化与附魔装备。"},
                    {"id": "VolcanoShop", "name": "火山 5 层矮人", "x": 62, "y": 18, "kind": "shop", "shopId": "VolcanoShop", "desc": "火山第 5 层补给点，售卖炸弹、熔岩菇与实用道具。"},
                    {"id": "IslandTrade", "name": "姜岛商人", "x": 56, "y": 74, "kind": "shop", "shopId": "IslandTrade", "desc": "用骨头碎片、火山晶石与芋头块兑换香蕉/芒果树苗及姜岛传送图腾。"},
                    {"id": "DigSite", "name": "挖掘场 & 蜗牛教授", "x": 22, "y": 48, "kind": "poi", "desc": "敲碎骨头节点收集 4 套完整化石捐给蜗牛教授，拿 11 颗金核桃与鸵鸟孵化器配方。"},
                ],
                "exits": [
                    {"label": "↓ 姜岛南部·码头", "target": "IslandSouth", "x": 48, "y": 93},
                    {"label": "↙ 姜岛西部·农场", "target": "IslandWest", "x": 8, "y": 78},
                ],
            },
            {
                "id": "IslandSouth", "name": "姜岛南部·码头", "short": "南部码头", "group": "island",
                "islandPos": [55, 72], "mapImg": "/static/img/maps/island_south.png",
                "desc": "威利船只靠岸点。解锁海滩度假村后全镇村民会轮流来晒太阳；东侧通往美人鱼沙滩。",
                "mapKeys": ["IslandSouth", "IslandSouthEastCave"],
                "fastTravel": ["威利船舱（1,000g）"],
                "pois": ["姜岛码头", "海滩度假村", "通往美人鱼沙滩"],
                "fishLocs": ["Ginger Island Oceans"],
                "forageBySeason": {"春": [], "夏": [], "秋": [], "冬": []},
                "subPoints": [
                    {"id": "IslandDock", "name": "姜岛码头", "x": 46, "y": 88, "kind": "poi", "desc": "乘威利渔船抵达与返程点。"},
                    {"id": "Resort", "name": "海滩度假村", "x": 44, "y": 44, "kind": "poi", "desc": "修复后村民会来度假，格斯不定期在酒吧摆摊卖热带咖喱配方。"},
                ],
                "exits": [
                    {"label": "↑ 北部·火山", "target": "IslandNorth", "x": 46, "y": 7},
                    {"label": "← 西部·农场", "target": "IslandWest", "x": 8, "y": 48},
                    {"label": "→ 东部·丛林", "target": "IslandEast", "x": 91, "y": 32},
                    {"label": "↘ 美人鱼沙滩", "target": "IslandSouthEast", "x": 90, "y": 74},
                    {"label": "⛵ 乘船回海滩", "target": "Beach", "x": 46, "y": 95},
                ],
            },
            {
                "id": "IslandEast", "name": "姜岛东部·丛林", "short": "东部丛林", "group": "island",
                "islandPos": [75, 48], "mapImg": "/static/img/maps/island_east.png",
                "desc": "初登姜岛认识雷欧的丛林，内有雷欧小屋、香蕉祭坛与鹦鹉快线；再往右的隐藏小路通往宝石鸟神龛。",
                "mapKeys": ["IslandEast", "IslandHut"],
                "fastTravel": ["南部码头向右进入", "姜岛鹦鹉快线（丛林站）"],
                "pois": ["雷欧小屋", "香蕉祭坛（3颗金核桃）", "通往宝石鸟神龛隐藏小路"],
                "fishLocs": [],
                "forageBySeason": {"春": [], "夏": [], "秋": [], "冬": []},
                "subPoints": [
                    {"id": "LeoHut", "name": "雷欧小屋", "x": 50, "y": 15, "kind": "poi", "desc": "给这里的鹦鹉投喂第 1 颗金核桃，开启姜岛各区域探索。"},
                    {"id": "BananaShrine", "name": "香蕉祭坛", "x": 38, "y": 44, "kind": "poi", "desc": "在石台放置 1 根香蕉，召唤猩猩获得 3 颗金核桃。"},
                    {"id": "JungleParrot", "name": "鹦鹉快线·丛林站（旁有神龛暗道）", "x": 66, "y": 46, "kind": "poi", "desc": "丛林传送站；站台正南一格向右穿树叶隐藏小路，可直达宝石鸟神龛。"},
                ],
                "exits": [
                    {"label": "← 姜岛南部·码头", "target": "IslandSouth", "x": 10, "y": 76},
                    {"label": "→ 东部·宝石鸟神龛", "target": "IslandShrine", "x": 79, "y": 51},
                ],
            },
            {
                "id": "IslandShrine", "name": "姜岛东部·宝石鸟神龛", "short": "宝石鸟神龛", "group": "island",
                "islandPos": [90, 44], "mapImg": "/static/img/maps/island_shrine.png",
                "desc": "位于东部丛林最右侧隐藏小路尽头（入口在丛林鹦鹉快线正南一格向右）。集齐雨天四区宝石鸟掉落的 4 颗宝石放上对应基座获 5 颗金核桃。",
                "mapKeys": ["IslandShrine"],
                "fastTravel": ["东部丛林鹦鹉快线南 1 格向右隐藏小路"],
                "pois": ["四方宝石鸟神龛（北=火山 / 南=海浪 / 东=棕榈树 / 西=爱心）"],
                "fishLocs": [],
                "forageBySeason": {"春": [], "夏": [], "秋": [], "冬": []},
                "subPoints": [
                    {"id": "GemBirdShrine", "name": "四方宝石鸟神龛", "x": 50, "y": 50, "kind": "poi", "desc": "雨天在姜岛北/南/东/西四区找到对应宝石鸟掉落的宝石，放到此处 4 个基座（北火山、南浪花、东棕榈树、西爱心）获 5 颗金核桃。"},
                ],
                "exits": [
                    {"label": "← 返回东部·丛林", "target": "IslandEast", "x": 10, "y": 55},
                ],
            },
            {
                "id": "IslandSouthEast", "name": "姜岛东南·美人鱼沙滩", "short": "美人鱼沙滩", "group": "island",
                "islandPos": [82, 74], "mapImg": "/static/img/maps/island_southeast.png",
                "desc": "修复海滩度假村后解锁东侧海滩，下雨天可解美人鱼长笛块谜题，右上洞穴为海盗湾。",
                "mapKeys": ["IslandSouthEastCave"],
                "fastTravel": ["海滩度假村右侧海滩"],
                "pois": ["美人鱼长笛块谜题（5金核桃）", "海盗湾飞镖（3金核桃） & 黄貂鱼"],
                "fishLocs": ["Pirate Cove (Ginger Island)"],
                "forageBySeason": {"春": [], "夏": [], "秋": [], "冬": []},
                "subPoints": [
                    {"id": "MermaidPuzzle", "name": "美人鱼沙滩谜题", "x": 48, "y": 54, "kind": "poi", "desc": "下雨天按石块数放 5 个长笛块调音高 1-11-9-5-7 走过触发，获 5 颗金核桃。"},
                    {"id": "PirateCove", "name": "海盗湾入口", "x": 76, "y": 36, "kind": "poi", "desc": "偶数日 20:00 后晴天进入有海盗聚会（玩飞镖全胜 3 轮拿 3 颗金核桃），池内可钓黄貂鱼。"},
                ],
                "exits": [
                    {"label": "← 姜岛南部·码头", "target": "IslandSouth", "x": 8, "y": 64},
                ],
            },
        ],
        "farmTypes": {
            "0": {"name": "标准农场", "mapImg": "/static/img/maps/farm_standard.png", "desc": "最宽敞的传统耕作地图，几乎全图可耕作，最适合大规模种田与摆建筑。", "subPoints": [{"id": "FarmHouse", "name": "农舍与出货箱", "x": 64, "y": 18, "kind": "poi", "desc": "夜间睡觉保存进度、厨房做菜；门口出货箱每日自动结算收益。"}, {"id": "Greenhouse", "name": "温室", "x": 28, "y": 14, "kind": "poi", "desc": "四季恒温且无乌鸦侵扰，最适合全天候种植上古水果或杨桃。"}, {"id": "GrandpaShrine", "name": "爷爷的神龛", "x": 9, "y": 12, "kind": "poi", "desc": "第 3 年初评价达 4 盏蜡烛后，交互可领取每日产铱矿石的完美雕像。"}]},
            "1": {"name": "河边农场", "mapImg": "/static/img/maps/farm_riverland.png", "desc": "岛屿与河流交错，农场水域可直接钓小镇河流鱼，开局自带熏鱼机。", "subPoints": [{"id": "FarmHouse", "name": "农舍与出货箱", "x": 64, "y": 18, "kind": "poi", "desc": "夜间睡觉保存进度、厨房做菜。"}, {"id": "Greenhouse", "name": "温室", "x": 28, "y": 14, "kind": "poi", "desc": "四季恒温无乌鸦。"}, {"id": "GrandpaShrine", "name": "爷爷的神龛", "x": 9, "y": 12, "kind": "poi", "desc": "第 3 年评价领完美雕像。"}]},
            "2": {"name": "森林农场", "mapImg": "/static/img/maps/farm_forest.png", "desc": "西侧每天刷新 8 个可砍硬木桩，并出产森林采集物与木跃鱼。", "subPoints": [{"id": "FarmHouse", "name": "农舍与出货箱", "x": 64, "y": 18, "kind": "poi", "desc": "夜间睡觉保存进度、厨房做菜。"}, {"id": "Greenhouse", "name": "温室", "x": 28, "y": 14, "kind": "poi", "desc": "四季恒温无乌鸦。"}, {"id": "GrandpaShrine", "name": "爷爷的神龛", "x": 9, "y": 12, "kind": "poi", "desc": "第 3 年评价领完美雕像。"}]},
            "3": {"name": "山顶农场", "mapImg": "/static/img/maps/farm_hilltop.png", "desc": "西南角自带可挖矿石/晶球的高地采石场，适合早期挖矿。", "subPoints": [{"id": "FarmHouse", "name": "农舍与出货箱", "x": 64, "y": 18, "kind": "poi", "desc": "夜间睡觉保存进度、厨房做菜。"}, {"id": "Greenhouse", "name": "温室", "x": 28, "y": 14, "kind": "poi", "desc": "四季恒温无乌鸦。"}, {"id": "GrandpaShrine", "name": "爷爷的神龛", "x": 9, "y": 12, "kind": "poi", "desc": "第 3 年评价领完美雕像。"}]},
            "4": {"name": "荒野农场", "mapImg": "/static/img/maps/farm_wilderness.png", "desc": "夜晚农场会刷怪（随战斗等级提升），中央有大湖。", "subPoints": [{"id": "FarmHouse", "name": "农舍与出货箱", "x": 64, "y": 18, "kind": "poi", "desc": "夜间睡觉保存进度、厨房做菜。"}, {"id": "Greenhouse", "name": "温室", "x": 28, "y": 14, "kind": "poi", "desc": "四季恒温无乌鸦。"}, {"id": "GrandpaShrine", "name": "爷爷的神龛", "x": 9, "y": 12, "kind": "poi", "desc": "第 3 年评价领完美雕像。"}]},
            "5": {"name": "四角农场", "mapImg": "/static/img/maps/farm.png", "desc": "你的四角农场主基地：四块分区各具采石/硬木/池塘特色，最适合多人联机分工。", "subPoints": [{"id": "FarmHouse", "name": "农舍与出货箱", "x": 72, "y": 18, "kind": "poi", "desc": "夜间睡觉保存进度、厨房做菜；门口出货箱每日自动结算收益。"}, {"id": "Greenhouse", "name": "温室", "x": 48, "y": 20, "kind": "poi", "desc": "四季恒温且无乌鸦侵扰，最适合全天候种植上古水果或杨桃。"}, {"id": "GrandpaShrine", "name": "爷爷的神龛", "x": 14, "y": 15, "kind": "poi", "desc": "第 3 年初评价达 4 盏蜡烛后，交互可领取每日产铱矿石的完美雕像。"}, {"id": "QuarryCorner", "name": "四角农场采石区", "x": 74, "y": 78, "kind": "poi", "desc": "右下象限专属采石区，定期刷新普通矿石与晶球。"}]},
            "6": {"name": "海滩农场", "mapImg": "/static/img/maps/farm_beach.png", "desc": "沙滩上不可使用洒水器（仅小块泥土区可用），但海边会冲上补给箱并可钓海鱼。", "subPoints": [{"id": "FarmHouse", "name": "农舍与出货箱", "x": 64, "y": 18, "kind": "poi", "desc": "夜间睡觉保存进度、厨房做菜。"}, {"id": "Greenhouse", "name": "温室", "x": 28, "y": 14, "kind": "poi", "desc": "四季恒温无乌鸦。"}, {"id": "GrandpaShrine", "name": "爷爷的神龛", "x": 9, "y": 12, "kind": "poi", "desc": "第 3 年评价领完美雕像。"}]},
            "MeadowlandsFarm": {"name": "草原农场", "mapImg": "/static/img/maps/farm_meadowlands.png", "desc": "1.6 新增开局自带鸡舍与 2 只小鸡，蓝色牧草动物吃后好感翻倍。", "subPoints": [{"id": "FarmHouse", "name": "农舍与出货箱", "x": 64, "y": 18, "kind": "poi", "desc": "夜间睡觉保存进度、厨房做菜。"}, {"id": "Greenhouse", "name": "温室", "x": 28, "y": 14, "kind": "poi", "desc": "四季恒温无乌鸦。"}, {"id": "GrandpaShrine", "name": "爷爷的神龛", "x": 9, "y": 12, "kind": "poi", "desc": "第 3 年评价领完美雕像。"}]},
        },
        "stardrops": [
            {"mailKey": "CF_Fair", "name": "星露谷展览会", "source": "秋 16 日 · 鹈鹕镇广场", "how": "玩转盘/钓鱼/打靶攒够 2,000 星币，在展台直接兑换", "jumpKind": "wiki", "jumpTarget": "calendar", "jumpLabel": "查看日历攻略"},
            {"mailKey": "CF_Mines", "name": "矿井第 100 层", "source": "深山矿井 100 层", "how": "打通矿井到第 100 层开启红色宝箱直接获得", "jumpKind": "map", "jumpTarget": "Mountain|Mine", "jumpLabel": "定位矿井入口"},
            {"mailKey": "CF_Spouse", "name": "配偶 12.5 心赠礼", "source": "婚后农舍", "how": "与配偶结婚并刷满 12.5 心（3125 好感），早上在家里对话赠送", "jumpKind": "wiki", "jumpTarget": "villagers", "jumpLabel": "查看村民攻略"},
            {"mailKey": "CF_Sewer", "name": "下水道科罗布斯", "source": "下水道商店", "how": "捐满 60 件博物馆拿生锈钥匙，找科罗布斯花 20,000g 购买", "jumpKind": "shop", "jumpTarget": "ShadowShop", "jumpLabel": "看科罗布斯货架"},
            {"mailKey": "CF_Statue", "name": "秘密森林老大师雕像", "source": "秘密森林", "how": "秋季种出宝石甜莓，带去秘密森林献祭给卡诺利雕像", "jumpKind": "map", "jumpTarget": "Woods|Cannoli", "jumpLabel": "定位老大师雕像", "itemId": "(O)417"},
            {"mailKey": "CF_Fish", "name": "全钓鱼图鉴达成", "source": "威利来信", "how": "钓齐游戏内全部鱼类图鉴后，次日威利寄信随信附赠", "jumpKind": "wiki", "jumpTarget": "fish", "jumpLabel": "查看钓鱼缺口"},
            {"mailKey": "museumComplete", "name": "博物馆全收集", "source": "博物馆图书馆", "how": "向冈瑟捐齐全部 95 件古物与矿物后领取最终奖励", "jumpKind": "wiki", "jumpTarget": "museum", "jumpLabel": "查看博物馆缺口"},
        ],
        "rarecrows": [
            {"num": 1, "id": "(BC)110", "name": "珍奇乌鸦 #1（芜菁头）", "where": "秋 16 日 · 星露谷展览会", "cost": "800 星币", "jumpKind": "wiki", "jumpTarget": "calendar", "jumpLabel": "看日历"},
            {"num": 2, "id": "(BC)113", "name": "珍奇乌鸦 #2（女巫）", "where": "秋 27 日 · 万灵节", "cost": "5,000g（皮埃尔摊位）", "jumpKind": "wiki", "jumpTarget": "calendar", "jumpLabel": "看日历"},
            {"num": 3, "id": "(BC)126", "name": "珍奇乌鸦 #3（外星人）", "where": "沙漠绿洲楼上 · 齐先生赌场", "cost": "10,000 齐币", "jumpKind": "map", "jumpTarget": "Desert|Sandy", "jumpLabel": "定位沙漠绿洲"},
            {"num": 4, "id": "(BC)136", "name": "珍奇乌鸦 #4（雪人）", "where": "旅行货车（猪车 · 秋/冬）& 冬 15–17 夜市", "cost": "4,000g / 5,000g", "jumpKind": "shop", "jumpTarget": "Traveler", "jumpLabel": "看猪车位置"},
            {"num": 5, "id": "(BC)137", "name": "珍奇乌鸦 #5（花舞女孩）", "where": "春 24 日 · 花舞节", "cost": "2,500g（皮埃尔摊位）", "jumpKind": "wiki", "jumpTarget": "calendar", "jumpLabel": "看日历"},
            {"num": 6, "id": "(BC)138", "name": "珍奇乌鸦 #6（矮人）", "where": "矿井入口右侧 · 矮人商店", "cost": "2,500g", "jumpKind": "shop", "jumpTarget": "Dwarf", "jumpLabel": "看矮人商店"},
            {"num": 7, "id": "(BC)139", "name": "珍奇乌鸦 #7（浣熊）", "where": "博物馆累计捐赠 20 件古物", "cost": "捐赠奖励", "jumpKind": "wiki", "jumpTarget": "museum", "jumpLabel": "看博物馆收集"},
            {"num": 8, "id": "(BC)140", "name": "珍奇乌鸦 #8（部落面具）", "where": "博物馆累计捐赠 40 件古物", "cost": "捐赠奖励", "jumpKind": "wiki", "jumpTarget": "museum", "jumpLabel": "看博物馆收集"},
        ],
        "deluxeScarecrowId": "(BC)167",
        "mines": [
            {"area": "普通矿井 1–39 层", "floors": "1–39", "ores": ["(O)378", "(O)382"], "monsters": "绿史莱姆、臭虫、蛆、掘地虫、岩石蟹", "tips": "刷铜矿石、煤炭和虫肉（做鱼饵）；1–29 层刷虫杀手目标很快"},
            {"area": "普通矿井 40–79 层（冰层）", "floors": "40–79", "ores": ["(O)380", "(O)382"], "monsters": "灰尘精灵（必刷煤炭）、冰蝙蝠、蓝史莱姆、幽灵", "tips": "45/55/65 层电梯反复刷灰尘精灵，是煤炭和窃贼戒指最快来源"},
            {"area": "普通矿井 80–120 层（熔岩层）", "floors": "80–120", "ores": ["(O)384", "(O)82"], "monsters": "暗影狂徒、暗影萨满、熔岩蝙蝠、金属头、红史莱姆", "tips": "刷金矿、火石英与虚空精华；120 层拿骷髅钥匙"},
            {"area": "头骨山洞（沙漠）", "floors": "1–∞", "ores": ["(O)386", "(O)74", "(O)749"], "monsters": "飞蛇、木乃伊、大史莱姆、铱蝠、紫色螃蟹", "tips": "40 层以下铱矿大幅增多；带足楼梯/炸弹/香辣鳗鱼/十字军附魔武器打木乃伊"},
            {"area": "姜岛火山地牢", "floors": "1–10", "ores": ["(O)848", "(O)852", "(O)386"], "monsters": "熔岩潜伏怪、老虎史莱姆、矮人哨兵、火花精灵", "tips": "5 层矮人商店可补给；10 层山顶锻造台用火山晶石/龙牙/五彩石附魔武器工具"},
        ],
        "walnuts": [
            {"id": "east", "name": "姜岛东部（丛林）", "total": 8, "items": ["刚登岛顺小路右边进丛林树丛 1 个", "热带宝石鸟谜题（下雨天 4 个区域各找 1 颗宝石放台座）共 5 个", "雷欧小屋内喂鹦鹉 1 个", "香蕉神龛献祭香蕉共 3 个（与丛林树砸落合计 8 个）"]},
            {"id": "north", "name": "姜岛北部（火山外）", "total": 26, "items": ["北部多处隐藏灌木丛直接摘取（约 8 个）", "沙地/土坑挖掘点（日记残页提示，约 6 个）", "火山入口左侧用喷壶泼岩浆通道绕进去拿 2 个", "商人右侧斜坡暗道 & 大树弹弓打落共 3 个", "矿坑/挖掘点/日记残页相关补充约 7 个"]},
            {"id": "west", "name": "姜岛西部（农场区）", "total": 40, "items": ["农场收获单一作物（非反复再生）概率掉落 5 个", "海边/沙滩星形挖掘点 & 潮汐池敲蚌壳 6 个", "鸟群飞走后的隐藏通道 & 灌木丛 8 个", "西北部海盗/老虎史莱姆掉落 1 个 & 农舍周边挖点 5 个", "青蛙洞穴完成 3 种指定作物展示（甜瓜/小麦/大蒜）共 15 个"]},
            {"id": "south", "name": "姜岛南部（码头与度假村）", "total": 10, "items": ["码头右下角沙滩星形点/椰子树边 2 个", "海盗妻子任务线（给老兵照片换回传家宝最终得）5 个", "钓鱼/水边星形挖点与树丛 3 个"]},
            {"id": "volcano", "name": "火山地牢内", "total": 17, "items": ["打怪掉落（5 个）", "挖矿/敲矿石（5 个）", "开启普通宝箱（1 个）与稀有宝箱（1 个）", "金属箱/出口/10 层锻造台左侧隐藏出口共 5 个"]},
            {"id": "dig", "name": "挖掘场 & 蜗牛教授帐篷", "total": 11, "items": ["蜗牛教授化石收集捐赠（4 套完整化石 + 2 题问答）共 11 个"]},
            {"id": "misc", "name": "通用活动 / 海盗湾 / 美人鱼", "total": 18, "items": ["海滩/全岛钓鱼出货（5 个）", "敲开金椰子（1 个）", "海盗湾飞镖小游戏 3 轮全胜（3 个）", "东南部海滩下雨天美人鱼音符块谜题（5 个）", "西侧洞穴打地鼠/海盗湾挖点等（4 个）"]},
        ],
    }

    CAT_NAME_MAP = {
        -75: "蔬菜", -79: "水果", -80: "花", -81: "采集", -17: "采集",
        -74: "种子", -19: "肥料", -5: "蛋", -6: "牛奶", -14: "肉",
        -18: "动物产品", -26: "工匠物品", -27: "树液制品", -7: "烹饪", -25: "食材",
        -4: "鱼", -23: "鱼", -21: "鱼饵", -22: "渔具", -15: "资源", -16: "资源",
        -8: "制作", -9: "加工机器", -24: "家具", -2: "宝石", -12: "矿物",
        -28: "怪物战利品", -20: "垃圾", -102: "书", -103: "技能书",
        -99: "工具", -98: "武器", -97: "靴子", -96: "戒指", -95: "帽子", -100: "衣服", -101: "饰品",
    }

    def official_cat_name(it):
        kind = it.get("kind") or ""
        cat = int(it.get("category") or 0)
        if kind == "Arch":
            return "古物"
        if kind == "Minerals" and cat != -2:
            return "矿物"
        if kind == "BigCraftable":
            return "加工机器"
        if kind in ("Tool", "Weapon", "Ring", "Boots", "Hat", "Trinket"):
            return {"Tool": "工具", "Weapon": "武器", "Ring": "戒指", "Boots": "靴子", "Hat": "帽子", "Trinket": "饰品"}[kind]
        if cat in CAT_NAME_MAP:
            return CAT_NAME_MAP[cat]
        if kind == "Crafting":
            return "制作"
        if kind == "Seeds":
            return "种子"
        return "无分类"

    TRINKET_DEFS = [
        ("(TR)FairyBox", "仙女盒", "Fairy Box", "召唤一个跟随你的仙女，战斗时提供治疗"),
        ("(TR)ParrotEgg", "鹦鹉蛋", "Parrot Egg", "召唤一只跟随你的鹦鹉，杀怪时有概率掉落金币"),
        ("(TR)IceRod", "寒冰法杖", "Ice Rod", "定期发射冰球，冻结路径上的敌人"),
        ("(TR)MagicQuiver", "魔法箭筒", "Magic Quiver", "定期向附近的敌人射出魔法箭"),
        ("(TR)BasiliskPaw", "蜥怪的爪子", "Basilisk Paw", "免疫所有负面状态效果"),
        ("(TR)FrogEgg", "青蛙蛋", "Frog Egg", "召唤一只跟随你的饥饿青蛙，吞噬附近敌人"),
        ("(TR)IridiumSpur", "黄金马刺", "Golden Spur", "打出暴击时短暂获得加速效果"),
        ("(TR)MagicHairGel", "魔法发胶", "Magic Hair Gel", "让头发呈现五彩渐变的炫彩效果"),
    ]
    for tid, tname, ten, tdesc in TRINKET_DEFS:
        ensure_item(tid, {
            "id": tid, "name": tname, "en": ten, "kind": "Trinket",
            "category": -101, "price": 1000, "desc": tdesc,
        })

    for it in items.values():
        it["catName"] = official_cat_name(it)

    wiki = {
        "version": 1,
        "saladBaseline": {
            "id": SALAD_ID,
            "name": "沙拉",
            "price": SALAD_PRICE,
            "energy": SALAD_ENERGY,
            "health": SALAD_HEALTH,
            "goldPerEnergy": round(SALAD_GPE, 2),
            "goldPerHealth": round(SALAD_GPH, 2),
        },
        "sprites": sprites,
        "categories": VIRTUAL_CATEGORIES,
        "universalLoves": uni_loves,
        "universalLikes": uni_likes,
        "items": items,
        "villagers": villagers,
        "buildings": blds_out,
        "artisan": artisan,
        "animals": animals_out,
        "collections": {
            "shippable": shippable_ids,
            "fish": fish_collection_ids,
            "cooking": cooking_list,
            "crafting": crafting_list,
            "museum": museum_ids,
        },
        "enchantments": enchantments,
        "skills": skills_data,
        "shops": shops_catalog,
        "worldAtlas": world_atlas,
        "nameIndex": name_index,
    }
    with open(os.path.join(DATA_DIR, "wiki.json"), "w", encoding="utf-8") as f:
        json.dump(wiki, f, ensure_ascii=False, separators=(",", ":"))

    # Enrich calendar.json with festival guides
    for fest in cal_data.get("festivals", []):
        g = FESTIVAL_GUIDES.get(fest.get("name"))
        if g:
            fest["guide"] = g
    with open(os.path.join(DATA_DIR, "calendar.json"), "w", encoding="utf-8") as f:
        json.dump(cal_data, f, ensure_ascii=False, indent=2)

    print(
        f"Built wiki.json: items={len(items)}, villagers={len(villagers)}, "
        f"buildings={len(blds_out)}, cook={len(cooking_list)}, craft={len(crafting_list)}, "
        f"ship={len(shippable_ids)}, fish={len(fish_collection_ids)}, museum={len(museum_ids)}"
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: build_wiki_data.py <sdv_out_dir>")
        sys.exit(2)
    build(sys.argv[1])
