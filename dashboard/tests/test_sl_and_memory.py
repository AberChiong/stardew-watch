import os
import sys
import tarfile
import tempfile
import unittest
from http import HTTPStatus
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


class SlStorageAndApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mem_dir = os.path.join(self.tmp.name, "mem")
        self.saves_dir = os.path.join(self.tmp.name, "Saves")
        self.save_dir = os.path.join(self.saves_dir, "MyFarm_123456789")
        os.makedirs(self.mem_dir, exist_ok=True)
        os.makedirs(self.save_dir, exist_ok=True)
        self.smapi_log = os.path.join(self.tmp.name, "SMAPI-latest.txt")
        with open(self.smapi_log, "w", encoding="utf-8") as f:
            f.write("[00:00:00 INFO  SMAPI] ready\n")
        self._write_save("day17", year=4, season="fall", day=17)
        self.cfg = sources.Config({
            "DASHBOARD_PASSWORD": "secret",
            "MEM_DIR": self.mem_dir,
            "SAVES_DIR": self.saves_dir,
            "SMAPI_LOG": self.smapi_log,
            "FIFO": os.path.join(self.tmp.name, "smapi-fifo"),
        })
        self.app = server.App(self.cfg)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_save(self, marker, year=4, season="fall", day=17):
        with open(os.path.join(self.save_dir, "SaveGameInfo"), "w", encoding="utf-8") as f:
            f.write(
                f"<Farmer><year>{year}</year><currentSeason>{season}</currentSeason>"
                f"<dayOfMonth>{day}</dayOfMonth><marker>{marker}</marker></Farmer>"
            )
        with open(os.path.join(self.save_dir, "MyFarm_123456789"), "w", encoding="utf-8") as f:
            f.write(f"<SaveGame>{marker}</SaveGame>")

    def test_read_save_game_day_and_is_mid_save(self):
        self.assertEqual(sources.read_save_game_day(self.saves_dir, "MyFarm_123456789"), "4年秋17日")
        self.assertFalse(sources.is_mid_save(self.smapi_log))

        with open(self.smapi_log, "a", encoding="utf-8") as f:
            f.write("[01:00:00 TRACE SMAPI] Context: before save.\n")
        self.assertTrue(sources.is_mid_save(self.smapi_log))

        with open(self.smapi_log, "a", encoding="utf-8") as f:
            f.write("[01:00:05 TRACE SMAPI] Context: after save, starting fall 18 Y4.\n")
        self.assertFalse(sources.is_mid_save(self.smapi_log))

    def test_create_sl_slot_pruning_limits(self):
        for i in range(12):
            entry, slots = sources.create_sl_slot(
                self.mem_dir, self.saves_dir, "MyFarm_123456789", note=f"manual-{i}", auto=False
            )
            self.assertTrue(entry["id"].startswith("sl-"))
        manual = [s for s in slots if not s.get("auto")]
        self.assertEqual(len(manual), sources.SL_MAX_MANUAL)

        for i in range(5):
            _, slots = sources.create_sl_slot(
                self.mem_dir, self.saves_dir, "MyFarm_123456789", note=f"auto-{i}", auto=True
            )
        auto_slots = [s for s in slots if s.get("auto")]
        self.assertEqual(len(auto_slots), sources.SL_MAX_AUTO)
        self.assertEqual(len([s for s in slots if not s.get("auto")]), sources.SL_MAX_MANUAL)

    def test_restore_rejects_unsafe_tar_member(self):
        entry, _ = sources.create_sl_slot(
            self.mem_dir, self.saves_dir, "MyFarm_123456789", note="bad-tar", auto=False
        )
        arc_path = os.path.join(sources.sl_dir(self.mem_dir), entry["file"])
        evil_file = os.path.join(self.tmp.name, "evil.txt")
        with open(evil_file, "w", encoding="utf-8") as f:
            f.write("oops")
        with tarfile.open(arc_path, "w:gz") as tf:
            tf.add(evil_file, arcname="../escape.txt")

        with self.assertRaises(sources.SourceError):
            sources.restore_sl_slot(self.mem_dir, self.saves_dir, entry["id"])

    def test_api_sl_save_load_delete_and_mid_save_guard(self):
        st, lst = self.app.api_sl_list()
        self.assertEqual(st, HTTPStatus.OK)
        self.assertEqual(lst["saveDay"], "4年秋17日")

        st, saved = self.app.api_sl_save({"note": "下矿前"})
        self.assertEqual(st, HTTPStatus.OK)
        slot_id = saved["slot"]["id"]

        # Advance live save to day 18
        self._write_save("day18", year=4, season="fall", day=18)

        # Mid-save blocks both save and load with 409
        with open(self.smapi_log, "a", encoding="utf-8") as f:
            f.write("[01:10:00 TRACE SMAPI] Context: before save.\n")
        st_busy_save, _ = self.app.api_sl_save({"note": "busy"})
        st_busy_load, _ = self.app.api_sl_load({"id": slot_id})
        self.assertEqual(st_busy_save, HTTPStatus.CONFLICT)
        self.assertEqual(st_busy_load, HTTPStatus.CONFLICT)

        with open(self.smapi_log, "a", encoding="utf-8") as f:
            f.write("[01:10:05 TRACE SMAPI] Context: after save, starting fall 18 Y4.\n")

        sent = []

        def fake_fifo(_path, cmd):
            sent.append(cmd)
            if cmd.startswith("ServerCMD.load_save "):
                with open(self.smapi_log, "a", encoding="utf-8") as f:
                    f.write(f"[01:11:00 INFO  SMAPI] $>{cmd}\n")
                    f.write("[01:11:00 INFO  ServerCMD] Loading Save: MyFarm_123456789\n")

        with mock.patch("sources.fifo_write", side_effect=fake_fifo), \
             mock.patch("server.time.sleep"):
            st, loaded = self.app.api_sl_load({"id": slot_id})

        self.assertEqual(st, HTTPStatus.OK)
        self.assertTrue(loaded["ok"])
        self.assertTrue(loaded["backup"]["auto"])
        self.assertEqual(loaded["backup"]["gameDay"], "4年秋18日")
        # Live save restored back to day 17
        self.assertEqual(sources.read_save_game_day(self.saves_dir, "MyFarm_123456789"), "4年秋17日")
        self.assertEqual(sent, [
            "alos.powersave off",
            "ServerCMD.set_multiplayermode 2",
            "ServerCMD.load_save MyFarm_123456789",
        ])

        st, deleted = self.app.api_sl_delete({"id": slot_id})
        self.assertEqual(st, HTTPStatus.OK)
        self.assertFalse(any(s["id"] == slot_id for s in deleted["slots"]))


class SecretaryMemoryDedupTest(unittest.TestCase):
    def test_prune_mem_limits_filters_and_cross_section_dedup(self):
        raw = {
            "facts": [
                "MyFarm 联机存档：和Player1、Player2 一起玩，五项技能已全部满级",
                "现金约 167.6 万 g（1675622g）",
                "温室当前无作物；农场露地也无作物",
                "博物馆已捐 92/95 件，还差 3 件满捐；树懒骨架（中）（右）存在农舍附近箱子",
                "农场分类大箱：下矿楼梯/备用物资在 (65,31)",
                "威利的船已修好，姜岛西有老虎史莱姆群",
                "已读过《价格目录》等书，书商每季 7 日、19 日、25 日到镇上",
                "事实7",
                "事实8",
                "事实9",
                "事实10",
            ],
            "prefs": [
                "已同意、已批准的事不要再反复申请或追问确认，尽快执行",
                "较大开支或升级工具前先在面板申请批准，所有玩家均可审批",
                "农场公共箱由 Boss 分类管理",
                "下矿时不允许吃彩虹棒棒糖（玩家新规），改用生命药水/海藻汤/牛奶回血",
                "下矿不许吃彩虹棒棒糖，改喝牛奶或海藻汤",
                "农场正在做工匠制品转型，收获的作物、动物产品先不出货，等玩家支配",
            ],
            "todos": [
                {
                    "text": "完成齐先生的挑战：到达头骨山洞第 25 层（已备好楼梯x25）",
                    "kind": "goal",
                    "done_when": "任务栏「齐先生的挑战」显示完成",
                    "ttl_days": 7,
                }
            ],
            "notes": [
                "博物馆还差 3 件满捐；树懒骨架（中）（右）在农舍附近箱子里，若尚未捐出记得带去",
                "下矿用楼梯和炸弹已备在 (65,31) 的箱子，缺了就回那里取",
                "去姜岛西浇水/干活前先备好武器和回血食物，遇到老虎史莱姆生命低就撤退",
                "书款额度还剩 5000g，可直接买《樵夫周刊》，不用再申请",
                "背包只剩 2 个空位",
            ],
        }
        cleaned = secretary.prune_mem(raw, cur_day_str="4年秋17日", old_mem={}, player_chat="加油", actions_text="")

        self.assertLessEqual(len(cleaned["facts"]), 8)
        self.assertLessEqual(len(cleaned["prefs"]), 6)
        self.assertLessEqual(len(cleaned["notes"]), 5)

        facts_joined = "\n".join(cleaned["facts"])
        self.assertNotIn("1675622g", facts_joined)
        self.assertNotIn("温室当前无作物", facts_joined)

        prefs_joined = "\n".join(cleaned["prefs"])
        self.assertNotIn("已同意、已批准", prefs_joined)
        self.assertNotIn("所有玩家均可审批", prefs_joined)
        self.assertNotIn("农场公共箱由 Boss 分类管理", prefs_joined)
        # Similar rainbow lollipop prefs collapsed to 1
        self.assertEqual(sum("彩虹棒棒糖" in p for p in cleaned["prefs"]), 1)

        notes_joined = "\n".join(cleaned["notes"])
        # Cross-section duplicates removed from notes
        self.assertNotIn("博物馆", notes_joined)
        self.assertNotIn("(65,31)", notes_joined)
        # Transient note dropped
        self.assertNotIn("背包只剩", notes_joined)
        # Genuine actionable note kept
        self.assertIn("5000g", notes_joined)


if __name__ == "__main__":
    unittest.main()
