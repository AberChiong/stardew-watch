#!/usr/bin/env python3
"""输出一行机器可读状态给看门狗用：
players=0/1 ai=0/1 time=09:20 day=12 season=春 menu=0/1 fest=0/1
players: 是否有别的玩家在线；ai: mod 自带 AI 是否在运行；time: 游戏时间
"""
import json
import urllib.request

URL = "http://127.0.0.1:18080/mcp"

FEST_MARKERS = (
    "你正在节日里",
    "你在节日里",
    "节日主活动进行中",
    "【节日主活动已经开始了】",
    "所有玩家都走到节日",
    "所有玩家都同意才能离开节日",
)


def post(payload, sid=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if sid:
        headers["Mcp-Session-Id"] = sid
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(), headers=headers)
    resp = urllib.request.urlopen(req, timeout=60)
    return resp.headers.get("Mcp-Session-Id"), resp.read().decode()


def parse(raw):
    if raw.strip().startswith("{"):
        return json.loads(raw)
    for line in raw.splitlines():
        if line.startswith("data: "):
            try:
                return json.loads(line[6:])
            except Exception:
                pass
    raise ValueError(raw[:200])


def parse_probe_fields(state, ai_text):
    """从 get_state 和 toggle_ai 文本提取状态字段（排除 ExtraInstructions 与地图后文本）。"""
    body = state
    if "## 基本状态" in body:
        body = body.split("## 基本状态", 1)[1]
    if "## 位置" in body:
        body = body.split("## 位置", 1)[0]

    players = "1" if any(line.strip().startswith("联机中，其他玩家：") for line in body.splitlines()) else "0"
    ai = "1" if "正在运行" in ai_text else "0"

    tm, day, season = "?", "?", "?"
    for line in body.splitlines():
        if line.startswith("时间："):
            # 时间：第1年春12日 09:20（Thu），天气：晴…
            # 时间：第4年夏28日 00:00(次日)（Sun），天气：晴…
            try:
                tm = line.split(" ")[1].split("（")[0].split("(")[0]
                seg = line.split("年", 1)[1]
                for s in "春夏秋冬":
                    if seg.startswith(s):
                        season = s
                        break
                day = seg.split("日", 1)[0].lstrip("春夏秋冬")
            except Exception:
                pass
            break

    menu = "1" if "## 当前界面" in body and "无（可以自由行动）" not in body.split("## 当前界面", 1)[1][:40] else "0"
    # 节日标记：节日里时间本来就不走，看门狗不能当卡死处理。
    fest = "1" if any(marker in body for marker in FEST_MARKERS) else "0"
    return {
        "players": players,
        "ai": ai,
        "time": tm,
        "day": day,
        "season": season,
        "menu": menu,
        "fest": fest,
    }


def main():
    sid, _ = post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                   "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "state-probe", "version": "1"}}})
    try:
        post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    except Exception:
        pass

    _, out = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                   "params": {"name": "get_state", "arguments": {}}}, sid)
    state = parse(out)["result"]["content"][0]["text"]

    _, out = post({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                   "params": {"name": "toggle_ai", "arguments": {}}}, sid)
    ai_text = parse(out)["result"]["content"][0]["text"]

    f = parse_probe_fields(state, ai_text)
    print(f"players={f['players']} ai={f['ai']} time={f['time']} day={f['day']} season={f['season']} menu={f['menu']} fest={f['fest']}")


if __name__ == "__main__":
    main()
