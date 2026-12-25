#!/usr/bin/env python3
"""Stardew Valley host dashboard: stdlib-only HTTP server (read-only except the console fifo)."""
import sys

sys.dont_write_bytecode = True  # the dashboard must not write to the filesystem at runtime

import hmac
import json
import os
import re
import secrets
import signal
import subprocess
import threading
import time
import traceback
from datetime import datetime
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

import parse
import sources
from sources import SourceError

VERSION = "3.0"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
STATIC_IMG_DIR = os.path.join(STATIC_DIR, "img")
DATA_DIR = os.path.join(BASE_DIR, "data")
COOKIE_NAME = "sdv_session"
SESSION_TTL = 7 * 24 * 3600
MAX_SESSIONS = 200
MAX_BODY = 256 * 1024
STATE_TTL = 5
ERROR_TTL = 5
GEAR_TTL = 600
LOGIN_LIMIT = 5
LOGIN_WINDOW = 60
SPEND_THRESHOLD = 5000
SUMMARIZE_CMD = ["python3", "/opt/secretary/secretary.py", "summarize", "--force"]
WEEKLY_CMD = ["python3", "/opt/secretary/secretary.py", "weekly", "--force"]
LOG_FILES = {
    "smapi": "/root/.config/StardewValley/ErrorLogs/SMAPI-latest.txt",
    "supervisor": "/stardew-mem/supervisor.log",
    "secretary": "/stardew-mem/secretary.log",
    "dashboard": "/stardew-mem/dashboard.log",
}
STATIC_FILES = {
    "/static/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/static/wiki.js": ("wiki.js", "application/javascript; charset=utf-8"),
    "/static/farm_canvas.js": ("farm_canvas.js", "application/javascript; charset=utf-8"),
    "/static/farm_draft.js": ("farm_draft.js", "application/javascript; charset=utf-8"),
    "/static/planner.js": ("planner.js", "application/javascript; charset=utf-8"),
    "/static/style.css": ("style.css", "text/css; charset=utf-8"),
    "/static/favicon.png": ("favicon.png", "image/png"),
}
CSP = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"


def log(msg):
    print(f"{datetime.now().isoformat(sep=' ', timespec='seconds')} {msg}", flush=True)


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def err(status, message, **extra):
    return status, {"ok": False, "error": message, **extra}


def load_json(name, default):
    try:
        with open(os.path.join(DATA_DIR, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        log(f"WARN cannot load data/{name}: {e}")
        return default


def clamp_int(value, default, low, high):
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return default


class App:
    """Shared state: config, sessions, login rate limit, state cache, static data."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.started = time.monotonic()
        self.calendar = load_json("calendar.json", {})
        self.crops = load_json("crops.json", [])
        self.fish = load_json("fish.json", [])
        self.wiki = load_json("wiki.json", {})
        self._lock = threading.Lock()
        self._sessions = {}
        self._login_hits = {}
        self._state_lock = threading.Lock()
        self._state_cache = None
        self._last_known = None
        self._summarize_lock = threading.Lock()
        self._spend_lock = threading.Lock()
        self._reload_lock = threading.Lock()
        self._sl_lock = threading.Lock()
        self._progress_lock = threading.Lock()
        self._progress_cache = None
        self._gear_cache = None
        self._gear_ts = 0.0

    # ------------------------------------------------------------ auth
    def check_password(self, given):
        return hmac.compare_digest(str(given).encode("utf-8"), self.cfg.password.encode("utf-8"))

    def login_allowed(self, ip):
        now = time.monotonic()
        with self._lock:
            if len(self._login_hits) > 1000:
                self._login_hits = {k: v for k, v in self._login_hits.items() if v and now - v[-1] < LOGIN_WINDOW}
            hits = [t for t in self._login_hits.get(ip, []) if now - t < LOGIN_WINDOW]
            allowed = len(hits) < LOGIN_LIMIT
            if allowed:
                hits.append(now)
            self._login_hits[ip] = hits
            return allowed

    def new_session(self, role="admin"):
        token = secrets.token_urlsafe(32)
        now = time.time()
        r = "guest" if role == "guest" else "admin"
        with self._lock:
            self._sessions = {
                t: v for t, v in self._sessions.items()
                if (v["exp"] if isinstance(v, dict) else v) > now
            }
            while len(self._sessions) >= MAX_SESSIONS:
                self._sessions.pop(min(
                    self._sessions,
                    key=lambda k: self._sessions[k]["exp"] if isinstance(self._sessions[k], dict) else self._sessions[k],
                ))
            self._sessions[token] = {"exp": now + SESSION_TTL, "role": r}
        return token

    def session_role(self, token):
        if not token:
            return None
        with self._lock:
            entry = self._sessions.get(token)
            if entry is None:
                return None
            exp = entry["exp"] if isinstance(entry, dict) else entry
            role = entry.get("role", "admin") if isinstance(entry, dict) else "admin"
            if exp <= time.time():
                del self._sessions[token]
                return None
            return role

    def valid_session(self, token):
        return self.session_role(token) is not None

    def end_session(self, token):
        with self._lock:
            self._sessions.pop(token, None)

    # ------------------------------------------------------------ state
    def known_date(self):
        if self._last_known:
            return self._last_known
        return parse.parse_last_state(sources.read_last_state(self.cfg.mem_dir))

    def _fill_equipment(self, state):
        """The mod may answer "no change" for the worn-gear section; keep the last real answer."""
        eq = state.get("equipment") or {}
        has_data = bool(eq.get("boots") or eq.get("rings") or eq.get("hat"))
        if has_data:
            self._gear_cache = eq
            self._gear_ts = time.monotonic()
            return
        age = time.monotonic() - self._gear_ts
        if self._gear_cache and age < GEAR_TTL:
            state["equipment"] = self._gear_cache
            return
        try:
            full_text = sources.mcp_call(self.cfg.mcp_url, "get_state", {"full": True})
        except SourceError:
            if self._gear_cache:
                state["equipment"] = self._gear_cache
            return
        full_state = parse.parse_state(full_text, self.calendar)
        full_eq = full_state.get("equipment") or {}
        if full_eq.get("boots") or full_eq.get("rings") or full_eq.get("hat"):
            self._gear_cache = full_eq
            self._gear_ts = time.monotonic()
            state["equipment"] = full_eq
        elif self._gear_cache:
            state["equipment"] = self._gear_cache

    def _fetch_state(self):
        fetched = now_iso()
        try:
            text = sources.mcp_call(self.cfg.mcp_url, "get_state", {})
        except SourceError as e:
            msg = str(e)
            running = True if parse.ai_running_from_error(msg) else None
            return {"ok": False, "error": msg, "fetchedAt": fetched,
                    "ai": {"running": running, "reason": msg}, "lastKnown": self.known_date()}
        state = parse.parse_state(text, self.calendar)
        self._fill_equipment(state)
        try:
            ai_text = sources.mcp_call(self.cfg.mcp_url, "toggle_ai", {})
            running = parse.ai_state_from_text(ai_text)
            if running is None:
                running = parse.ai_running_from_error(ai_text)
            state["ai"] = {"running": running, "reason": (ai_text or "").strip()[:160]}
        except SourceError as e:
            state["ai"] = {"running": None, "reason": str(e)[:160]}
        state["fetchedAt"] = fetched
        state["powerSave"] = sources.read_powersave_state(self.cfg.smapi_log)
        world = state.get("world")
        if world:
            self._last_known = {"year": world["year"], "season": world["season"], "day": world["day"]}
        return state

    def state(self, force=False):
        cached = self._state_cache
        if cached and not force and time.monotonic() < cached[1]:
            return cached[0]
        if not self._state_lock.acquire(timeout=20):
            if cached:
                return cached[0]
            return {"ok": False, "error": "读取游戏状态超时，请稍后重试", "fetchedAt": now_iso(),
                    "ai": {"running": None, "reason": "超时"}, "lastKnown": self.known_date()}
        try:
            cached = self._state_cache
            if cached and not force and time.monotonic() < cached[1]:
                return cached[0]
            data = self._fetch_state()
            ttl = STATE_TTL if data["ok"] else ERROR_TTL
            self._state_cache = (data, time.monotonic() + ttl)
            return data
        finally:
            self._state_lock.release()

    def invalidate_state(self):
        self._state_cache = None

    def today(self):
        st = self.state()
        world = st.get("world") if st.get("ok") else None
        if world:
            return {"year": world["year"], "season": world["season"], "day": world["day"]}
        return st.get("lastKnown") or self.known_date()

    # ------------------------------------------------------------ endpoints
    def api_login(self, ip, body):
        if not self.login_allowed(ip):
            return err(HTTPStatus.TOO_MANY_REQUESTS, "登录尝试过于频繁，请一分钟后再试")
        if body.get("guest") is True:
            log(f"guest login ok from {ip}")
            return HTTPStatus.OK, {"ok": True, "role": "guest"}
        pw = body.get("password")
        if not isinstance(pw, str) or not self.check_password(pw):
            log(f"login failed from {ip}")
            return err(HTTPStatus.UNAUTHORIZED, "密码错误")
        return HTTPStatus.OK, {"ok": True, "role": "admin"}

    def api_health(self, role="admin"):
        return HTTPStatus.OK, {"ok": True, "version": VERSION, "role": role,
                               "uptimeSeconds": int(time.monotonic() - self.started), "now": now_iso(),
                               "saves": sources.list_saves(self.cfg.saves_dir)}

    def api_state(self, query):
        return HTTPStatus.OK, self.state(force=query.get("force") == "1")

    def api_calendar(self, query):
        today = self.today()
        season = query.get("season") or (today["season"] if today else "春")
        if season not in parse.SEASONS:
            return err(HTTPStatus.BAD_REQUEST, "season 必须是 春/夏/秋/冬")
        data = parse.build_calendar(self.calendar, self.crops, self.fish, season, today)
        data["festivalToday"] = None
        if today:
            data["festivalToday"] = parse._festival_brief(parse.festival_on(self.calendar, today["season"], today["day"]))
        return HTTPStatus.OK, {"ok": True, **data}

    def api_wiki(self):
        return HTTPStatus.OK, {"ok": True, **self.wiki}

    def api_progress(self, query):
        force = query.get("force") == "1"
        sig = sources.get_save_sig(self.cfg.saves_dir)
        with self._progress_lock:
            if not force and sig and self._progress_cache and self._progress_cache[0] == sig:
                return HTTPStatus.OK, self._progress_cache[1]
            try:
                data = sources.read_save_progress(self.cfg.saves_dir)
            except SourceError as e:
                return err(HTTPStatus.NOT_FOUND, str(e))
            payload = {"ok": True, **data}
            self._progress_cache = (sig, payload)
            return HTTPStatus.OK, payload

    def api_memory(self):
        mem = self.cfg.mem_dir
        extra, settings_error = "", None
        try:
            settings = sources.get_settings(self.cfg.mcp_url).get("settings") or {}
            extra = str(settings.get("extraInstructions") or "")
        except SourceError as e:
            settings_error = str(e)
        data = {
            "ok": True,
            "memory": sources.read_memory(mem),
            "structured": sources.read_memory_json(mem),
            "lastState": sources.read_last_state(mem),
            "journal": sources.read_journal(mem, 5),
            "extraInstructions": extra,
            "baseInstructions": parse.split_instructions(extra),
        }
        if settings_error:
            data["settingsError"] = settings_error
        return HTTPStatus.OK, data

    # ---------------------------------------------------------- spend gate
    def spend_path(self):
        return os.path.join(self.cfg.mem_dir, "spend-gate.json")

    def _spend_load(self):
        data = None
        try:
            with open(self.spend_path(), "r", encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError) as e:
            log(f"spend-gate 读取失败（按空处理）：{e}")
            data = {}
        if not isinstance(data, dict):
            data = {}
        data["requests"] = data.get("requests") if isinstance(data.get("requests"), list) else []
        data["grants"] = data.get("grants") if isinstance(data.get("grants"), list) else []
        data["denies"] = data.get("denies") if isinstance(data.get("denies"), list) else []
        return data

    def _spend_save(self, data):
        path = self.spend_path()
        directory = os.path.dirname(path) or "."
        os.makedirs(directory, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)

    def game_day_label(self):
        try:
            st = parse.parse_last_state(sources.read_last_state(self.cfg.mem_dir))
        except Exception:  # noqa: BLE001 - any read problem just means "day unknown"
            st = None
        if not st:
            return ""
        return f"{st['year']}年{st['season']}{st['day']}日"

    def api_spend(self):
        data = self._spend_load()
        raw_th = data.get("threshold")
        th = SPEND_THRESHOLD if raw_th is None else clamp_int(raw_th, SPEND_THRESHOLD, 0, 10_000_000)
        return HTTPStatus.OK, {
            "ok": True,
            "path": self.spend_path(),
            "day": self.game_day_label(),
            "threshold": th,
            "requests": data["requests"],
            "grants": data["grants"],
            "denies": data["denies"],
        }

    def api_spend_post(self, body):
        action = str(body.get("action") or "").strip()
        rid = str(body.get("id") or "").strip()
        if action not in ("approve", "reject", "dismiss", "dismiss_all", "revoke_grant", "set_threshold"):
            return err(HTTPStatus.BAD_REQUEST, "不支持的审批操作")
        with self._spend_lock:
            data = self._spend_load()
            if action == "set_threshold":
                amount = clamp_int(body.get("threshold"), -1, 0, 10_000_000)
                if amount < 0:
                    return err(HTTPStatus.BAD_REQUEST, "门槛金额必须是 0~10000000 的整数")
                data["threshold"] = amount
                self._spend_save(data)
                return HTTPStatus.OK, {
                    "ok": True,
                    "threshold": amount,
                    "message": f"花钱审批门槛已设为 {amount}g" if amount > 0 else "已设为 0g（全部支出均需审批）",
                }
            if action == "dismiss_all":
                cnt = len(data["requests"])
                data["requests"] = []
                self._spend_save(data)
                message = f"已清空 {cnt} 条待审申请"
            elif action == "revoke_grant":
                if not rid:
                    return err(HTTPStatus.BAD_REQUEST, "缺少额度编号 id")
                found_g = next((g for g in data["grants"] if isinstance(g, dict) and str(g.get("id")) == rid), None)
                if found_g is None:
                    return err(HTTPStatus.NOT_FOUND, f"找不到额度 {rid}")
                found_g["used"] = found_g.get("amount") or 0
                self._spend_save(data)
                message = f"已核销额度：{found_g.get('item', rid)}"
            else:
                if not rid:
                    return err(HTTPStatus.BAD_REQUEST, "缺少申请编号 id")
                found = None
                for req in data["requests"]:
                    if isinstance(req, dict) and str(req.get("id")) == rid:
                        found = req
                        break
                if found is None:
                    return err(HTTPStatus.NOT_FOUND, f"找不到申请 {rid}（可能已经处理过）")
                data["requests"] = [r for r in data["requests"]
                                    if not (isinstance(r, dict) and str(r.get("id")) == rid)]
                if action == "approve":
                    day = self.game_day_label() or str(found.get("day") or "")
                    try:
                        amount = int(found.get("amount") or 0)
                    except (TypeError, ValueError):
                        amount = 0
                    grant = {
                        "id": "g-" + datetime.now().strftime("%Y%m%d-%H%M%S"),
                        "item": str(found.get("item") or ""),
                        "amount": amount,
                        "used": 0,
                        "day": day,
                        "granted": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    data["grants"].append(grant)
                    message = "已批准：%s %dg（马上就能花）" % (grant["item"], amount)
                elif action == "reject":
                    day = self.game_day_label() or str(found.get("day") or "")
                    try:
                        amount = int(found.get("amount") or 0)
                    except (TypeError, ValueError):
                        amount = 0
                    data.setdefault("denies", []).append({
                        "item": str(found.get("item") or ""),
                        "amount": amount,
                        "day": day,
                        "denied": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    })
                    message = "已拒绝：%s（10 个游戏日内它不会再申请这一项）" % str(found.get("item") or rid)
                else:
                    message = "已移除过期申请：%s" % str(found.get("item") or rid)
                self._spend_save(data)
        self.invalidate_state()
        log("spend %s %s" % (action, rid))
        status, payload = self.api_spend()
        return status, {"ok": True, "message": message, **payload}

    def _run_secretary_cmd(self, cmd, timeout_sec):
        if not os.path.isfile(cmd[1]):
            return err(HTTPStatus.BAD_GATEWAY, f"找不到 {cmd[1]}，无法执行")
        if not self._summarize_lock.acquire(blocking=False):
            return err(HTTPStatus.CONFLICT, "记忆整理正在进行中")
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=timeout_sec, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as e:
            tail = ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace")[-2000:]
            return err(HTTPStatus.GATEWAY_TIMEOUT, f"记忆整理超过 {timeout_sec} 秒，已中止", output=tail)
        except OSError as e:
            return err(HTTPStatus.BAD_GATEWAY, f"无法运行记忆脚本：{e.strerror}")
        finally:
            self._summarize_lock.release()
        out = (proc.stdout + proc.stderr).decode("utf-8", "replace")[-2000:]
        if proc.returncode != 0:
            return err(HTTPStatus.BAD_GATEWAY, f"记忆脚本失败（退出码 {proc.returncode}）", output=out)
        self.invalidate_state()
        return HTTPStatus.OK, {"ok": True, "output": out}

    def api_summarize(self):
        return self._run_secretary_cmd(SUMMARIZE_CMD, 60)

    def api_weekly(self):
        return self._run_secretary_cmd(WEEKLY_CMD, 90)

    def api_memory_edit(self, body):
        action = str(body.get("action") or "").strip()
        section = str(body.get("section") or "").strip()
        if action not in ("add", "delete") or section not in ("facts", "prefs", "todos", "notes"):
            return err(HTTPStatus.BAD_REQUEST, "参数无效（action=add|delete, section=facts|prefs|todos|notes）")
        mem_dir = self.cfg.mem_dir
        with self._summarize_lock:
            mem = sources.read_memory_json(mem_dir)
            items = list(mem.get(section) or [])
            if action == "delete":
                try:
                    idx = int(body.get("index"))
                except (TypeError, ValueError):
                    return err(HTTPStatus.BAD_REQUEST, "缺少有效的 index")
                if idx < 0 or idx >= len(items):
                    return err(HTTPStatus.NOT_FOUND, "该条目不存在或已变更")
                items.pop(idx)
            else:
                text = str(body.get("text") or "").strip()
                if not text:
                    return err(HTTPStatus.BAD_REQUEST, "内容不能为空")
                if section == "todos":
                    kind = "goal" if str(body.get("kind") or "") == "goal" else "once"
                    gday = self.game_day_label() or "今天"
                    entry = {"text": text, "kind": kind, "date": datetime.now().strftime("%Y-%m-%d"), "game_day": gday}
                    if kind == "goal":
                        dw = str(body.get("done_when") or "").strip()
                        if dw:
                            entry["done_when"] = dw
                    items.insert(0, entry)
                else:
                    items.append(text)
            mem[section] = items
            mem["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            sources.write_memory_json(mem_dir, mem)
            # Render memory.md and hot-inject into game
            parts = []
            for key, title in (("facts", "长期事实"), ("prefs", "玩家长期偏好/规矩")):
                vals = [str(x).strip() for x in (mem.get(key) or []) if str(x).strip()]
                if vals:
                    parts.append("【%s】\n%s" % (title, "\n".join("- " + x for x in vals)))
            if mem.get("todos"):
                tlines = []
                for t in mem["todos"]:
                    if isinstance(t, dict):
                        kl = "一次性" if t.get("kind") == "once" else "跨天目标"
                        wh = t.get("game_day") or t.get("date") or ""
                        dw = ("；完成条件：" + t["done_when"]) if t.get("done_when") else ""
                        tlines.append("- [%s·%s] %s%s" % (kl, wh, t.get("text", ""), dw))
                if tlines:
                    parts.append("【待办（最多6条，一次性指令隔天自动清）】\n" + "\n".join(tlines))
            notes = [str(x).strip() for x in (mem.get("notes") or []) if str(x).strip()]
            if notes:
                parts.append("【注意事项】\n" + "\n".join("- " + x for x in notes))
            rendered = "\n".join(parts)
            with open(os.path.join(mem_dir, "memory", "memory.md"), "w", encoding="utf-8") as f:
                f.write(rendered + "\n")
            try:
                snap = sources.get_settings(self.cfg.mcp_url)
                old_extra = str((snap.get("settings") or {}).get("extraInstructions") or "")
                base_rules = parse.split_instructions(old_extra)
                gday = self.game_day_label() or "未知"
                new_extra = (
                    (base_rules + "\n\n" if base_rules else "")
                    + f"【你记得的事（更新于 {mem['updated']}，游戏日 {gday}）】\n{rendered}\n"
                    + "（以上记忆只是参考：以当前游戏状态为准；已经做完的不要再做；过期的一次性指令不要执行。）"
                )
                sources.post_settings(self.cfg.mcp_url, snap.get("revision", ""), {"extraInstructions": new_extra})
            except SourceError as e:
                log(f"memory edit saved to disk, hot-inject skipped: {e}")
        self.invalidate_state()
        return HTTPStatus.OK, {"ok": True, "message": "记忆已更新并热生效"}

    def api_chat_get(self, query):
        today = datetime.now().strftime("%Y-%m-%d")
        date = query.get("date") or today
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            return err(HTTPStatus.BAD_REQUEST, "date 格式必须是 YYYY-MM-DD")
        lines = sources.read_chat_log(self.cfg.mem_dir, date, smapi_log=self.cfg.smapi_log, mod_log_dir=self.cfg.mod_log_dir)
        dates = sources.list_chat_dates(self.cfg.mem_dir, self.cfg.smapi_log)[:30]
        return HTTPStatus.OK, {"ok": True, "date": date, "source": "merged", "dates": dates, "lines": lines[-500:]}

    def api_chat_post(self, body):
        text = body.get("text")
        if not isinstance(text, str) or not text.strip():
            return err(HTTPStatus.BAD_REQUEST, "text 不能为空")
        text = " ".join(text.split())
        if len(text) > 300:
            return err(HTTPStatus.BAD_REQUEST, "text 最长 300 字")
        try:
            message = sources.mcp_call(self.cfg.mcp_url, "say", {"text": text})
        except SourceError as e:
            return err(HTTPStatus.BAD_GATEWAY, str(e))
        return HTTPStatus.OK, {"ok": True, "message": message}

    def api_thoughts(self, query):
        limit = clamp_int(query.get("limit"), 50, 1, 200)
        name, lines, events = sources.read_transcript_events(self.cfg.mod_log_dir, limit)
        return HTTPStatus.OK, {"ok": True, "file": name, "lines": lines, "events": events}

    def api_logs(self, query):
        name = query.get("name", "")
        if name not in LOG_FILES:
            return err(HTTPStatus.BAD_REQUEST, "name 必须是 smapi、supervisor、secretary 或 dashboard")
        n = clamp_int(query.get("lines"), 100, 1, 500)
        return HTTPStatus.OK, {"ok": True, "name": name, "lines": sources.tail_lines(LOG_FILES[name], n)}

    def api_mode(self, body):
        mode = str(body.get("mode") or "").strip()
        if mode not in ("hybrid", "command", "solo"):
            return err(HTTPStatus.BAD_REQUEST, "mode 必须是 hybrid、command 或 solo")
        try:
            snap = sources.get_settings(self.cfg.mcp_url)
            sources.post_settings(self.cfg.mcp_url, snap.get("revision", ""), {"companionMode": mode})
        except SourceError as e:
            return err(HTTPStatus.BAD_GATEWAY, str(e))
        self.invalidate_state()
        labels = {"hybrid": "指令做完接着自己玩", "command": "主要听指令", "solo": "自己玩"}
        return HTTPStatus.OK, {"ok": True, "mode": mode, "message": f"已切换联机模式：{labels[mode]}"}

    def api_settings_get(self):
        try:
            snap = sources.get_settings(self.cfg.mcp_url)
        except SourceError as e:
            return err(HTTPStatus.BAD_GATEWAY, str(e))
        return HTTPStatus.OK, {
            "ok": True,
            "revision": snap.get("revision", ""),
            "settings": snap.get("settings") or {},
            "tokenBudget": sources.read_token_budget(self.cfg.mem_dir),
        }

    def api_settings_post(self, body):
        allowed = {"sleepMode", "followMode", "followTarget", "dailyMaxTokens", "dailyMaxRequests"}
        unknown = [k for k in body.keys() if k not in allowed]
        if unknown:
            return err(HTTPStatus.BAD_REQUEST, f"不支持的设置项：{', '.join(unknown)}")
        patch = {}
        if "sleepMode" in body:
            sm = str(body["sleepMode"] or "").strip()
            if sm not in ("valley", "island", "valley_then_island", "nearest"):
                return err(HTTPStatus.BAD_REQUEST, "sleepMode 必须是 valley、island、valley_then_island 或 nearest")
            patch["sleepMode"] = sm
        if "followMode" in body:
            fm = body["followMode"]
            if not isinstance(fm, bool):
                return err(HTTPStatus.BAD_REQUEST, "followMode 必须是布尔值")
            patch["followMode"] = fm
        if "followTarget" in body:
            ft = body["followTarget"]
            if not isinstance(ft, str):
                return err(HTTPStatus.BAD_REQUEST, "followTarget 必须是字符串")
            ft = ft.strip()
            if len(ft) > 64:
                return err(HTTPStatus.BAD_REQUEST, "followTarget 最长 64 字符")
            patch["followTarget"] = ft
        for int_key, hi in (("dailyMaxTokens", 100_000_000), ("dailyMaxRequests", 100_000)):
            if int_key in body:
                val = body[int_key]
                if isinstance(val, bool) or not isinstance(val, int) or val < 0 or val > hi:
                    return err(HTTPStatus.BAD_REQUEST, f"{int_key} 必须是 0~{hi} 的整数")
                patch[int_key] = val
        if not patch:
            return err(HTTPStatus.BAD_REQUEST, "至少需要提供一个有效的设置项")
        try:
            snap = sources.get_settings(self.cfg.mcp_url)
            res = sources.post_settings(self.cfg.mcp_url, snap.get("revision", ""), patch)
        except SourceError as e:
            return err(HTTPStatus.BAD_GATEWAY, str(e))
        fifo_error = None
        if "sleepMode" in patch:
            alos_mode = "valley" if patch["sleepMode"] == "valley_then_island" else patch["sleepMode"]
            try:
                sources.fifo_write(self.cfg.fifo, f"alos.sleep_mode {alos_mode}")
                log(f"console <- alos.sleep_mode {alos_mode}")
            except SourceError as e:
                fifo_error = str(e)
                log(f"alos.sleep_mode fifo_write skipped: {e}")
        self.invalidate_state()
        out = {
            "ok": True,
            "revision": res.get("revision", ""),
            "settings": res.get("settings") or patch,
            "message": "设置已更新并生效",
        }
        if fifo_error:
            out["fifoError"] = fifo_error
        return HTTPStatus.OK, out

    def api_powersave(self, body):
        on = body.get("on")
        if not isinstance(on, bool):
            return err(HTTPStatus.BAD_REQUEST, "on 必须是 true 或 false")
        cmd = "alos.powersave on" if on else "alos.powersave off"
        try:
            sources.fifo_write(self.cfg.fifo, cmd)
        except SourceError as e:
            return err(HTTPStatus.BAD_GATEWAY, str(e))
        self.invalidate_state()
        log(f"console <- {cmd}")
        return HTTPStatus.OK, {"ok": True, "message": "已开启空闲省电" if on else "已关闭空闲省电"}

    def api_backups(self):
        return HTTPStatus.OK, {"ok": True,
                               "backups": sources.list_backups(self.cfg.backup_dir),
                               "saves": sources.list_saves(self.cfg.saves_dir)}

    def api_ai(self, body):
        on = body.get("on")
        if not isinstance(on, bool):
            return err(HTTPStatus.BAD_REQUEST, "on 必须是 true 或 false")
        cmd = "dsai_start" if on else "dsai_stop"
        try:
            sources.fifo_write(self.cfg.fifo, cmd)
        except SourceError as e:
            return err(HTTPStatus.BAD_GATEWAY, str(e))
        self.invalidate_state()
        log(f"console <- {cmd}")
        return HTTPStatus.OK, {"ok": True, "message": f"已发送 {cmd}"}

    def _capture_console_reply(self, cmd, offset, wait_sec=1.5):
        deadline = time.monotonic() + wait_sec
        marker = f"$>{cmd}"
        last_lines = []
        seen_after_echo = False
        while True:
            lines = sources.read_lines_from(self.cfg.smapi_log, offset)
            idx = -1
            for i, ln in enumerate(lines):
                if marker in ln:
                    idx = i
            filtered = lines[idx + 1:] if idx >= 0 else lines
            if filtered:
                if seen_after_echo and len(filtered) == len(last_lines):
                    break
                seen_after_echo = True
                last_lines = filtered
            if time.monotonic() >= deadline:
                break
            time.sleep(0.2)
        return last_lines[-15:]

    def api_console(self, body):
        cmd = body.get("cmd")
        if not isinstance(cmd, str) or not cmd.strip():
            return err(HTTPStatus.BAD_REQUEST, "cmd 不能为空")
        if "\n" in cmd or "\r" in cmd:
            return err(HTTPStatus.BAD_REQUEST, "命令不能包含换行")
        cmd = cmd.strip()
        if len(cmd) > 500:
            return err(HTTPStatus.BAD_REQUEST, "命令最长 500 字符")
        m = re.match(r"(?i)^ServerCMD\.load_save(?:\s+(.*))?$", cmd)
        if m:
            arg = (m.group(1) or "").strip()
            saves = sources.list_saves(self.cfg.saves_dir)
            hint = saves[0] if saves else "MyFarm_123456789"
            if not arg:
                return err(HTTPStatus.BAD_REQUEST, f"缺少存档文件夹名，例如：ServerCMD.load_save {hint}")
            if arg.lower().endswith((".tgz", ".tar.gz", ".zip")):
                return err(
                    HTTPStatus.BAD_REQUEST,
                    f"「{arg}」是自动备份压缩包，不能用 load_save 加载；重开当天请用存档名 {hint}（或点「重开当天」按钮），恢复历史备份请在宿主机操作",
                )
        offset = sources.file_size(self.cfg.smapi_log)
        try:
            sources.fifo_write(self.cfg.fifo, cmd)
        except SourceError as e:
            return err(HTTPStatus.BAD_GATEWAY, str(e))
        reply = self._capture_console_reply(cmd, offset, wait_sec=1.5)
        self.invalidate_state()
        log(f"console <- {cmd}")
        return HTTPStatus.OK, {"ok": True, "reply": reply}

    def _trigger_hot_reload(self, save):
        offset = sources.file_size(self.cfg.smapi_log)
        try:
            sources.fifo_write(self.cfg.fifo, "alos.powersave off")
            time.sleep(0.5)
        except SourceError:
            pass
        sources.fifo_write(self.cfg.fifo, "ServerCMD.set_multiplayermode 2")
        time.sleep(2.0)
        sources.fifo_write(self.cfg.fifo, f"ServerCMD.load_save {save}")
        reply = self._capture_console_reply(f"ServerCMD.load_save {save}", offset, wait_sec=2.5)
        self.invalidate_state()
        return reply

    def api_reload(self, body):
        if not self._reload_lock.acquire(blocking=False):
            return err(HTTPStatus.CONFLICT, "世界正在重载中，请稍候")
        try:
            if sources.is_mid_save(self.cfg.smapi_log):
                return err(HTTPStatus.CONFLICT, "游戏正在过夜存盘，请几秒后再试")
            saves = sources.list_saves(self.cfg.saves_dir)
            save = str(body.get("save") or "").strip() or (saves[0] if saves else "")
            if not save:
                return err(HTTPStatus.BAD_REQUEST, "未找到可加载的存档文件夹")
            if "/" in save or "\\" in save or ".." in save or (saves and save not in saves):
                return err(HTTPStatus.BAD_REQUEST, f"存档「{save}」不存在（可用：{', '.join(saves) or '无'}）")
            try:
                reply = self._trigger_hot_reload(save)
            except SourceError as e:
                return err(HTTPStatus.BAD_GATEWAY, str(e))
            log(f"reload -> {save}")
            return HTTPStatus.OK, {
                "ok": True,
                "save": save,
                "message": f"已触发重开当天（{save}），约 10~15 秒后回到早上 06:00",
                "reply": reply,
            }
        finally:
            self._reload_lock.release()

    # ---------------------------------------------------------- quick SL
    def api_sl_list(self):
        saves = sources.list_saves(self.cfg.saves_dir)
        cur_save = saves[0] if saves else ""
        cur_day = sources.read_save_game_day(self.cfg.saves_dir, cur_save) if cur_save else ""
        return HTTPStatus.OK, {
            "ok": True,
            "save": cur_save,
            "saveDay": cur_day,
            "slots": sources.list_sl_slots(self.cfg.mem_dir),
        }

    def api_sl_save(self, body):
        if not self._sl_lock.acquire(blocking=False):
            return err(HTTPStatus.CONFLICT, "正在读写存档点，请稍候")
        try:
            if sources.is_mid_save(self.cfg.smapi_log):
                return err(HTTPStatus.CONFLICT, "游戏正在过夜存盘，请几秒后再试")
            saves = sources.list_saves(self.cfg.saves_dir)
            save = str(body.get("save") or "").strip() or (saves[0] if saves else "")
            if not save:
                return err(HTTPStatus.BAD_REQUEST, "未找到可保存的存档文件夹")
            note = str(body.get("note") or "").strip()[:60]
            try:
                entry, slots = sources.create_sl_slot(
                    self.cfg.mem_dir, self.cfg.saves_dir, save, note=note, auto=False
                )
            except SourceError as e:
                return err(HTTPStatus.BAD_REQUEST, str(e))
            log(f"sl save {entry['id']} ({save} {entry.get('gameDay', '')}) {note}")
            return HTTPStatus.OK, {
                "ok": True,
                "message": f"已存 SL 档：{entry['note'] or entry['gameDay'] or entry['id']}",
                "slot": entry,
                "slots": slots,
            }
        finally:
            self._sl_lock.release()

    def api_sl_load(self, body):
        slot_id = str(body.get("id") or "").strip()
        if not slot_id:
            return err(HTTPStatus.BAD_REQUEST, "缺少存档点 id")
        if not self._reload_lock.acquire(blocking=False):
            return err(HTTPStatus.CONFLICT, "正在读档或重载中，请稍候")
        try:
            if not self._sl_lock.acquire(blocking=False):
                return err(HTTPStatus.CONFLICT, "正在读写存档点，请稍候")
            try:
                if sources.is_mid_save(self.cfg.smapi_log):
                    return err(HTTPStatus.CONFLICT, "游戏正在过夜存盘，请几秒后再试")
                slots = sources.list_sl_slots(self.cfg.mem_dir)
                target = next((it for it in slots if it.get("id") == slot_id), None)
                if target is None:
                    return err(HTTPStatus.NOT_FOUND, "找不到该 SL 存档点")
                target_label = target.get("note") or target.get("gameDay") or slot_id
                try:
                    backup_entry, _ = sources.create_sl_slot(
                        self.cfg.mem_dir,
                        self.cfg.saves_dir,
                        target["save"],
                        note=f"读档前自动保底（切往：{target_label[:24]}）",
                        auto=True,
                    )
                    sources.restore_sl_slot(self.cfg.mem_dir, self.cfg.saves_dir, slot_id)
                except SourceError as e:
                    return err(HTTPStatus.BAD_GATEWAY, str(e))
                try:
                    reply = self._trigger_hot_reload(target["save"])
                except SourceError as e:
                    return err(HTTPStatus.BAD_GATEWAY, f"主档已恢复，但通知游戏重载失败：{e}")
                log(f"sl load {slot_id} -> {target['save']} ({target.get('gameDay', '')})")
                return HTTPStatus.OK, {
                    "ok": True,
                    "message": f"已切回「{target_label}」（已自动留保底档），约 5~10 秒后生效",
                    "slot": target,
                    "backup": backup_entry,
                    "reply": reply,
                    "slots": sources.list_sl_slots(self.cfg.mem_dir),
                }
            finally:
                self._sl_lock.release()
        finally:
            self._reload_lock.release()

    def api_sl_delete(self, body):
        slot_id = str(body.get("id") or "").strip()
        if not slot_id:
            return err(HTTPStatus.BAD_REQUEST, "缺少存档点 id")
        if not self._sl_lock.acquire(blocking=False):
            return err(HTTPStatus.CONFLICT, "正在读写存档点，请稍候")
        try:
            try:
                slots = sources.delete_sl_slot(self.cfg.mem_dir, slot_id)
            except SourceError as e:
                return err(HTTPStatus.NOT_FOUND, str(e))
            log(f"sl delete {slot_id}")
            return HTTPStatus.OK, {"ok": True, "message": "已删除该 SL 存档点", "slots": slots}
        finally:
            self._sl_lock.release()

    # ---------------------------------------------------------- Phase 2: live storage & rules
    def api_farm_map(self, query):
        where = (query.get("where") or "Farm").strip()
        try:
            map_data = sources.get_farm_map(self.cfg.mcp_url, self.cfg.saves_dir, where=where)
        except SourceError as e:
            return err(HTTPStatus.BAD_GATEWAY, str(e))
        rules = sources.load_chest_rules(self.cfg.mem_dir)
        rec = sources.reconcile_chest_rules(map_data, rules)
        return HTTPStatus.OK, {
            "ok": True,
            "map": map_data,
            "rules": rules,
            "orphanedRules": rec["orphanedRules"],
            "groups": sources.CHEST_GROUPS,
            "buckets": sources.CHEST_BUCKETS,
            "colors": sources.SDV_CHEST_COLORS,
        }

    def api_chest_rules_get(self):
        return HTTPStatus.OK, {
            "ok": True,
            "rules": sources.load_chest_rules(self.cfg.mem_dir),
            "groups": sources.CHEST_GROUPS,
            "buckets": sources.CHEST_BUCKETS,
            "colors": sources.SDV_CHEST_COLORS,
        }

    def api_chest_rules_post(self, body):
        if not isinstance(body, dict):
            return err(HTTPStatus.BAD_REQUEST, "请求体必须是 JSON 对象")
        rules = sources.save_chest_rules(self.cfg.mem_dir, body)
        apply_req = body.get("apply")
        apply_res = None
        if isinstance(apply_req, list) and apply_req:
            try:
                apply_res = sources.post_chest_apply(self.cfg.mcp_url, {"chests": apply_req})
                # Auto-heal coordinates if Mod reported a moved chestId
                if isinstance(apply_res, dict) and isinstance(apply_res.get("applied"), list):
                    changed = False
                    by_id = {c["chestId"]: c for c in rules["chests"] if c.get("chestId")}
                    for item in apply_res["applied"]:
                        cid = item.get("chestId") or ""
                        if cid in by_id:
                            entry = by_id[cid]
                            if entry["x"] != item.get("x") or entry["y"] != item.get("y"):
                                entry["x"] = int(item["x"])
                                entry["y"] = int(item["y"])
                                changed = True
                    if changed:
                        rules = sources.save_chest_rules(self.cfg.mem_dir, rules)
            except SourceError as e:
                apply_res = {"ok": False, "error": str(e)}
        log(f"chest-rules saved ({len(rules['chests'])} chests, strict={rules['strictMode']})")
        return HTTPStatus.OK, {
            "ok": True,
            "message": "已保存仓库规则" + ("并同步游戏内箱子" if apply_res and apply_res.get("ok") else ""),
            "rules": rules,
            "apply": apply_res,
        }

    def api_organize(self, body):
        where = str(body.get("where") or "Farm").strip()
        dry_run = bool(body.get("dryRun", True))
        try:
            res = sources.post_organize_chests(self.cfg.mcp_url, where=where, dry_run=dry_run)
        except SourceError as e:
            return err(HTTPStatus.BAD_GATEWAY, str(e))
        if not dry_run:
            self.invalidate_state()
        log(f"organize-chests where={where} dryRun={dry_run} ok={res.get('ok')} moved={res.get('movedCount')}")
        return HTTPStatus.OK, res

    # ---------------------------------------------------------- Phase 3: farm drafts
    def api_farm_drafts_get(self):
        doc = sources.load_farm_drafts(self.cfg.mem_dir)
        return HTTPStatus.OK, {"ok": True, "drafts": doc["drafts"]}

    def api_farm_drafts_post(self, body):
        if not isinstance(body, dict):
            return err(HTTPStatus.BAD_REQUEST, "请求体必须是 JSON 对象")
        try:
            draft, drafts = sources.save_farm_draft(self.cfg.mem_dir, body)
        except SourceError as e:
            return err(HTTPStatus.BAD_REQUEST, str(e))
        log(f"farm-draft saved id={draft['id']} loc={draft['location']} tiles={len(draft['tiles'])}")
        return HTTPStatus.OK, {"ok": True, "message": "已保存草稿", "draft": draft, "drafts": drafts}

    def api_farm_drafts_delete(self, body):
        if not isinstance(body, dict):
            return err(HTTPStatus.BAD_REQUEST, "请求体必须是 JSON 对象")
        did = str(body.get("id") or "").strip()
        if not did:
            return err(HTTPStatus.BAD_REQUEST, "缺少草稿 ID")
        deleted, drafts = sources.delete_farm_draft(self.cfg.mem_dir, did)
        if not deleted:
            return err(HTTPStatus.NOT_FOUND, "未找到该草稿")
        log(f"farm-draft deleted id={did}")
        return HTTPStatus.OK, {"ok": True, "message": "已删除草稿", "drafts": drafts}


class Handler(BaseHTTPRequestHandler):
    server_version = "SDVDashboard/1"
    app = None

    def log_message(self, fmt, *args):
        log(f"{self.client_address[0]} {fmt % args}")

    # ------------------------------------------------------------ helpers
    def _token(self):
        raw = self.headers.get("Cookie")
        if not raw:
            return None
        try:
            jar = SimpleCookie(raw)
        except Exception:
            return None
        morsel = jar.get(COOKIE_NAME)
        return morsel.value if morsel else None

    def _role(self):
        return self.app.session_role(self._token())

    def _authed(self):
        return self._role() is not None

    def _send(self, status, body, ctype, headers=None):
        self.send_response(int(status))
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CSP)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, obj, headers=None):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", headers)

    def _redirect(self, location):
        self._send(HTTPStatus.FOUND, b"", "text/plain", {"Location": location})

    def _static(self, filename, ctype, cache_control=None):
        try:
            with open(os.path.join(STATIC_DIR, filename), "rb") as f:
                body = f.read()
        except OSError:
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "页面文件缺失"})
        headers = {"Cache-Control": cache_control} if cache_control else None
        self._send(HTTPStatus.OK, body, ctype, headers)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if length < 0 or length > MAX_BODY:
            return None
        if length == 0:
            return {}
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def _cookie_header(self, token, max_age):
        return {"Set-Cookie": f"{COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}"}

    # ------------------------------------------------------------ routing
    def do_GET(self):
        self._dispatch("GET")

    def do_HEAD(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def _dispatch(self, method):
        try:
            parts = urlsplit(self.path)
            query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
            if parts.path.startswith("/api/"):
                self._api(method, parts.path, query)
            elif method == "GET":
                self._page(parts.path)
            else:
                self._json(HTTPStatus.METHOD_NOT_ALLOWED, {"ok": False, "error": "不支持的请求方法"})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            log("ERROR unhandled exception:\n" + traceback.format_exc())
            try:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "服务器内部错误"})
            except OSError:
                pass

    def _page(self, path):
        if path in STATIC_FILES:
            return self._static(*STATIC_FILES[path])
        m_img = re.fullmatch(r"/static/img/([a-z0-9_]+\.png)", path)
        if m_img:
            return self._static(os.path.join("img", m_img.group(1)), "image/png", "public, max-age=86400")
        m_map = re.fullmatch(r"/static/img/maps/([a-z0-9_-]+\.(png|jpg))", path)
        if m_map:
            ctype = "image/png" if m_map.group(2) == "png" else "image/jpeg"
            return self._static(os.path.join("img", "maps", m_map.group(1)), ctype, "public, max-age=86400")
        if path == "/":
            if self._authed():
                return self._static("index.html", "text/html; charset=utf-8")
            return self._redirect("/login.html")
        if path in ("/login", "/login.html"):
            if self._authed():
                return self._redirect("/")
            return self._static("index.html", "text/html; charset=utf-8")
        if path == "/favicon.ico":
            return self._static("favicon.ico", "image/x-icon", "public, max-age=86400")
        self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "页面不存在"})

    def _api(self, method, path, query):
        app = self.app
        if path == "/api/login":
            if method == "GET":
                role = self._role()
                return self._json(HTTPStatus.OK, {"ok": True, "authenticated": role is not None, "role": role})
            body = self._read_body()
            if body is None:
                return self._json(*err(HTTPStatus.BAD_REQUEST, "请求体必须是 JSON 对象"))
            status, obj = app.api_login(self.client_address[0], body)
            headers = None
            if obj.get("ok"):
                headers = self._cookie_header(app.new_session(obj.get("role", "admin")), SESSION_TTL)
                log(f"login ok ({obj.get('role', 'admin')}) from {self.client_address[0]}")
            return self._json(status, obj, headers)

        role = self._role()
        if role is None:
            return self._json(*err(HTTPStatus.UNAUTHORIZED, "未登录或登录已过期"))

        if method == "GET":
            if path in ("/api/spend/act", "/api/backup/download") and role != "admin":
                return self._json(*err(HTTPStatus.FORBIDDEN, "当前为游客只读模式，仅管理员可执行此操作"))
            # 无 JS 也能点的批准/拒绝：面板嵌在沙箱 iframe 里时原生 confirm / fetch 都可能被挡，
            # 这里给一个纯链接入口（GET + 会话 Cookie），点一下就直接处理然后跳回首页。
            if path == "/api/spend/act":
                status, obj = app.api_spend_post({"id": query.get("id", ""), "action": query.get("action", "")})
                msg = str(obj.get("message") or obj.get("error") or ("done" if status < 400 else "failed"))
                log("spend-act %s %s -> %s" % (query.get("action"), query.get("id"), status))
                return self._redirect("/?spend=" + quote(msg[:200]))
            if path == "/api/backup/download":
                fname = query.get("file", "")
                fpath = sources.resolve_backup_path(app.cfg.backup_dir, fname)
                if fpath is None:
                    return self._json(*err(HTTPStatus.NOT_FOUND, "备份文件不存在或文件名无效"))
                try:
                    size = os.path.getsize(fpath)
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "application/gzip")
                    self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                    self.send_header("Content-Length", str(size))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("X-Frame-Options", "DENY")
                    self.end_headers()
                    if self.command == "HEAD":
                        return
                    with open(fpath, "rb") as fh:
                        while True:
                            chunk = fh.read(65536)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                    log(f"backup download {fname}")
                except OSError:
                    pass
                return
            routes = {
                "/api/health": lambda: app.api_health(role),
                "/api/state": lambda: app.api_state(query),
                "/api/calendar": lambda: app.api_calendar(query),
                "/api/wiki": lambda: app.api_wiki(),
                "/api/progress": lambda: app.api_progress(query),
                "/api/memory": lambda: app.api_memory(),
                "/api/chat": lambda: app.api_chat_get(query),
                "/api/thoughts": lambda: app.api_thoughts(query),
                "/api/logs": lambda: app.api_logs(query),
                "/api/backups": lambda: app.api_backups(),
                "/api/sl": lambda: app.api_sl_list(),
                "/api/spend": lambda: app.api_spend(),
                "/api/settings": lambda: app.api_settings_get(),
                "/api/farm-map": lambda: app.api_farm_map(query),
                "/api/chest-rules": lambda: app.api_chest_rules_get(),
                "/api/farm-drafts": lambda: app.api_farm_drafts_get(),
            }
            handler = routes.get(path)
            if handler is None:
                return self._json(*err(HTTPStatus.NOT_FOUND, "接口不存在"))
            return self._json(*handler())

        return self._api_post(path, role)

    def _api_post(self, path, role="admin"):
        app = self.app
        if path == "/api/logout":
            app.end_session(self._token())
            return self._json(HTTPStatus.OK, {"ok": True}, self._cookie_header("", 0))
        if role != "admin" and path not in ("/api/farm-drafts", "/api/farm-drafts/delete"):
            return self._json(*err(HTTPStatus.FORBIDDEN, "游客模式不允许此操作（仅管理员可用）"))
        if path == "/api/backup/restore":
            return self._json(*err(HTTPStatus.NOT_IMPLEMENTED, "restore is intentionally manual; see README"))
        if path == "/api/memory/summarize":
            return self._json(*app.api_summarize())
        if path == "/api/memory/weekly":
            return self._json(*app.api_weekly())
        routes = {
            "/api/ai": app.api_ai,
            "/api/chat": app.api_chat_post,
            "/api/console": app.api_console,
            "/api/reload": app.api_reload,
            "/api/sl/save": app.api_sl_save,
            "/api/sl/load": app.api_sl_load,
            "/api/sl/delete": app.api_sl_delete,
            "/api/spend": app.api_spend_post,
            "/api/memory/edit": app.api_memory_edit,
            "/api/mode": app.api_mode,
            "/api/powersave": app.api_powersave,
            "/api/settings": app.api_settings_post,
            "/api/chest-rules": app.api_chest_rules_post,
            "/api/organize": app.api_organize,
            "/api/farm-drafts": app.api_farm_drafts_post,
            "/api/farm-drafts/delete": app.api_farm_drafts_delete,
        }
        handler = routes.get(path)
        if handler is None:
            return self._json(*err(HTTPStatus.NOT_FOUND, "接口不存在"))
        body = self._read_body()
        if body is None:
            return self._json(*err(HTTPStatus.BAD_REQUEST, "请求体必须是 JSON 对象"))
        return self._json(*handler(body))


def main():
    cfg = sources.Config()
    if not cfg.password:
        print("错误：必须设置环境变量 DASHBOARD_PASSWORD（登录密码），服务未启动。", file=sys.stderr)
        return 2
    Handler.app = App(cfg)
    try:
        httpd = ThreadingHTTPServer((cfg.host, cfg.port), Handler)
    except OSError as e:
        print(f"错误：无法监听 {cfg.host}:{cfg.port}：{e.strerror}", file=sys.stderr)
        return 1
    httpd.daemon_threads = True

    def stop(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    log(f"dashboard listening on {cfg.host}:{cfg.port} (MCP_URL={cfg.mcp_url})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        log("shutting down")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
