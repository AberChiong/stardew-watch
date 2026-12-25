import json
import os
import runpy
import sys
import tempfile
import threading
import unittest
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.dirname(HERE)
ROOT = os.path.dirname(DASH)
SECRETARY_DIR = os.path.join(ROOT, "secretary")
sys.path.insert(0, DASH)
sys.path.insert(0, SECRETARY_DIR)

import server  # noqa: E402
import sources  # noqa: E402
import secretary  # noqa: E402


class _MockMcpState:
    def __init__(self):
        self.revision = "rev-1"
        self.settings = {
            "companionMode": "hybrid",
            "sleepMode": "valley",
            "followMode": False,
            "followTarget": "",
            "dailyMaxTokens": 500000,
            "dailyMaxRequests": 200,
        }
        self.posts = []


def _start_mock_mcp(state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):
            if self.path != "/settings":
                self.send_response(404)
                self.end_headers()
                return
            body = json.dumps({"revision": state.revision, "settings": state.settings}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.path != "/settings":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            state.posts.append(payload)
            patch = payload.get("settings") or {}
            state.settings.update(patch)
            state.revision = f"rev-{len(state.posts) + 1}"
            body = json.dumps({"revision": state.revision, "settings": state.settings}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd


class SettingsApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mcp_state = _MockMcpState()
        self.httpd = _start_mock_mcp(self.mcp_state)
        port = self.httpd.server_address[1]
        self.cfg = sources.Config({
            "DASHBOARD_PASSWORD": "secret",
            "MCP_URL": f"http://127.0.0.1:{port}/mcp",
            "MEM_DIR": self.tmp.name,
            "FIFO": os.path.join(self.tmp.name, "smapi-fifo"),
        })
        self.app = server.App(self.cfg)

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def test_post_settings_both_signatures(self):
        res1 = sources.post_settings(self.cfg.mcp_url, "rev-1", {"sleepMode": "island"})
        self.assertEqual(res1["settings"]["sleepMode"], "island")
        res2 = sources.post_settings(self.cfg.mcp_url, {"followMode": True, "followTarget": "Player1"}, revision="rev-2")
        self.assertTrue(res2["settings"]["followMode"])
        self.assertEqual(res2["settings"]["followTarget"], "Player1")

    def test_api_settings_get_with_token_budget(self):
        with open(os.path.join(self.tmp.name, "token-budget.json"), "w", encoding="utf-8") as f:
            json.dump({"date": "2026-12-18", "tokensUsed": 12345, "requestsUsed": 18}, f)
        status, data = self.app.api_settings_get()
        self.assertEqual(status, HTTPStatus.OK)
        self.assertTrue(data["ok"])
        self.assertEqual(data["settings"]["sleepMode"], "valley")
        self.assertEqual(data["tokenBudget"]["tokensUsed"], 12345)
        self.assertEqual(data["tokenBudget"]["requestsUsed"], 18)

    def test_api_settings_post_whitelist_validation(self):
        cases = [
            {"extraInstructions": "hijack"},
            {"sleepMode": "ginger"},
            {"followMode": "yes"},
            {"followTarget": 123},
            {"dailyMaxTokens": -1},
            {"dailyMaxRequests": True},
            {},
        ]
        for body in cases:
            status, data = self.app.api_settings_post(body)
            self.assertEqual(status, HTTPStatus.BAD_REQUEST, f"expected 400 for {body}")
            self.assertFalse(data["ok"])

    def test_api_settings_post_sleep_mode_triggers_alos_fifo(self):
        with mock.patch("sources.fifo_write") as m_fifo:
            status, data = self.app.api_settings_post({"sleepMode": "valley_then_island"})
            self.assertEqual(status, HTTPStatus.OK)
            self.assertTrue(data["ok"])
            m_fifo.assert_called_once_with(self.cfg.fifo, "alos.sleep_mode valley")

        with mock.patch("sources.fifo_write") as m_fifo:
            status, data = self.app.api_settings_post({"sleepMode": "island", "followMode": True, "followTarget": "Player1"})
            self.assertEqual(status, HTTPStatus.OK)
            m_fifo.assert_called_once_with(self.cfg.fifo, "alos.sleep_mode island")
            self.assertEqual(self.mcp_state.settings["followTarget"], "Player1")


class SecretaryWorkLedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig_ledger_f = secretary.WORK_LEDGER_F
        secretary.WORK_LEDGER_F = os.path.join(self.tmp.name, "work-ledger.json")

    def tearDown(self):
        secretary.WORK_LEDGER_F = self.orig_ledger_f
        self.tmp.cleanup()

    def test_missing_or_invalid_returns_empty(self):
        self.assertEqual(secretary.load_work_ledger(2), "")
        with open(secretary.WORK_LEDGER_F, "w", encoding="utf-8") as f:
            f.write("{not-json")
        self.assertEqual(secretary.load_work_ledger(2), "")

    def test_load_work_ledger_days_and_render_mem(self):
        payload = {
            "days": [
                {"day": "第2年冬1日", "sleepLocation": "FarmHouse", "actions": [{"tool": "water_crops", "count": 40}]},
                {"day": "第2年冬2日", "sleepLocation": "IslandFarmHouse", "summary": "在姜岛浇水并进火山", "actions": ["water_crops×120", "kill_monsters×8"]},
                {"day": "第2年冬3日", "sleepLocation": "IslandFarmHouse", "summary": "陪 Player1 打火山到 10 层"},
            ]
        }
        with open(secretary.WORK_LEDGER_F, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)

        text = secretary.load_work_ledger(max_days=2)
        self.assertNotIn("第2年冬1日", text)
        self.assertIn("第2年冬2日", text)
        self.assertIn("IslandFarmHouse", text)
        self.assertIn("第2年冬3日", text)

        mem = {
            "facts": ["农场有 12 个铱制洒水器"],
            "prefs": ["大额支出（≥5000g）在面板向玩家申请"],
            "todos": [{"text": "攒 10 个铱锭", "kind": "goal", "game_day": "2年冬3日", "done_when": "够 10 个"}],
            "notes": ["金星防风草别卖"],
        }
        rendered = secretary.render_mem(mem)
        self.assertIn("【近期真实干活台账（游戏引擎实录，聊昨天干了啥以这里为准）】", rendered)
        self.assertIn("陪 Player1 打火山到 10 层", rendered)
        self.assertIn("攒 10 个铱锭", rendered)
        self.assertIn("金星防风草别卖", rendered)

    def test_player_names_in_rules_and_memory(self):
        with mock.patch.dict(os.environ, {"PLAYER_NAMES": " Player1, ,Player.2 "}):
            config = runpy.run_path(secretary.__file__)
        self.assertIn("真人玩家（Player1、Player.2）", config["BASE_RULES"])
        self.assertTrue(config["PREF_DROP_RE"].search("向Player.2申请"))
        self.assertFalse(config["PREF_DROP_RE"].search("向PlayerX2申请"))
        self.assertEqual(config["prune_mem"]({"facts": ["Player1（Player.2）"]})["facts"],
                         ["Player1、Player.2"])

    def test_base_rules_preserved_and_extended(self):
        self.assertIn("5000g", secretary.BASE_RULES)
        self.assertIn("不同的真人玩家要分开识别", secretary.BASE_RULES)
        self.assertIn("跟屁虫", secretary.BASE_RULES)
        self.assertIn("姜岛", secretary.BASE_RULES)


if __name__ == "__main__":
    unittest.main()
