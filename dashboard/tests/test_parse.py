import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.dirname(HERE)
sys.path.insert(0, DASH)

import parse  # noqa: E402
import sources  # noqa: E402


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


FIXTURE = read(HERE, "fixtures", "get_state_sample.txt")
CALENDAR = json.loads(read(DASH, "data", "calendar.json"))
CROPS = json.loads(read(DASH, "data", "crops.json"))
FISH = json.loads(read(DASH, "data", "fish.json"))


class StateParsingTest(unittest.TestCase):
    def setUp(self):
        self.state = parse.parse_state(FIXTURE, CALENDAR)
        self.world = self.state["world"]

    def test_date_weather_luck(self):
        w = self.world
        self.assertEqual((w["year"], w["season"], w["day"]), (1, "夏", 13))
        self.assertEqual(w["time"], "06:10")
        self.assertEqual(w["weekday"], "Sat")
        self.assertEqual(w["weather"], "雷雨")
        self.assertEqual(w["tomorrowWeather"], "晴")
        self.assertEqual(w["luck"], -0.09)
        self.assertEqual(parse.parse_vitals("今日运气：+0.05  金钱：1000g")["luck"], 0.05)
        self.assertEqual(parse.parse_vitals("今日运气：-0.08  金钱：1000g")["luck"], -0.08)

    def test_vitals_and_skills(self):
        self.assertEqual(self.world["money"], 7413)
        self.assertEqual(self.world["energy"], "270/270")
        self.assertEqual(self.world["health"], "145/145")
        self.assertEqual(self.state["skills"], {"耕种": 10, "采矿": 10, "采集": 10, "钓鱼": 10, "战斗": 10})

    def test_players_alone(self):
        self.assertEqual(self.world["playersOnline"], 0)
        self.assertEqual(self.world["players"], [])

    def test_players_other(self):
        text = FIXTURE.replace("联机中，现在只有你在线", "联机中，其他玩家：Player1在 Farm (35,39)")
        w = parse.parse_state(text, CALENDAR)["world"]
        self.assertEqual(w["playersOnline"], 1)
        self.assertEqual(w["players"], ["Player1"])

    def test_interface_free(self):
        self.assertIs(self.world["interfaceOpen"], False)

    def test_interface_open(self):
        text = FIXTURE.replace("无（可以自由行动）", "商店菜单（皮埃尔）")
        w = parse.parse_state(text, CALENDAR)["world"]
        self.assertIs(w["interfaceOpen"], True)
        self.assertIn("商店菜单", w["interfaceText"])

    def test_location_and_backpack(self):
        self.assertEqual(self.world["location"], "FarmHouse")
        self.assertEqual(self.state["backpackFree"], 6)

    def test_crops_summary(self):
        self.assertEqual(self.state["crops"], {"total": 180, "needWater": 0, "ready": 12})

    def test_quests(self):
        quests = self.state["quests"]
        self.assertEqual(len(quests), 4)
        self.assertEqual(quests[1], {"text": "开始：播种并收割防风草。", "done": True})
        self.assertEqual(quests[2], {"text": "矿场深处：在矿场中达到 40 层。", "done": False})
        self.assertEqual([q["done"] for q in quests], [False, True, False, False])

    def test_birthday_marker_only(self):
        self.assertEqual(self.state["birthdaysToday"], ["亚历克斯"])

    def test_no_festival_on_summer_13(self):
        self.assertIsNone(self.state["festivalToday"])

    def test_festival_today(self):
        text = FIXTURE.replace("第1年夏13日", "第1年春13日")
        st = parse.parse_state(text, CALENDAR)
        self.assertEqual(st["festivalToday"]["name"], "复活节")
        self.assertEqual(st["festivalToday"]["note"], "彩蛋寻宝比赛")

    def test_multi_day_festival(self):
        self.assertEqual(parse.festival_on(CALENDAR, "春", 16)["name"], "沙漠节")
        self.assertIsNone(parse.festival_on(CALENDAR, "春", 18))


class InjectionTest(unittest.TestCase):
    def test_strip_removes_blocks(self):
        body = parse.strip_injection(FIXTURE)
        self.assertTrue(body.startswith("## 基本状态"))
        self.assertNotIn("【玩家的额外要求】", body)
        self.assertNotIn("【你记得的事", body)

    def test_stale_date_in_memory_block_loses(self):
        stale = FIXTURE.replace("农场进度：第1年夏13日 06:10 晴", "农场进度：第1年春23日 06:10 晴")
        self.assertIn("第1年春23日", stale)
        w = parse.parse_state(stale, CALENDAR)["world"]
        self.assertEqual((w["season"], w["day"]), ("夏", 13))

    def test_stale_time_line_in_memory_block_loses(self):
        stale = FIXTURE.replace(
            "待办/目标：",
            "时间：第1年春23日 06:10（Mon），天气：晴，明天天气：雨\n待办/目标：", 1)
        w = parse.parse_state(stale, CALENDAR)["world"]
        self.assertEqual((w["season"], w["day"], w["weather"]), ("夏", 13, "雷雨"))

    def test_no_injection_input_is_unchanged(self):
        body = parse.strip_injection(FIXTURE)
        self.assertEqual(parse.strip_injection(body), body)

    def test_garbage_input_does_not_raise(self):
        for text in ("", "随便什么", "## 基本状态\n没有时间行", None):
            st = parse.parse_state(text, CALENDAR)
            self.assertTrue(st["raw"])


class CalendarTest(unittest.TestCase):
    def test_grid_has_28_cells(self):
        grid = parse.build_grid(CALENDAR, "夏", {"season": "夏", "day": 13})
        self.assertEqual(len(grid), 28)
        self.assertEqual([c["day"] for c in grid], list(range(1, 29)))

    def test_birthday_placement(self):
        grid = parse.build_grid(CALENDAR, "夏", {"season": "夏", "day": 13})
        cell = grid[12]
        self.assertTrue(cell["isToday"])
        self.assertEqual([b["name_cn"] for b in cell["birthdays"]], ["亚历克斯"])
        self.assertEqual(grid[10]["festival"]["name"], "夏威夷宴会")
        self.assertEqual(sum(1 for c in grid if c["birthdays"]), 9)

    def test_past_and_season_end(self):
        grid = parse.build_grid(CALENDAR, "夏", {"season": "夏", "day": 13})
        self.assertTrue(grid[0]["isPast"])
        self.assertFalse(grid[13]["isPast"])
        self.assertEqual([c["day"] for c in grid if c["seasonEnd"]], [28])

    def test_other_seasons_past_flags(self):
        today = {"season": "夏", "day": 13}
        self.assertTrue(all(c["isPast"] for c in parse.build_grid(CALENDAR, "春", today)))
        self.assertFalse(any(c["isPast"] for c in parse.build_grid(CALENDAR, "秋", today)))
        self.assertFalse(any(c["isToday"] for c in parse.build_grid(CALENDAR, "春", today)))

    def test_next_events_within_season(self):
        events = parse.next_events(CALENDAR, {"season": "夏", "day": 13})
        self.assertEqual([e["inDays"] for e in events], [4, 6, 7])
        self.assertEqual(events[0]["text"], "山姆 生日（夏 17）")
        self.assertEqual(events[0]["kind"], "birthday")

    def test_next_events_wrap_around(self):
        events = parse.next_events(CALENDAR, {"season": "夏", "day": 26})
        self.assertEqual([e["text"] for e in events], [
            "月光水母之舞（夏 28）",
            "潘妮 生日（秋 2）",
            "艾利欧特 生日（秋 5）",
        ])
        self.assertEqual(events[1]["inDays"], 4)

    def test_next_events_wrap_year(self):
        events = parse.next_events(CALENDAR, {"season": "冬", "day": 27}, limit=5)
        self.assertEqual(events[0]["text"], "肯特 生日（春 4）")
        self.assertEqual(events[0]["inDays"], 5)

    def test_next_events_limit_and_horizon(self):
        self.assertLessEqual(len(parse.next_events(CALENDAR, {"season": "夏", "day": 1})), 3)
        events = parse.next_events(CALENDAR, {"season": "春", "day": 1}, limit=99, horizon=14)
        self.assertTrue(all(e["inDays"] <= 14 for e in events))

    def test_build_calendar_shape(self):
        data = parse.build_calendar(CALENDAR, CROPS, FISH, "夏", {"year": 1, "season": "夏", "day": 13})
        self.assertEqual(data["daysPerSeason"], 28)
        self.assertEqual(len(data["grid"]), 28)
        self.assertTrue(data["seasonCrops"])
        self.assertTrue(data["seasonFish"])
        with self.assertRaises(ValueError):
            parse.build_calendar(CALENDAR, CROPS, FISH, "夏天", None)

    def test_calendar_without_today(self):
        data = parse.build_calendar(CALENDAR, CROPS, FISH, "春", None)
        self.assertIsNone(data["today"])
        self.assertEqual(data["nextEvents"], [])
        self.assertFalse(any(c["isToday"] or c["isPast"] for c in data["grid"]))


class CropsFishTest(unittest.TestCase):
    def test_gold_per_day_plain(self):
        crop = {"growth_days": 12, "regrows": False, "regrow_days": None,
                "seed_buy_price": 80, "harvest_sell_price": 175}
        self.assertEqual(parse.crop_gold_per_day(crop), round((175 - 80) / 12, 1))

    def test_gold_per_day_regrow_uses_regrow_days(self):
        crop = {"growth_days": 13, "regrows": True, "regrow_days": 4,
                "seed_buy_price": 80, "harvest_sell_price": 50}
        self.assertEqual(parse.crop_gold_per_day(crop), round((50 - 80) / 4, 1))

    def test_gold_per_day_null_seed_price(self):
        crop = {"growth_days": 3, "regrows": False, "regrow_days": None,
                "seed_buy_price": None, "harvest_sell_price": 35}
        self.assertEqual(parse.crop_gold_per_day(crop), round(35 / 3, 1))

    def test_gold_per_day_missing_values(self):
        self.assertIsNone(parse.crop_gold_per_day({"growth_days": 0, "harvest_sell_price": 5}))
        self.assertIsNone(parse.crop_gold_per_day({"growth_days": 5, "harvest_sell_price": None}))

    def test_season_crops_filter_and_order(self):
        rows = parse.season_crops(CROPS, "夏")
        names = {c["name"] for c in CROPS if "Summer" in c["seasons"]}
        self.assertEqual({r["name"] for r in rows}, names)
        values = [r["goldPerDay"] for r in rows if r["goldPerDay"] is not None]
        self.assertEqual(values, sorted(values, reverse=True))
        for key in ("name", "growthDays", "regrow", "regrowDays", "seedPrice", "sellPrice", "goldPerDay"):
            self.assertIn(key, rows[0])

    def test_season_fish_filter_and_weather_cn(self):
        rows = parse.season_fish(FISH, "夏")
        puffer = next(r for r in rows if r["name"] == "Pufferfish")
        self.assertEqual(puffer["weatherCn"], "晴")
        self.assertEqual(puffer["time"], "12pm – 4pm")
        self.assertEqual(puffer["difficulty"], 80)
        self.assertEqual(puffer["locations"], ["Ocean", "Ginger Island Oceans"])
        self.assertNotIn("Anchovy", [r["name"] for r in rows])

    def test_weather_cn_values(self):
        self.assertEqual(parse.weather_cn("Rainy"), "雨")
        self.assertEqual(parse.weather_cn("Any"), "不限")
        self.assertEqual(parse.weather_cn("Sunny Springwind"), "晴、春风")


class TextSourcesTest(unittest.TestCase):
    def test_mcp_plain_json(self):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {
            "content": [{"type": "text", "text": "你好"}], "isError": False}})
        text, failed = parse.mcp_result_text(parse.parse_mcp_response(body))
        self.assertEqual((text, failed), ("你好", False))

    def test_mcp_sse(self):
        payload = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {
            "content": [{"type": "text", "text": "状态"}], "isError": False}}, ensure_ascii=False)
        body = f"event: message\ndata: {payload}\n\n"
        text, failed = parse.mcp_result_text(parse.parse_mcp_response(body))
        self.assertEqual((text, failed), ("状态", False))

    def test_mcp_failure_text(self):
        msg = "失败：游戏里的内置 AI 正在运行 ..."
        body = json.dumps({"result": {"content": [{"type": "text", "text": msg}], "isError": False}},
                          ensure_ascii=False)
        text, failed = parse.mcp_result_text(parse.parse_mcp_response(body))
        self.assertTrue(failed)
        self.assertEqual(text, msg)
        self.assertTrue(parse.ai_running_from_error(text))

    def test_mcp_jsonrpc_error_and_garbage(self):
        text, failed = parse.mcp_result_text({"error": {"code": -32601, "message": "no such tool"}})
        self.assertEqual((text, failed), ("no such tool", True))
        with self.assertRaises(ValueError):
            parse.parse_mcp_response("")
        with self.assertRaises(ValueError):
            parse.parse_mcp_response("event: ping\n\n")

    def test_filter_transcript(self):
        lines = ["", "[第1年夏13日 06:10] [MCP] toggle_ai({}) → 成功"] + [f"行{i}" for i in range(40)]
        lines.append("长" * 500)
        out = parse.filter_transcript(lines, limit=30, cap=300)
        self.assertEqual(len(out), 30)
        self.assertFalse(any("toggle_ai({})" in ln for ln in out))
        self.assertEqual(len(out[-1]), 300)
        self.assertEqual(out[-2], "行39")

    def test_parse_journal_newest_first(self):
        text = "# 日志\n## 2026-11-17 10:00:00\n旧的\n\n## 2026-11-18 11:56:12\n新的\n第二行\n"
        entries = parse.parse_journal(text, limit=5)
        self.assertEqual([e["ts"] for e in entries], ["2026-11-18 11:56:12", "2026-11-17 10:00:00"])
        self.assertEqual(entries[0]["text"], "新的\n第二行")
        self.assertEqual(len(parse.parse_journal(text, limit=1)), 1)

    def test_parse_last_state(self):
        self.assertEqual(parse.parse_last_state("1年夏13日\n"), {"year": 1, "season": "夏", "day": 13})
        self.assertIsNone(parse.parse_last_state(""))

    def test_smapi_chat_filters_noise(self):
        lines = [
            "[17:03:12 INFO  ChatCommand] Player1: 你在吗 boss",
            "[17:03:15 INFO  ChatCommand] Boss: 在浇水呢",
            "[17:03:16 INFO  ChatCommand] Not a command message",
            "[17:03:17 INFO  SMAPI] Player1: 不是聊天",
        ]
        self.assertEqual(parse.parse_smapi_chat(lines, "2026-11-18"),
                         ["2026-11-18 17:03:12 Player1: 你在吗 boss", "2026-11-18 17:03:15 Boss: 在浇水呢"])

    def test_smapi_chat_dated_cross_midnight(self):
        lines = [
            "[23:55:10 INFO  ChatCommand] Player1: 睡前聊一句",
            "[00:05:20 INFO  ChatCommand] Boss: 晚安！",
        ]
        self.assertEqual(
            parse.parse_smapi_chat_dated(lines, "2026-12-22"),
            ["2026-12-21 23:55:10 Player1: 睡前聊一句", "2026-12-22 00:05:20 Boss: 晚安！"],
        )

    def test_smapi_chat_dated_header_cross_midnight_no_post_midnight_chat(self):
        lines = [
            "[13:53:01 TRACE SMAPI] Log started at 2026-12-21T05:53:01 UTC",
            "[23:41:02 INFO  ChatCommand] Boss：Player1，汇报一下：战斗精通奖励还没领到。",
            "[23:52:08 INFO  ChatCommand] Player1：这里就是精通山东",
            "[02:12:40 TRACE SMAPI] Game loader done.",
        ]
        res = parse.parse_smapi_chat_dated(lines, "2026-12-22", end_sec=2 * 3600 + 12 * 60 + 57)
        self.assertEqual(res, [
            "2026-12-21 23:41:02 Boss: Player1，汇报一下：战斗精通奖励还没领到。",
            "2026-12-21 23:52:08 Player1: 这里就是精通山东",
        ])

    def test_smapi_chat_dated_multiline_and_fallback_end_sec(self):
        lines = [
            "[23:51:12 INFO  ChatCommand] Boss：Player1，早上好。昨天战斗精通奖励没领到：claim_mastery 从农舍/农场/森林/山地/铁路都报「找不到通往 ",
            "MasteryCave 的路线」。",
            "[23:51:12 DEBUG ChatCommand] Not a command message",
            "[02:12:40 TRACE SMAPI] Game loader done.",
        ]
        res = parse.parse_smapi_chat_dated(lines, "2026-12-22", end_sec=2 * 3600 + 12 * 60 + 40)
        self.assertEqual(res, [
            "2026-12-21 23:51:12 Boss: Player1，早上好。昨天战斗精通奖励没领到：claim_mastery 从农舍/农场/森林/山地/铁路都报「找不到通往MasteryCave 的路线」。",
        ])

    def test_list_chat_dates_excludes_empty_smapi_and_dedup_prefers_full_message(self):
        with tempfile.TemporaryDirectory() as td:
            done_dir = os.path.join(td, "chat-logs", "done")
            err_dir = os.path.join(td, "ErrorLogs")
            os.makedirs(done_dir, exist_ok=True)
            os.makedirs(err_dir, exist_ok=True)
            with open(os.path.join(done_dir, "chat-2026-12-21.log"), "w", encoding="utf-8") as f:
                f.write("2026-12-21 23:51:12 Boss：Player1，早上好。昨天战斗精通奖励没领到：claim_mastery 从农舍/农场/森林/山地/铁路都报「找不到通往\n")
            smapi_latest = os.path.join(err_dir, "SMAPI-latest.txt")
            with open(smapi_latest, "w", encoding="utf-8") as f:
                f.write("[10:46:38 TRACE SMAPI] Log started at 2026-12-23T02:46:38 UTC\n[10:47:08 INFO  ChatCommand] > The host is in automatic mode!\n")
            with open(os.path.join(err_dir, "chat-src-20261222-102346.txt"), "w", encoding="utf-8") as f:
                f.write(
                    "[13:53:01 TRACE SMAPI] Log started at 2026-12-21T05:53:01 UTC\n"
                    "[23:51:12 INFO  ChatCommand] Boss：Player1，早上好。昨天战斗精通奖励没领到：claim_mastery 从农舍/农场/森林/山地/铁路都报「找不到通往 \n"
                    "MasteryCave 的路线」。\n"
                )
            sources._SMAPI_CHAT_CACHE.clear()
            self.assertEqual(sources.list_chat_dates(td, smapi_latest), ["2026-12-21"])
            lines = sources.read_chat_log(td, "2026-12-21", smapi_latest)
            self.assertEqual(len(lines), 1)
            self.assertIn("MasteryCave 的路线", lines[0])

    def test_parse_transcript_chats_and_recovery(self):
        tlines = [
            "=== PROMPT ===",
            '[第4年秋12日 08:30] say({"text": "旧提示词回显"}) → 成功：说了：旧提示词回显',
            "请简短说明判断和计划，然后调用工具行动。",
            '[第4年秋12日 09:00] say({"text": "还没去过呢Player1～"}) → 成功：说了：还没去过呢Player1～ 💬 Player1对你说：精通山洞',
            '[第4年秋12日 13:00] say({"text": "好嘞Player1，我就在森林等你"}) → 成功：说了：好嘞Player1，我就在森林等你',
        ]
        parsed = parse.parse_transcript_chats(tlines)
        self.assertEqual(parsed, [
            ("第4年秋12日", 540, "[第4年秋12日 09:00]", "Boss", "还没去过呢Player1～"),
            ("第4年秋12日", 540, "[第4年秋12日 09:00]", "Player1", "精通山洞"),
            ("第4年秋12日", 780, "[第4年秋12日 13:00]", "Boss", "好嘞Player1，我就在森林等你"),
        ])

        with tempfile.TemporaryDirectory() as td:
            done_dir = os.path.join(td, "chat-logs", "done")
            mod_dir = os.path.join(td, "mod_logs")
            os.makedirs(done_dir, exist_ok=True)
            os.makedirs(mod_dir, exist_ok=True)
            with open(os.path.join(done_dir, "chat-2026-12-20.log"), "w", encoding="utf-8") as f:
                f.write("2026-12-20 23:47:06 [第4年秋12日 09:00] Player1: 精通山洞\n")
                f.write("2026-12-20 23:50:17 [第4年秋12日 13:30] Player1: 来找我吧，我在山洞门口\n")
            with open(os.path.join(mod_dir, "transcript-20261220-105929.log"), "w", encoding="utf-8") as f:
                f.write("\n".join(tlines) + "\n")
            sources._TRANSCRIPT_CHAT_CACHE.clear()
            lines = sources.read_chat_log(td, "2026-12-20", mod_log_dir=mod_dir)
            self.assertEqual(len(lines), 4)
            self.assertIn("Boss: 还没去过呢Player1～", lines[0])
            self.assertIn("Player1: 精通山洞", lines[1])
            self.assertIn("Boss: 好嘞Player1，我就在森林等你", lines[2])
            self.assertIn("Player1: 来找我吧，我在山洞门口", lines[3])

    def test_split_instructions(self):
        extra = "多人服务器规则：xxx\n\n【你记得的事（更新于 2026-11-18 11:56:12）】\n记忆"
        self.assertEqual(parse.split_instructions(extra), "多人服务器规则：xxx")
        self.assertEqual(parse.split_instructions(""), "")


class ChineseWikiAndV2Test(unittest.TestCase):
    def test_all_crops_translated(self):
        for c in CROPS:
            self.assertIn(c["name"], parse.CROP_CN, f"missing crop CN: {c['name']}")
        rows = parse.season_crops(CROPS, "春")
        self.assertTrue(all(r["nameCn"] != r["name"] for r in rows))

    def test_all_fish_and_locations_translated(self):
        for f in FISH:
            self.assertIn(f["name"], parse.FISH_CN, f"missing fish CN: {f['name']}")
            for loc in f.get("locations") or []:
                self.assertIn(loc, parse.LOCATION_CN, f"missing loc CN: {loc}")
        rows = parse.season_fish(FISH, "夏")
        puffer = next(r for r in rows if r["name"] == "Pufferfish")
        self.assertEqual(puffer["nameCn"], "河豚")
        self.assertEqual(puffer["timeCn"], "12:00–16:00")
        self.assertEqual(puffer["locationsCn"], ["海洋", "姜岛海洋"])

    def test_time_cn_variants(self):
        self.assertEqual(parse.time_cn("Anytime"), "全天")
        self.assertEqual(parse.time_cn("6am – 11am 6pm – 2am"), "06:00–11:00 / 18:00–02:00")

    def test_parse_thought_events_skips_prompt(self):
        lines = [
            "=== PROMPT ===",
            "[第2年冬10日 06:10] 想法：旧回显",
            "请简短说明判断和计划，然后调用工具行动。",
            "[第2年冬11日 08:00] 想法：先浇水",
            "[第2年冬11日 08:10] say({\"text\":\"收到\"}) → 成功：说了：收到",
            "[第2年冬11日 08:20] dialogue({}) → 失败：现在没有对话框",
            "[第2年冬11日 08:30] water_crops({}) → 成功：浇了 5 株",
        ]
        evs = parse.parse_thought_events(lines, limit=20)
        self.assertEqual([e["kind"] for e in evs], ["thought", "chat", "fail", "action"])
        self.assertEqual(evs[0]["text"], "先浇水")

    def test_state_v2_fields(self):
        st = parse.parse_state(FIXTURE, CALENDAR)
        self.assertEqual(st["world"]["weekdayCn"], "周六")
        self.assertEqual(st["world"]["locationCn"], "农舍")
        self.assertIn(st["companionMode"], ("hybrid", "command", "solo"))

    def test_read_chat_log_merges_done_and_active(self):
        with tempfile.TemporaryDirectory() as td:
            done_dir = os.path.join(td, "chat-logs", "done")
            active_dir = os.path.join(td, "chat-logs")
            os.makedirs(done_dir, exist_ok=True)
            with open(os.path.join(done_dir, "chat-2026-12-07.log"), "w", encoding="utf-8") as f:
                f.write("2026-12-07 20:00:00 Player1: 第一句\n2026-12-07 20:01:00 Boss: 收到\n")
            with open(os.path.join(active_dir, "chat-2026-12-07.log"), "w", encoding="utf-8") as f:
                f.write("2026-12-07 20:01:00 Boss: 收到\n2026-12-07 20:05:00 Player1: 第二句\n")
            lines = sources.read_chat_log(td, "2026-12-07")
            self.assertEqual(lines, [
                "2026-12-07 20:00:00 Player1: 第一句",
                "2026-12-07 20:01:00 Boss: 收到",
                "2026-12-07 20:05:00 Player1: 第二句",
            ])


if __name__ == "__main__":
    unittest.main()
