#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""stardew-watch 记忆秘书 v3（结构化分型记忆 + 动作感知 + 按游戏日硬过期 + 聊天追加归档）

职责：
  tail      抓取 SMAPI 日志与 mod transcript 里新增的聊天行，追加到当日 chat log（防日志重启丢失）
  summarize 汇总聊天 + Boss 实际动作日志 + 游戏状态 + 旧记忆 -> 更新 journal / memory.json / memory.md -> 注入 extraInstructions

运行环境：游戏容器内（Python 3、LLM_API_KEY、MCP 18080）。
持久化目录挂载在 /stardew-mem。
用法：
  python3 secretary.py tail
  python3 secretary.py summarize [--force]
  python3 secretary.py rebuild
"""

import glob
import json
import os
import re
import sys
import time
import urllib.request

BASE      = '/stardew-mem'
MEMORY    = BASE + '/memory'
JOURNAL   = MEMORY + '/journal'
CHATDIR   = BASE + '/chat-logs'
OFFSETS_F = CHATDIR + '/.tail_offsets.json'
LOG_DIR   = '/root/.config/StardewValley/ErrorLogs'
MOD_LOG_DIR = '/content/Stardew Valley/Mods/BlindWhaleFarmer/logs'
TRANS_OFFS_F = CHATDIR + '/.transcript_offsets.json'
ACTION_OFFS_F = CHATDIR + '/.action_offsets.json'
# 每周大整理：记录上次整理的现实日期，保证一周只跑一次
WEEKLY_F = MEMORY + '/.last_weekly'
WORK_LEDGER_F = MEMORY + '/work-ledger.json'
# mod transcript 里的聊天：玩家说的话、Boss 自己的回复
TELL_RE = re.compile(r'💬\s*(\S+?)对你说：(.+)$')
SAY_RE  = re.compile(r'say\(\s*(\{.*?\})\s*\)')
_SAY_TEXT_FALLBACK_RE = re.compile(r'"text"\s*:\s*"((?:\\.|[^"\\])*)"')


def _extract_say_text(raw):
    m = SAY_RE.search(raw or '')
    if not m:
        return ''
    blob = m.group(1)
    try:
        data = json.loads(blob)
        if isinstance(data, dict):
            return str(data.get('text') or '').strip()
    except (ValueError, TypeError):
        pass
    fm = _SAY_TEXT_FALLBACK_RE.search(blob)
    return fm.group(1).replace('\\"', '"').strip() if fm else ''
GAME_STAMP_RE = re.compile(r'^\[(第\s*\d+\s*年\s*[春夏秋冬]\s*\d+\s*日\s*\d{2}:\d{2})\]')
CHAT_DIRTY_F = BASE + '/.chat_dirty'
# mod transcript 里 Boss 实际执行过的动作（排除 [MCP] 探针行）
ACTION_RE = re.compile(r'^\[(第\s*\d+\s*年\s*[春夏秋冬]\s*\d+\s*日\s*\d{2}:\d{2})\]\s+([a-z][a-z0-9_]*)\((.*?)\)\s*→\s*(.+)$')
SKIP_ACTIONS = {'get_state', 'get_guide', 'list_chests', 'toggle_ai', 'wait_chat', 'say', 'wait', 'move_to'}

MCP_URL   = 'http://127.0.0.1:18080/mcp'
SET_URL   = 'http://127.0.0.1:18080/settings'
BASE_URL = os.getenv('OPENAI_BASE_URL', '').rstrip('/')
API_URL = os.getenv('LLM_API_URL') or (BASE_URL or 'https://api.deepseek.com/v1') + '/chat/completions'
MODEL = os.getenv('LLM_MODEL') or 'deepseek-chat'
API_KEY = os.getenv('LLM_API_KEY') or os.getenv('DEEPSEEK_API_KEY') or os.getenv('OPENAI_API_KEY', '')
CA_FILE = os.getenv('SSL_CERT_FILE')

PLAYER_NAMES = [name.strip() for name in os.getenv('PLAYER_NAMES', '').split(',') if name.strip()]
PLAYERS = '真人玩家' + ('（' + '、'.join(PLAYER_NAMES) + '）' if PLAYER_NAMES else '')
PLAYER_PATTERN = '|'.join(map(re.escape, PLAYER_NAMES)) or r'(?!)'
PLAYER_PAIR = re.compile(rf'({PLAYER_PATTERN})\s*[（(]\s*({PLAYER_PATTERN})\s*[）)]')



# 聊天日志行：[16:21:09 INFO  ChatCommand] Player1: 你在吗 boss
CHAT_RE = re.compile(r'\[(\d{2}:\d{2}:\d{2}) INFO\s+ChatCommand\] (.*)')
# 忽略的噪音行
SKIP = ('Not a command message', '> ', '[ALOS]')

# 固定规则（始终放在 extraInstructions 开头）
BASE_RULES = (
    f'【玩家指令最高优先】{PLAYERS}在聊天里明确派活（做机器、挖矿、去某地、停手某事等）时，'
    '优先级高于你的每日日常流水线：先 say 确认收到，**立刻把这件事当成当前唯一目标动手完成并用 say 汇报**，做完再回日常；'
    '如果只是闲聊打招呼，say 回一句后继续干手里的活；如果玩家说某件事“已做完/不用做了/取消”，立刻停手且不再提起。'
    '【每日作息·无玩家派活时执行】起床先浇所有作物（下雨天跳过浇水）→ 收成熟作物 → 照顾动物 → 出货 ship_items → '
    '去镇上告示板 quest_board 看委托 → 最多做 1 件委托或 1 件采购 → 20:00 前回农舍整理背包 → '
    '22:00 上床。上床之后不再安排任何任务，也不要下床干活。'
    '【做少不贪多】没有玩家新派活时，一天只做上面这条链，外加维护作物；不要自己临时开辟新目标。'
    '挖矿、钓鱼、送礼这些只在这条链做完、且待办里没有别的事时才做，一天最多 1 件。做完一件再想下一件，别把 3 件事同时摊开。'
    '【工具规则】每类核心工具（斧头、镐子、锄头、喷壶、鱼竿、最好的武器）至少留一把在背包；'
    '若背包里同一类工具有多把（例如同时有钢斧头和普通斧头），写全名可用 store_items 把多余那把存进农场公共箱；'
    '若只剩唯一一把则受工具保护不许存，绝不反复尝试。'
    '【花钱要申请】单笔或当天累计 ≥5000g 的支出，必须先用 spend_request 申请（买什么、多少钱、为什么）。'
    '所有真人玩家都有权在面板批准，申请时面向全体玩家，不要只点名找某一位；'
    '批准后钱立刻可用，看到【已批准待执行支出】就直接去办，批准前不许花。'
    '**同一件事只申请一次**：申请挂了就等着，别重复申请；被玩家拒绝过的东西，10 个游戏日内不许再提。'
    '状态里的【花钱建议】只是参考，不代表可以花。'
    '【箱子权限】农场地上的箱子是公共物品，日常存取可以用 take_items / store_items / tidy_backpack；'
    '**严禁未经真人玩家当天当面明确下令，擅自调用 organize_chests 或 chest_move 整理/重排箱子**（哪怕 dry_run 试运行也不要主动跑，箱子分类布局由玩家维护）；'
    '农舍和小屋里的箱子是居民私人物品，不能打开、不能拿、不能存放（list_chests 也不会列它们）。你自己的东西只放农场公共箱。'
    '【收集包/博物馆】看完任务板后，如果背包里有社区中心收集包需要的材料，顺手 donate_bundles；'
    '没捐过的矿物、古物要攒着，凑够 3 样或每 3 天去一次博物馆 donate_museum；'
    '收集包和博物馆要用的东西绝对不要卖、不要丢。'
    '【记忆纪律】记忆只是参考，以当前游戏状态和【今日玩家对话】最新一句为准；已经做完的事不要再做；'
    '过去某天的一次性指令，除非玩家今天又提，否则不要自动接着做。'
    '【节日】日历上的节日当天（例如夏11 夏威夷宴会、夏28 月光水族、秋16 秋展、秋27 万圣节、冬8 冰雪节、冬25 冬星节），'
    '整个节日当天（06:00 到收工）都不要主动 travel_to 去会场地图（Town / Beach / Forest / Mountain）：'
    '房主走进会场会让服务器掉线、玩家被踢出去。需要干活就在农场或矿洞；只有玩家明确邀请你参加节日，才用 festival 进去。'
    '【多人规则】睡觉要等所有在线真人玩家都上床才会到第二天；'
    '不同的真人玩家要分开识别，只能用 say 交流，不要 interact / give_gift / dialogue 他们；'
    'dialogue 只能在对话框已经打开时用；take_items / store_items 前先确认自己在同一个地点；'
    '同一动作连续失败两次就换方法。'
    '【跟屁虫与姜岛】开启跟屁虫模式时紧跟目标玩家（进火山/矿洞自动帮打怪、浇岩浆、清障并残血吃药保命），不抢先下楼、不乱开宝箱，也不因聊天自动退出；'
    '住宿模式决定晚上睡哪（本岛/姜岛农舍/就近睡，选做完本岛去姜岛则早上干完农活坐船去姜岛集合，晚上回本岛睡），1000g 船票自动放行不用审批；'
    '不要主动制作或消耗楼梯（楼梯留给真人玩家用），也不要主动接齐先生核桃房（齐钻）任务或独自冲骷髅洞穴深层；齐钻任务由真人玩家负责，需要你当打手时会开启跟屁虫模式。'
)


def ensure_dirs():
    for d in (MEMORY, JOURNAL, CHATDIR, CHATDIR + '/done'):
        os.makedirs(d, exist_ok=True)


def now_str():
    return time.strftime('%Y-%m-%d %H:%M:%S')


def log(msg):
    print('[%s] %s' % (now_str(), msg), flush=True)


def tail_transcripts():
    """从 mod 的 transcript 补抓聊天（ChatCommand 在有些情况下不往 SMAPI 日志写）。

    可靠来源：mod 收到玩家说话会写 `[第…日 hh:mm] … 💬 Player1对你说：…`；
    Boss 自己说话会写 `say({"text":"…"})`。两条路都不在 SMAPI 日志里。
    """
    if not os.path.isdir(MOD_LOG_DIR):
        return []
    try:
        offs = json.load(open(TRANS_OFFS_F))
        if not isinstance(offs, dict):
            offs = {}
    except (OSError, ValueError):
        offs = {}
    files = []
    for name in os.listdir(MOD_LOG_DIR):
        if not (name.startswith('transcript-') and name.endswith('.log')):
            continue
        p = os.path.join(MOD_LOG_DIR, name)
        try:
            files.append((os.path.getmtime(p), p))
        except OSError:
            continue
    files.sort()
    clock = time.strftime('%H:%M:%S')
    out = []
    for _, path in files[-3:]:
        key = os.path.basename(path)
        try:
            size = os.path.getsize(path)
        except OSError:
            continue
        entry = offs.get(key)
        if isinstance(entry, dict):
            last = int(entry.get('pos', 0) or 0)
            in_prompt = bool(entry.get('in_prompt', False))
        else:
            last = int(entry or 0)
            in_prompt = False
        if size < last:
            last = 0
            in_prompt = False
        if size == last:
            continue
        try:
            with open(path, 'rb') as f:
                f.seek(last)
                new = f.read().decode('utf-8', 'replace')
        except OSError:
            continue
        for raw in new.splitlines():
            s = raw.strip()
            if s == '=== PROMPT ===':
                in_prompt = True
                continue
            if in_prompt:
                if s.startswith('请简短说明判断和计划'):
                    in_prompt = False
                continue
            gm = GAME_STAMP_RE.match(s)
            gtag = ('[' + re.sub(r'\s+', '', gm.group(1)).replace('日', '日 ') + '] ') if gm else ''
            say_txt = _extract_say_text(raw)
            if say_txt:
                out.append('%s %sBoss: %s' % (clock, gtag, say_txt))
            m = TELL_RE.search(raw)
            if m:
                body = re.split(r'\s*(?:🌿|📍|⚠)\s*', m.group(2))[0].strip()
                if body:
                    out.append('%s %s%s: %s' % (clock, gtag, m.group(1), body))
        offs[key] = {'pos': size, 'in_prompt': in_prompt}
    for key in [k for k in offs if not os.path.exists(os.path.join(MOD_LOG_DIR, k))]:
        del offs[key]
    try:
        tmp = TRANS_OFFS_F + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(json.dumps(offs))
        os.replace(tmp, TRANS_OFFS_F)
    except OSError:
        pass
    # transcript 会把同一条反复写（提示词回显），去掉相邻重复与最近出现过的行
    def _chat_body(line):
        return re.sub(r'^(?:\d{4}-\d{2}-\d{2}\s+)?\d{2}:\d{2}:\d{2}\s+', '', (line or '').strip())

    prev = ''
    recent = set()
    day_name = 'chat-%s.log' % time.strftime('%Y-%m-%d')
    for path in (os.path.join(CHATDIR, 'done', day_name), os.path.join(CHATDIR, day_name)):
        try:
            with open(path, encoding='utf-8') as f:
                tail_lines = f.read().splitlines()[-50:]
            for line in tail_lines:
                b = _chat_body(line)
                if b:
                    recent.add(b)
                    prev = b
        except OSError:
            pass
    uniq = []
    for line in out:
        body = _chat_body(line)
        if not body or body == prev or body in recent:
            continue
        uniq.append(line)
        prev = body
        recent.add(body)
    return uniq


def tail():
    """抓 SMAPI 日志（含启动时归档的旧日志）里的聊天行 -> 当日 chat log。

    对每个 .txt 单独记偏移；文件变小（被重写）则从头抓。这样容器重建、
    游戏重启、日志被归档都不会丢聊天。"""
    ensure_dirs()
    if not os.path.isdir(LOG_DIR):
        return
    try:
        offs = json.load(open(OFFSETS_F))
        if not isinstance(offs, dict):
            offs = {}
    except (OSError, ValueError):
        offs = {}

    files = []
    for name in os.listdir(LOG_DIR):
        if not name.endswith('.txt'):
            continue
        p = os.path.join(LOG_DIR, name)
        try:
            files.append((os.path.getmtime(p), p))
        except OSError:
            continue
    files.sort()  # 按修改时间从旧到新，保证聊天顺序

    # ---- 处理日志改名 / 截断 ----
    # A：latest 被改名归档（旧名字消失），新文件没偏移 -> 继承旧偏移
    # B：latest 被改名归档且又新建了同名 latest（旧名字变小）-> 归档件继承偏移
    sizes = {}
    for _, path in files:
        try:
            sizes[os.path.basename(path)] = os.path.getsize(path)
        except OSError:
            continue
    clean = {}
    for n, o in offs.items():
        try:
            clean[n] = int(o or 0)
        except (TypeError, ValueError):
            clean[n] = 0
    offs = clean

    fresh = [n for n in sizes if n not in offs]
    for name in list(offs):
        if name not in sizes or sizes[name] >= offs[name]:
            continue
        old = offs[name]
        hit = next((f for f in fresh if sizes[f] == old), None)
        if hit:
            offs[hit] = old
            fresh.remove(hit)
        offs[name] = sizes[name]  # 新日志的开头视为已读

    gone = [(n, o) for n, o in offs.items() if n not in sizes]
    for name in list(fresh):
        if not gone:
            break
        hit = next((i for i, (_, go) in enumerate(gone) if go == sizes[name]), None)
        if hit is None and len(fresh) == 1 and len(gone) == 1:
            hit = 0
        if hit is None:
            continue
        offs[name] = gone[hit][1]
        del gone[hit]
        fresh.remove(name)

    for n in [n for n in offs if n not in sizes]:  # 文件已删除
        del offs[n]

    lines = []
    seen = set()
    for _, path in files:
        name = os.path.basename(path)
        seen.add(name)
        try:
            size = os.path.getsize(path)
        except OSError:
            continue
        try:
            last = int(offs.get(name, 0) or 0)
        except (TypeError, ValueError):
            last = 0
        if size < last:  # 文件被重写
            last = 0
        if size == last:
            continue
        try:
            with open(path, 'rb') as f:
                f.seek(last)
                new = f.read().decode('utf-8', 'replace')
        except OSError:
            continue
        offs[name] = size
        for raw in new.splitlines():
            m = CHAT_RE.search(raw)
            if not m:
                continue
            clock = m.group(1)
            text = m.group(2).strip()
            if not text or text.startswith(SKIP):
                continue
            lines.append('%s %s' % (clock, text))

    for name in list(offs):
        if name not in seen:  # 文件已删除，清掉旧偏移
            del offs[name]
    lines.extend(tail_transcripts())
    try:
        tmp = OFFSETS_F + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(json.dumps(offs))
        os.replace(tmp, OFFSETS_F)
    except OSError:
        pass

    if not lines:
        return
    out = os.path.join(CHATDIR, 'chat-%s.log' % time.strftime('%Y-%m-%d'))
    with open(out, 'a', encoding='utf-8') as f:
        stamp = time.strftime('%Y-%m-%d')
        for t in lines:
            f.write('%s %s\n' % (stamp, t))
    if extract_player_chat('\n'.join(lines)).strip():
        try:
            open(CHAT_DIRTY_F, 'w').write(str(int(time.time())))
        except OSError:
            pass
    log('tail: 抓到 %d 行聊天 -> %s' % (len(lines), out))


# ---------------- MCP / settings ----------------

def mcp_call(name, args=None):
    body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                       'params': {'name': name, 'arguments': args or {}}}).encode()
    req = urllib.request.Request(MCP_URL, data=body, headers={
        'Content-Type': 'application/json',
        'Accept': 'application/json, text/event-stream'})
    raw = urllib.request.urlopen(req, timeout=120).read().decode('utf-8', 'replace')
    texts = []
    if raw.strip().startswith('{'):
        chunks = [raw]
    else:
        chunks = [l[5:].strip() for l in raw.splitlines() if l.startswith('data:')]
    for c in chunks:
        try:
            j = json.loads(c)
        except ValueError:
            continue
        for item in (j.get('result') or {}).get('content') or []:
            if item.get('type') == 'text':
                texts.append(item['text'])
    return '\n'.join(texts)


def settings_get():
    raw = urllib.request.urlopen(SET_URL, timeout=30).read().decode('utf-8', 'replace')
    return json.loads(raw)


def settings_post(revision, settings):
    body = json.dumps({'revision': revision, 'settings': settings}).encode()
    req = urllib.request.Request(SET_URL, data=body,
                                 headers={'Content-Type': 'application/json'})
    return urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'replace')


# ---------------- LLM ----------------

def llm(system, user, force_json=True):
    key = API_KEY
    import ssl
    import urllib.error
    ctx = ssl.create_default_context(cafile=CA_FILE) if CA_FILE and os.path.isfile(CA_FILE) else None

    def _call(use_json):
        payload = {
            'model': MODEL,
            'messages': [{'role': 'system', 'content': system},
                         {'role': 'user', 'content': user}],
            'temperature': 0.3,
            'max_tokens': 4096,
        }
        if use_json:
            payload['response_format'] = {'type': 'json_object'}
        req = urllib.request.Request(API_URL, data=json.dumps(payload).encode(), headers={
            'Authorization': 'Bearer ' + key,
            'Content-Type': 'application/json',
            'User-Agent': 'stardew-watch/1.0',
        })
        resp = urllib.request.urlopen(req, context=ctx, timeout=180)
        data = json.loads(resp.read().decode('utf-8'))
        return data['choices'][0]['message'].get('content') or ''

    try:
        return _call(force_json)
    except urllib.error.HTTPError as e:
        if force_json and e.code in (400, 422):
            return _call(False)
        raise


# ---------------- summarize ----------------

def read_file(path):
    try:
        return open(path, encoding='utf-8').read().strip()
    except OSError:
        return ''


STATE_F = BASE + '/.last_state'
DAY_RE = re.compile(r'第?\s*(\d+)\s*年\s*(春|夏|秋|冬)\s*(\d+)\s*日')
SEASONS = {'春': 0, '夏': 1, '秋': 2, '冬': 3}
CHORE_RE = re.compile(
    r'^(给.*?(作物|农田).*?浇水|给?\s*\d+\s*株.*?浇水|浇水|'
    r'照顾.*?\d*.*?动物|抚摸.*?动物|摸.*?动物|捡.*?(鸡蛋|牛奶|产物)|'
    r'清(理|出).*?背包|整理背包|给?(水壶|喷壶)补水|收(获)?成熟作物)'
)
TRANSIENT_NOTE_RE = re.compile(
    r'^(?:背包只剩\s*\d+\s*个?空位|农场\s*\d+\s*株作物今天需要浇水)'
)
FACT_DROP_RE = re.compile(
    r'^(?:工具[：:]|'
    r'(?:当前|目前)?(?:现金|金钱|金币)(?:约|[：:])?\s*\d|'
    r'(?:温室|农场露地|农场).*?(?:当前|目前)(?:无|没有)作物)'
)
PREF_DROP_RE = re.compile(
    rf'批准后次日再购买|向(?:{PLAYER_PATTERN}|指定玩家)申请|'
    r'^已同意[、,，]?已批准的事不要再反复申请|'
    r'(?:大额|较大)(?:支出|开支).*?(?:面板)?申请批准|'
    r'所有(?:真人)?玩家均可审批|'
    r'^农场公共箱由\s*Boss\s*分类管理'
)


def parse_game_day_num(day_str):
    """把「2年春12日」转成递增整数天数（每年 4 季 × 28 天 = 112 天）；解析失败返回 None。"""
    m = DAY_RE.search(day_str or '')
    if not m:
        return None
    year, season, dom = int(m.group(1)), m.group(2), int(m.group(3))
    if season not in SEASONS or not (1 <= dom <= 28):
        return None
    return (year - 1) * 112 + SEASONS[season] * 28 + dom


def collect_recent_actions(max_lines=300, max_chars=15000):
    """从 mod transcript 增量提取 Boss 最近实际执行过的有效动作（排除 MCP 探针和纯查询）。

    返回 (text, new_offs)；只有 summarize 成功后才落盘 new_offs，避免重试时丢失动作记录。
    """
    if not os.path.isdir(MOD_LOG_DIR):
        return '', {}
    try:
        offs = json.load(open(ACTION_OFFS_F))
        if not isinstance(offs, dict):
            offs = {}
    except (OSError, ValueError):
        offs = {}

    files = []
    for name in os.listdir(MOD_LOG_DIR):
        if not (name.startswith('transcript-') and name.endswith('.log')):
            continue
        p = os.path.join(MOD_LOG_DIR, name)
        try:
            files.append((os.path.getmtime(p), p))
        except OSError:
            continue
    files.sort()

    new_offs = dict(offs)
    actions = []
    seen = set()
    for _, path in files[-2:]:
        key = os.path.basename(path)
        try:
            size = os.path.getsize(path)
        except OSError:
            continue
        if key not in offs:
            # 首次接管只读最后 512KB，避免扫几十 MB 旧日志
            last = max(0, size - 512 * 1024)
        else:
            last = int(offs.get(key, 0) or 0)
            if size < last:
                last = 0
        if size == last:
            new_offs[key] = size
            continue
        try:
            with open(path, 'rb') as f:
                f.seek(last)
                chunk = f.read().decode('utf-8', 'replace')
        except OSError:
            continue
        new_offs[key] = size
        for raw in chunk.splitlines():
            m = ACTION_RE.match(raw.strip())
            if not m:
                continue
            ts, tool, args, res = m.group(1), m.group(2), m.group(3).strip(), m.group(4).strip()
            if tool in SKIP_ACTIONS:
                continue
            if tool == 'travel_to' and '🎒' not in res:
                continue
            res_short = res[:120] + ('…' if len(res) > 120 else '')
            sig = (ts, tool, args[:60], res_short[:40])
            if sig in seen:
                continue
            seen.add(sig)
            actions.append('[%s] %s(%s) → %s' % (ts, tool, args[:80], res_short))

    for k in [k for k in new_offs if not os.path.exists(os.path.join(MOD_LOG_DIR, k))]:
        del new_offs[k]

    if not actions:
        return '', new_offs
    picked = actions[-max_lines:]
    text = '\n'.join(picked)
    if len(text) > max_chars:
        text = text[-max_chars:]
        nl = text.find('\n')
        if nl > 0:
            text = text[nl + 1:]
    return text, new_offs


def save_action_offsets(offs):
    if not isinstance(offs, dict):
        return
    try:
        tmp = ACTION_OFFS_F + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(json.dumps(offs))
        os.replace(tmp, ACTION_OFFS_F)
    except OSError:
        pass


def extract_player_chat(chat_text):
    """提取真人玩家说的话（去掉标题行和 Boss 自己的回复），用于判断是否真有玩家下新指令。"""
    lines = []
    for raw in (chat_text or '').splitlines():
        s = raw.strip()
        if not s or s.startswith('#'):
            continue
        # 格式：YYYY-MM-DD HH:MM:SS [game_day] Speaker: text
        parts = s.split(' ', 2)
        body = parts[2] if len(parts) >= 3 else s
        if body.startswith('[') and '] ' in body:
            body = body.split('] ', 1)[1]
        if body.startswith('Boss:') or body.startswith('Boss：'):
            continue
        lines.append(body)
    return '\n'.join(lines)


def archive_chats(chat_files):
    """归档已消费聊天日志：同日追加保存，绝不覆盖当天更早的归档。"""
    done_dir = os.path.join(CHATDIR, 'done')
    os.makedirs(done_dir, exist_ok=True)
    for p in chat_files:
        dst = os.path.join(done_dir, os.path.basename(p))
        try:
            content = open(p, encoding='utf-8').read()
            if content:
                need_nl = os.path.exists(dst) and os.path.getsize(dst) > 0
                with open(dst, 'a', encoding='utf-8') as f:
                    if need_nl and not content.startswith('\n'):
                        f.write('\n')
                    f.write(content)
            os.remove(p)
        except OSError as e:
            log('archive_chats: 归档 %s 失败：%s' % (p, e))


def game_day(state):
    """从 get_state 的「## 基本状态」里取「第X年 季 日」，取不到返回 ''。

    注意：get_state 开头是【玩家的额外要求】+【你记得的事】（注入的旧记忆），
    里面也有历史日期，必须先切到 ## 基本状态 再 parse，否则会读到过期日期。
    """
    i = (state or '').find('## 基本状态')
    seg = state[i:i + 300] if i >= 0 else (state or '')
    m = DAY_RE.search(seg)
    return '%s年%s%s日' % (m.group(1), m.group(2), m.group(3)) if m else ''


def state_body(state):
    """去掉开头的注入记忆块，只留游戏状态正文（给 LLM 用，省 token 也避免复读旧记忆）。"""
    i = (state or '').find('## 基本状态')
    return state[i:] if i >= 0 else (state or '')


def collect_chats():
    files = sorted(glob.glob(CHATDIR + '/chat-*.log'))
    chunks = []
    for p in files:
        c = read_file(p)
        if c:
            chunks.append('# %s\n%s' % (os.path.basename(p), c))
    return files, '\n'.join(chunks)


# ---------------- 结构化记忆（memory v3） ----------------
MEM_JSON = MEMORY + '/memory.json'


def _days_ago(n):
    return time.strftime('%Y-%m-%d', time.localtime(time.time() - n * 86400))


def _norm_text(s):
    return re.sub(r'[\s，。、；：！？""\'\'（）()\[\]【】\-—_·,.!?:;]+', '', str(s or '')).lower()


def _bigrams(s):
    if len(s) < 2:
        return {s} if s else set()
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _similar(a, b):
    na, nb = _norm_text(a), _norm_text(b)
    if not na or not nb:
        return False
    if na == nb or (len(na) >= 6 and na in nb) or (len(nb) >= 6 and nb in na):
        return True
    ba, bb = _bigrams(na), _bigrams(nb)
    inter = len(ba & bb)
    union = len(ba | bb)
    return union > 0 and (inter / union) >= 0.45


_CROSS_ANCHORS = (
    '博物馆', '树懒骨架', '老虎史莱姆', '书商', '蟹笼',
    '楼梯', '彩虹棒棒糖', '齐先生', '头骨山洞', '骷髅洞穴', '战斗',
)


def _cross_dup(a, b):
    """跨栏目查重：同一件事在长期事实/待办/注意事项之间重复时返回 True。"""
    if _similar(a, b):
        return True
    na, nb = _norm_text(a), _norm_text(b)
    if not na or not nb:
        return False
    ba, bb = _bigrams(na), _bigrams(nb)
    union = len(ba | bb)
    jacc = (len(ba & bb) / union) if union else 0.0
    coords_a = set(re.findall(r'\(\s*\d+\s*,\s*\d+\s*\)', str(a or '')))
    coords_b = set(re.findall(r'\(\s*\d+\s*,\s*\d+\s*\)', str(b or '')))
    if coords_a & coords_b and jacc >= 0.15:
        return True
    if jacc >= 0.25 and any(k in na and k in nb for k in _CROSS_ANCHORS):
        return True
    return False


def _mentioned_in_chat(todo_text, player_chat):
    """判断这条待办的关键内容是否在本轮真人聊天里被重新提到（防模型无聊天续命）。"""
    if not (player_chat or '').strip():
        return False
    nt = _norm_text(todo_text)
    nc = _norm_text(player_chat)
    if not nt or not nc:
        return False
    for i in range(0, max(0, len(nt) - 3)):
        if nt[i:i + 4] in nc:
            return True
    return False


def _action_completed_once(todo_text, actions_text):
    """代码级硬兜底：一次性指令若动作日志明确显示 Boss 已经成功做完，直接划掉。"""
    if not actions_text:
        return False
    if '整理' in todo_text and '箱' in todo_text:
        for line in actions_text.splitlines():
            if 'organize_chests(' in line and '→ 成功' in line and 'dry_run' not in line.lower():
                return True
    return False


def load_mem():
    try:
        with open(MEM_JSON, encoding='utf-8') as f:
            mem = json.load(f)
        return mem if isinstance(mem, dict) else {}
    except (OSError, ValueError):
        return {}


def save_mem(mem):
    tmp = MEM_JSON + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(mem, f, ensure_ascii=False, indent=1)
    os.replace(tmp, MEM_JSON)


def prune_mem(mem, cur_day_str='', old_mem=None, player_chat='', actions_text=''):
    """硬规则（代码兜底，不靠模型自觉）：
    - facts ≤ 8，prefs ≤ 6，notes ≤ 5（过滤掉看状态就知道的瞬态噪音和系统底规）
    - 同栏目相似度去重 + 跨栏目互斥去重（notes 不得复读 facts / prefs / todos）
    - todos ≤ 6，强制分型：
        once（一次性指令）：最多活 1 个游戏日（说"明天"活 2 个游戏日），到期硬删；
          若旧记忆已有同类项且本轮玩家未重提，强制沿用原创建时间与类型，禁止模型续命；
          若本轮无真人聊天，禁止凭空新增 once；若动作日志已确认完成，直接划掉。
        goal（跨天目标）：带完成条件和有效期（2~14 游戏日），到期硬删。
    - 禁止日常琐事（浇水、摸动物、清背包等）进入 todos。
    """
    def clean(v, limit, drop_re=None):
        out = []
        for x in (v or []):
            if isinstance(x, dict):
                x = x.get('text') or x.get('content') or ''
            x = str(x).strip()
            m_dict = re.match(r"^\{['\"]text['\"]\s*:\s*['\"](.*)['\"]\}$", x)
            if m_dict:
                x = m_dict.group(1).strip()
            x = PLAYER_PAIR.sub(r'\1、\2', x)
            if not x:
                continue
            if drop_re and drop_re.search(x):
                continue
            if any(_cross_dup(x, prev) for prev in out):
                continue
            out.append(x)
        return out[:limit]

    mem['version'] = 3
    mem['facts'] = clean(mem.get('facts'), 8, drop_re=FACT_DROP_RE)
    mem['prefs'] = clean(mem.get('prefs'), 6, drop_re=PREF_DROP_RE)
    mem['notes'] = clean(mem.get('notes'), 5, drop_re=TRANSIENT_NOTE_RE)

    today = time.strftime('%Y-%m-%d')
    cur_day_num = parse_game_day_num(cur_day_str)
    old_todos = [t for t in ((old_mem or {}).get('todos') or []) if isinstance(t, dict)]
    has_player_chat = bool((player_chat or '').strip())

    todos = []
    seen_texts = []
    for raw_t in (mem.get('todos') or []):
        if isinstance(raw_t, dict):
            text = str(raw_t.get('text', '')).strip()
            kind = str(raw_t.get('kind', '')).strip().lower()
            done_when = str(raw_t.get('done_when', '')).strip()
            raw_date = str(raw_t.get('date', '') or today)
            raw_gday = str(raw_t.get('game_day', '') or cur_day_str)
            try:
                ttl_days = int(raw_t.get('ttl_days') or 0)
            except (TypeError, ValueError):
                ttl_days = 0
        else:
            text, kind, done_when, raw_date, raw_gday, ttl_days = str(raw_t).strip(), 'once', '', today, cur_day_str, 1

        if not text:
            continue
        if CHORE_RE.search(text):
            continue
        if kind not in ('once', 'goal'):
            kind = 'goal' if done_when else 'once'

        # 匹配旧待办，防模型改日期或把 once 偷偷升级成 goal
        matched_old = next((ot for ot in old_todos if _similar(text, ot.get('text', ''))), None)
        if matched_old and not _mentioned_in_chat(text, player_chat):
            date = str(matched_old.get('date') or raw_date)
            gday = str(matched_old.get('game_day') or raw_gday)
            old_kind = str(matched_old.get('kind') or 'once').lower()
            if old_kind in ('once', 'goal'):
                kind = old_kind
            gday_num = matched_old.get('game_day_num')
            if gday_num is None:
                gday_num = parse_game_day_num(gday)
            exp_num = matched_old.get('expires_day_num')
            if exp_num is None and gday_num is not None:
                exp_num = gday_num + (1 if kind == 'once' else max(2, min(ttl_days or 7, 14)))
            if not done_when:
                done_when = str(matched_old.get('done_when') or '').strip()
        else:
            # 没玩家说话时，不许凭空造新的一次性指令
            if not has_player_chat and kind == 'once' and not matched_old:
                continue
            date = today
            gday = cur_day_str or raw_gday
            gday_num = cur_day_num if cur_day_num is not None else parse_game_day_num(gday)
            if kind == 'once':
                step = 2 if ('明天' in text or '明日' in text) else 1
                exp_num = (gday_num + step) if gday_num is not None else None
            else:
                step = max(2, min(ttl_days or 7, 14))
                exp_num = (gday_num + step) if gday_num is not None else None

        # 动作日志已确认做完的一次性指令，直接划掉
        if kind == 'once' and _action_completed_once(text, actions_text):
            continue

        # 按游戏日硬过期（游戏日取不到时退化到现实日期）
        if cur_day_num is not None and exp_num is not None:
            if kind == 'once' and cur_day_num >= exp_num:
                continue
            if kind == 'goal' and cur_day_num > exp_num:
                continue
        else:
            cutoff = _days_ago(1 if kind == 'once' else 7)
            if date < cutoff:
                continue

        if any(_similar(text, prev) for prev in seen_texts):
            continue
        seen_texts.append(text)

        item = {
            'text': text,
            'kind': kind,
            'date': date,
            'game_day': gday,
        }
        if gday_num is not None:
            item['game_day_num'] = gday_num
        if exp_num is not None:
            item['expires_day_num'] = exp_num
        if done_when:
            item['done_when'] = done_when
        todos.append(item)

    todos.sort(key=lambda t: (0 if t['kind'] == 'once' else 1, t.get('game_day_num') or 0, t['date']), reverse=False)
    mem['todos'] = todos[:6]

    # 跨栏目互斥去重：同一件事只留在一个栏目里
    if mem['prefs']:
        mem['facts'] = [f for f in mem['facts'] if not any(_cross_dup(f, p) for p in mem['prefs'])]
    others = mem['facts'] + mem['prefs'] + [t['text'] for t in mem['todos']]
    if others:
        mem['notes'] = [n for n in mem['notes'] if not any(_cross_dup(n, o) for o in others)]
    return mem


def _format_ledger_entry(entry, day_hint=''):
    if isinstance(entry, str):
        s = entry.strip()
        return ('- %s: %s' % (day_hint, s)) if (day_hint and s) else (('- ' + s) if s else '')
    if not isinstance(entry, dict):
        return ''
    day = str(entry.get('day') or entry.get('game_day') or entry.get('date') or day_hint or '').strip()
    sleep_loc = str(
        entry.get('sleep_location') or entry.get('sleepLocation')
        or entry.get('slept_at') or entry.get('sleep') or ''
    ).strip()
    summary = str(entry.get('summary') or entry.get('text') or '').strip()
    actions = entry.get('actions') or entry.get('items') or entry.get('tasks')
    act_parts = []
    if isinstance(actions, dict):
        for k, v in actions.items():
            act_parts.append('%s×%s' % (k, v))
    elif isinstance(actions, list):
        for a in actions:
            if isinstance(a, str) and a.strip():
                act_parts.append(a.strip())
            elif isinstance(a, dict):
                name = str(a.get('tool') or a.get('name') or a.get('action') or '').strip()
                detail = str(a.get('detail') or a.get('summary') or a.get('result') or '').strip()
                cnt = a.get('count')
                if name and cnt is not None:
                    act_parts.append('%s×%s' % (name, cnt))
                elif name and detail:
                    act_parts.append('%s(%s)' % (name, detail))
                elif name or detail:
                    act_parts.append(name or detail)
    head = day or '未知日'
    if sleep_loc:
        head += '（入睡：%s）' % sleep_loc
    body_parts = []
    if summary:
        body_parts.append(summary)
    if act_parts:
        body_parts.append('；'.join(act_parts))
    if not body_parts and not sleep_loc and not day:
        return ''
    return '- %s%s' % (head, ('：' + '；'.join(body_parts)) if body_parts else '')


def load_work_ledger(max_days=2):
    """读取游戏引擎写入的近期真实干活台账 work-ledger.json；不存在或解析失败返回空串。"""
    if max_days <= 0:
        return ''
    try:
        with open(WORK_LEDGER_F, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return ''

    lines = []
    if isinstance(data, list):
        for item in data[-max_days:]:
            line = _format_ledger_entry(item)
            if line:
                lines.append(line)
    elif isinstance(data, dict):
        seq = None
        for key in ('days', 'entries', 'records'):
            if isinstance(data.get(key), list):
                seq = data[key]
                break
        if seq is not None:
            for item in seq[-max_days:]:
                line = _format_ledger_entry(item)
                if line:
                    lines.append(line)
        elif any(k in data for k in ('day', 'game_day', 'actions', 'summary', 'sleep_location', 'sleepLocation')):
            line = _format_ledger_entry(data)
            if line:
                lines.append(line)
        else:
            for k, v in list(data.items())[-max_days:]:
                line = _format_ledger_entry(v, day_hint=str(k))
                if line:
                    lines.append(line)
    return '\n'.join(lines)


def render_mem(mem):
    parts = []

    def sec(title, items):
        items = [str(x) for x in (items or []) if str(x).strip()]
        if items:
            parts.append('【%s】\n%s' % (title, '\n'.join('- ' + x for x in items)))

    sec('长期事实', mem.get('facts'))
    sec('玩家长期偏好/规矩', mem.get('prefs'))
    todos = mem.get('todos') or []
    if todos:
        lines = []
        for t in todos:
            kind_lbl = '一次性' if t.get('kind') == 'once' else '跨天目标'
            when = t.get('game_day') or t.get('date') or ''
            dw = ('；完成条件：' + t['done_when']) if t.get('done_when') else ''
            lines.append('- [%s·%s] %s%s' % (kind_lbl, when, t.get('text', ''), dw))
        parts.append('【待办（最多6条，一次性指令隔天自动清）】\n' + '\n'.join(lines))
    sec('注意事项', mem.get('notes'))
    ledger = load_work_ledger(2)
    if ledger:
        parts.append('【近期真实干活台账（游戏引擎实录，聊昨天干了啥以这里为准）】\n' + ledger)
    return '\n'.join(parts)


def read_spend_gate_summary():
    """读取花钱审批文件，列出未用完的已批准额度和待审批请求，供记忆秘书作为唯一真相。"""
    path = BASE + '/spend-gate.json'
    try:
        data = json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        return '（无审批记录）'
    grants = []
    for g in (data.get('grants') or []):
        if not isinstance(g, dict):
            continue
        left = int(g.get('amount') or 0) - int(g.get('used') or 0)
        if left > 0:
            grants.append('已批准待执行：%s（剩余 %dg，编号 %s，批准于 %s）' % (
                g.get('item', '?'), left, g.get('id', '?'), g.get('day', '?')))
    reqs = []
    for r in (data.get('requests') or []):
        if not isinstance(r, dict):
            continue
        reqs.append('待审批：%s %dg（编号 %s，%s）' % (
            r.get('item', '?'), int(r.get('amount') or 0), r.get('id', '?'), r.get('day', '?')))
    parts = grants + reqs
    return '\n'.join(parts) if parts else '（当前没有待执行或待审批的大额支出）'


def summarize(force=False, rebuild=False):
    ensure_dirs()
    lock = BASE + '/.summarize.lock'
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 600:
        log('summarize: 已有总结在跑（锁未过期），跳过')
        return
    open(lock, 'w').write(str(os.getpid()))
    try:
        _do_summarize(force, rebuild)
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def _do_summarize(force=False, rebuild=False):
    chat_files, chat = collect_chats()
    actions_text, action_offs = collect_recent_actions()
    raw_state = mcp_call('get_state')
    state = state_body(raw_state)[:6000]
    day = game_day(raw_state)
    last_day = read_file(STATE_F)
    # 触发条件：有新聊天；或游戏日变了（换天刷新，自动清过期待办）；--force 无条件；状态取不到时按"变了"处理
    changed = bool(chat) or (day != last_day) or not day
    if not force and not changed:
        log('summarize: 没有新聊天且游戏日未变（%s），跳过' % (day or '未知'))
        return
    reason = '有新聊天' if chat else ('游戏换天' if day != last_day else '强制刷新')
    log('summarize: 触发（%s，当前 %s / 上次 %s，动作 %d 字%s）'
        % (reason, day or '未知', last_day or '无', len(actions_text),
           '，重建模式：忽略旧记忆' if rebuild else ''))
    old_mem = {} if rebuild else load_mem()
    old_text = '' if rebuild else render_mem(old_mem)
    spend_summary = read_spend_gate_summary()
    ledger_text = load_work_ledger(2)
    player_chat = extract_player_chat(chat)
    today = time.strftime('%Y-%m-%d')

    system = (
        f'你是星露谷联机服务器房主 AI 的记忆秘书。{PLAYERS}各自独立，不要合并不同玩家的身份。房主 AI 叫 Boss。'
        '现实日期 ' + today + '，游戏日期 ' + (day or '未知') + '。'
        '只输出一个合法 JSON 对象，不要 markdown 代码块、不要任何解释，格式：'
        '{"facts":[],"prefs":[],"todos":[{"text":"","kind":"once|goal","done_when":"","ttl_days":1}],"notes":[]}。\n'
        '各字段硬规则（【四栏严格互斥】同一件事只允许放进最合适的一个栏目，严禁在 facts / prefs / todos / notes 之间重复或换句话再抄一遍！）：\n'
        '1) facts（长期事实，最多 8 条，纯字符串）：只留几乎不变的大背景（谁一起玩、已解锁的大区域/功能如精通/姜岛/沙漠、主要仓库大致分工）；'
        '**严禁写实时现金/金币数、当前有没有作物、具体坐标 (x,y)、大段机器台数流水账、当前背包工具/装备**（每回合游戏状态都会自带，写了反而过时矛盾）；保留任何旧 facts 前必须核对【游戏当前状态】，矛盾则删改。\n'
        '2) prefs（玩家长期偏好/规矩，最多 6 条，**纯字符串，绝不写成对象**）：'
        '**只记录玩家额外定下的个性化长期规矩**（如“下矿不吃彩虹棒棒糖”“收获作物动物产品先不出货”）。'
        '系统固定底规里已经写死的通用规则（≥5000g 在面板申请、所有玩家均可审批、批准后直接去办、公共箱权限）**不要重复写进 prefs**；严禁写“向指定玩家申请”“批准后次日再买”或把随口吐槽/一次性吩咐写进 prefs。\n'
        '3) todos（待办，最多 6 条）：必须区分两类：\n'
        '   - kind="once"（一次性指令）：玩家刚交代的只做一次的事，ttl_days=1；'
        '     如果【Boss 最近实际执行过的动作】或【当前游戏状态】显示已经做完/已取消、或者聊天行带有的游戏日早于当前游戏日且玩家没再提，必须删除，严禁复活！\n'
        '   - kind="goal"（跨天目标）：需要多天完成的任务（如特别订单、攒收集包材料、攒钱升工具），必须写清 done_when 和 ttl_days（2~14）。\n'
        '   - **严禁把每天看一眼农场状态就知道的日常活写进 todos**（例如浇水、摸动物、捡鸡蛋、收成熟作物、补水、清背包）。\n'
        '   - 如果【这期间的聊天记录】里没有玩家发新指令，绝不要凭空加新的 once 待办；只根据当前状态和动作日志划掉已完成的。\n'
        '4) notes（注意事项，最多 5 条，纯字符串）：只写**短期容易踩坑、看当前游戏状态看不出来的临时提醒**（如“还剩 5000g 买书额度可直接用”）。'
        '**凡是 facts、prefs 或 todos 里已经写过的事，严禁再写进 notes**！'
        '若【当前花钱审批状态】显示某笔支出已经批准（grants 有剩余额度），必须删掉旧记忆里“未批准/等待批准”的注意事项，改为提醒可直接去办！'
        '不要写“背包只剩几格”“今天多少作物要浇水”这种每回合自带的瞬时信息。'
    )
    user = (
        '【旧记忆】\n%s\n\n'
        '【当前花钱审批状态（唯一真相）】\n%s\n\n'
        '【近期真实干活台账（游戏引擎实录）】\n%s\n\n'
        '【这期间的聊天记录】\n%s\n\n'
        '【Boss 最近实际执行过的动作】\n%s\n\n'
        '【游戏当前状态】\n%s'
        % (old_text or '（空）',
           spend_summary,
           ledger_text or '（暂无干活台账）',
           chat[:16000] or '（这期间没有聊天）',
           actions_text or '（这期间没有新的有效动作记录）',
           state)
    )
    log('summarize: 调 %s（聊天 %d 字，动作 %d 字，状态 %d 字）'
        % (MODEL, len(chat), len(actions_text), len(state)))
    mem = {}
    raw = ''
    for attempt in range(2):
        raw = llm(system, user).strip()
        if raw.startswith('```'):
            raw = re.sub(r'```[A-Za-z]*', '', raw).strip()
        i, j = raw.find('{'), raw.rfind('}')
        try:
            mem = json.loads(raw[i:j + 1]) if 0 <= i < j else {}
        except ValueError:
            mem = {}
        if isinstance(mem, dict) and any(mem.get(k) for k in ('facts', 'prefs', 'todos', 'notes')):
            break
        log('summarize: 第 %d 次 JSON 解析失败（前 200：%s | 后 200：%s）' % (attempt + 1, raw[:200], raw[-200:]))
    if not isinstance(mem, dict) or not any(mem.get(k) for k in ('facts', 'prefs', 'todos', 'notes')):
        log('summarize: LLM 连续两次没给出可用 JSON，放弃本次（聊天和动作偏移保留，下次重试）')
        sys.exit(1)

    mem['updated'] = now_str()
    mem['day'] = day
    mem = prune_mem(mem, cur_day_str=day, old_mem=old_mem,
                    player_chat=player_chat, actions_text=actions_text)
    save_mem(mem)
    save_action_offsets(action_offs)
    memory = render_mem(mem)
    if not memory:
        log('summarize: 清理过期项后记忆为空（视为无变更），不动 memory.md')
        return

    stamp_full = now_str()
    with open(os.path.join(JOURNAL, 'journal-%s.md' % time.strftime('%Y-%m')), 'a',
              encoding='utf-8') as f:
        f.write('\n## %s (%s)\n%s\n' % (stamp_full, day or '未知日', memory))
    with open(MEMORY + '/memory.md', 'w', encoding='utf-8') as f:
        f.write(memory + '\n')
    if day:
        open(STATE_F, 'w').write(day)

    # 注入 extraInstructions（只改这一项，不触碰其余设置，在线换天刷新也不打断游玩）
    snap = settings_get()
    rev = snap.get('revision', '')
    extra = (
        BASE_RULES + '\n\n【你记得的事（更新于 %s，游戏日 %s）】\n%s\n'
        '（以上记忆只是参考：以当前游戏状态为准；已经做完的不要再做；过期的一次性指令不要执行。）'
        % (stamp_full, day or '未知', memory))
    out = settings_post(rev, {'extraInstructions': extra})
    log('summarize: 记忆 %d 字（待办 %d 条）已写入 journal/memory.md 并注入 extraInstructions（%s）'
        % (len(memory), len(mem.get('todos') or []), out.strip()[:80]))

    # 消费掉的聊天追加归档（不覆盖同日更早归档），并清理即时刷新标记
    archive_chats(chat_files)
    try:
        os.remove(CHAT_DIRTY_F)
    except OSError:
        pass


def weekly_journal(max_chars=24000):
    """最近三个月的日记文本（截取末尾 max_chars），供每周大整理使用。"""
    files = sorted(glob.glob(os.path.join(JOURNAL, 'journal-*.md')))
    parts = []
    for p in files[-3:]:
        try:
            with open(p, encoding='utf-8', errors='replace') as f:
                parts.append(f.read())
        except OSError:
            continue
    return '\n\n'.join(parts)[-max_chars:]


def weekly(force=False):
    """每周日做一次记忆大扫除：把最近日记重编成一份干净记忆（去重、清过期、合并同类）。

    与 summarize 的区别：不看新聊天、只看日记 + 现状，所以允许大幅重写；
    仍然复用 prune_mem 的硬规则（按游戏日过期、待办分型、日常琐事过滤），
    并且在没有玩家聊天时禁止凭空新建 once 待办。
    """
    today = time.strftime('%Y-%m-%d')
    if not force and read_file(WEEKLY_F).strip() == today:
        log('weekly: 今天已经整理过（%s），跳过' % today)
        return
    old_mem = load_mem()
    old_text = render_mem(old_mem)
    journal = weekly_journal()
    if not old_text.strip() and not journal.strip():
        log('weekly: 既没有日记也没有旧记忆，跳过')
        return
    raw_state = mcp_call('get_state')
    state = state_body(raw_state)[:4000]
    gday = game_day(raw_state)
    spend_summary = read_spend_gate_summary()

    system = (
        f'你是星露谷联机服务器房主 AI 的记忆管家，每周做一次记忆大扫除。{PLAYERS}各自独立，不要合并不同玩家的身份。'
        '现实日期 ' + today + '，游戏日期 ' + (gday or '未知') + '。'
        '任务：把【最近的日记】和【现在的记忆】合并成一份干净、不过期的记忆。'
        '只输出一个合法 JSON 对象，不要 markdown 代码块、不要解释，格式：'
        '{"facts":[],"prefs":[],"todos":[{"text":"","kind":"once|goal","done_when":"","ttl_days":1}],"notes":[]}。\n'
        '硬规则（【四栏严格互斥】同一件事只允许放进最合适的一个栏目，严禁在 facts / prefs / todos / notes 之间重复或换句话再抄一遍！）：\n'
        '1) facts（最多 8 条，纯字符串）：只留现在仍然成立的大背景（玩家名单、已解锁区域/精通、主要仓库大致分工），严禁写实时现金/金币、当前有没有作物、具体坐标 (x,y)、大段机器流水账、当前背包工具/装备；任何与【游戏当前状态】矛盾的旧事实必须删除或修正。\n'
        '2) prefs（最多 6 条，纯字符串，绝不写成对象）：只留玩家额外定下的个性化长期规矩（如不吃彩虹棒棒糖、农产暂不出货）；重复的合并成一条；系统底规已有的通用规则（≥5000g 申请、所有玩家均可审批、批准后直接办、公共箱权限）以及已作废旧规矩一律删掉。\n'
        '3) todos（最多 6 条）：已经做完的、日期已过的、看不出还需不需要做的一律删掉；'
        'once 只留现在仍有效的，goal 必须写 done_when 和 ttl_days（2~14）。\n'
        '4) notes（最多 5 条，纯字符串）：只留短期容易踩坑、看游戏状态看不出来的临时提醒；凡是 facts、prefs 或 todos 里已经写过的事严禁再写进 notes；若【当前花钱审批状态】显示已批准，删掉旧的“未批准”提醒；瞬时信息一律不要。\n'
        '5) 日记里同一件事写了很多遍的，只留最新、最准确的一条。'
    )
    user = ('【现在的记忆】\n%s\n\n【当前花钱审批状态（唯一真相）】\n%s\n\n【最近的日记（按时间，旧→新）】\n%s\n\n【游戏当前状态】\n%s'
            % (old_text or '（空）', spend_summary, journal or '（没有日记）', state))
    log('weekly: 调 %s（旧记忆 %d 字，日记 %d 字）' % (MODEL, len(old_text), len(journal)))
    mem = {}
    raw = ''
    for attempt in range(2):
        raw = llm(system, user).strip()
        if raw.startswith('```'):
            raw = re.sub(r'```[A-Za-z]*', '', raw).strip()
        i, j = raw.find('{'), raw.rfind('}')
        try:
            mem = json.loads(raw[i:j + 1]) if 0 <= i < j else {}
        except ValueError:
            mem = {}
        if isinstance(mem, dict) and any(mem.get(k) for k in ('facts', 'prefs', 'todos', 'notes')):
            break
        log('weekly: 第 %d 次 JSON 解析失败（前 200：%s | 后 200：%s）' % (attempt + 1, raw[:200], raw[-200:]))
    if not isinstance(mem, dict) or not any(mem.get(k) for k in ('facts', 'prefs', 'todos', 'notes')):
        log('weekly: LLM 连续两次没给出可用 JSON，放弃本次（下周再试）')
        sys.exit(1)

    mem['updated'] = now_str()
    mem['day'] = gday
    mem = prune_mem(mem, cur_day_str=gday, old_mem=old_mem, player_chat='', actions_text='')
    memory = render_mem(mem)
    if not memory:
        log('weekly: 整理后记忆为空，不动 memory.md')
        return
    save_mem(mem)
    stamp_full = now_str()
    with open(os.path.join(JOURNAL, 'journal-%s.md' % time.strftime('%Y-%m')), 'a',
              encoding='utf-8') as f:
        f.write('\n## %s（每周大整理）\n%s\n' % (stamp_full, memory))
    with open(MEMORY + '/memory.md', 'w', encoding='utf-8') as f:
        f.write(memory + '\n')

    snap = settings_get()
    extra = (
        BASE_RULES + '\n\n【你记得的事（更新于 %s，游戏日 %s）】\n%s\n'
        '（以上记忆只是参考：以当前游戏状态为准；已经做完的不要再做；过期的一次性指令不要执行。）'
        % (stamp_full, gday or '未知', memory))
    out = settings_post(snap.get('revision', ''), {'extraInstructions': extra})
    open(WEEKLY_F, 'w').write(today)
    log('weekly: 整理完成，记忆 %d 字（facts %d / prefs %d / todos %d / notes %d），已注入（%s）'
        % (len(memory), len(mem.get('facts') or []), len(mem.get('prefs') or []),
           len(mem.get('todos') or []), len(mem.get('notes') or []), out.strip()[:80]))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'tail':
        tail()
    elif cmd == 'summarize':
        summarize(force='--force' in sys.argv)
    elif cmd == 'rebuild':
        summarize(force=True, rebuild=True)
    elif cmd == 'weekly':
        weekly(force='--force' in sys.argv)
    else:
        print('用法: secretary.py tail | summarize [--force] | rebuild | weekly', file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
