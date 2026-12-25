import importlib.util
from pathlib import Path
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SEC_PROBE = REPO_ROOT / "secretary" / "state_probe.py"
SUP_PROBE = REPO_ROOT / "supervisor" / "state_probe.py"


def load_probe(path: Path):
    spec = importlib.util.spec_from_file_location("state_probe_mod", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestStateProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = load_probe(SEC_PROBE)

    def test_secretary_and_supervisor_probes_identical(self):
        self.assertEqual(SEC_PROBE.read_bytes(), SUP_PROBE.read_bytes())

    def test_extra_instructions_do_not_trigger_false_positives(self):
        state = (
            "【玩家的额外要求】\n"
            "- 夏27 23:30 已上床等其他玩家\n"
            "- 你在节日里别乱跑，联机中，其他玩家：示例\n"
            "\n"
            "## 基本状态\n"
            "时间：第4年秋3日 08:10（Wed），天气：晴，明天天气：晴\n"
            "金钱：10000g  体力：270/270\n"
            "联机中，现在只有你在线\n"
            "\n"
            "## 当前界面\n"
            "无（可以自由行动）\n"
            "\n"
            "## 位置\n"
            "地点：Farm（农场）\n"
            "联机中，其他玩家：假文本\n"
        )
        f = self.probe.parse_probe_fields(state, "内置 AI 已停止")
        self.assertEqual(f["players"], "0")
        self.assertEqual(f["ai"], "0")
        self.assertEqual(f["time"], "08:10")
        self.assertEqual(f["day"], "3")
        self.assertEqual(f["season"], "秋")
        self.assertEqual(f["menu"], "0")
        self.assertEqual(f["fest"], "0")

    def test_real_online_player_detected(self):
        state = (
            "## 基本状态\n"
            "时间：第4年春13日 09:20（Sat），天气：晴\n"
            "联机中，其他玩家：Player1在 Farm (10,12)\n"
            "\n"
            "## 当前界面\n"
            "无（可以自由行动）\n"
            "\n"
            "## 位置\n"
            "地点：Farm\n"
        )
        f = self.probe.parse_probe_fields(state, "内置 AI 正在运行")
        self.assertEqual(f["players"], "1")
        self.assertEqual(f["ai"], "1")
        self.assertEqual(f["season"], "春")
        self.assertEqual(f["day"], "13")
        self.assertEqual(f["time"], "09:20")
        self.assertEqual(f["fest"], "0")

    def test_all_seasons_and_midnight_time_parsing(self):
        cases = [
            ("时间：第4年春1日 06:10（Mon），天气：晴", "春", "1", "06:10"),
            ("时间：第4年夏28日 00:00(次日)（Sun），天气：晴", "夏", "28", "00:00"),
            ("时间：第4年秋27日 22:10（Sat），天气：晴", "秋", "27", "22:10"),
            ("时间：第4年冬8日 10:30（Mon），天气：雪", "冬", "8", "10:30"),
        ]
        for line, exp_season, exp_day, exp_time in cases:
            with self.subTest(line=line):
                state = (
                    "## 基本状态\n"
                    f"{line}\n"
                    "联机中，现在只有你在线\n"
                    "## 当前界面\n"
                    "无（可以自由行动）\n"
                )
                f = self.probe.parse_probe_fields(state, "已停止")
                self.assertEqual(f["season"], exp_season)
                self.assertEqual(f["day"], exp_day)
                self.assertEqual(f["time"], exp_time)

    def test_festival_markers_detected(self):
        markers = [
            "你正在节日里：时间不走",
            "你在节日里：时间停止",
            "节日主活动进行中：用 festival start 接着参加",
            "【节日主活动已经开始了】马上用 festival start 加入",
            "正在等：所有玩家都走到节日才会开始",
            "正在等：所有玩家都同意才能离开节日",
        ]
        for text in markers:
            with self.subTest(text=text):
                state = (
                    "## 基本状态\n"
                    "时间：第4年夏28日 22:10（Sun），天气：晴\n"
                    "联机中，其他玩家：Player1在 Beach (12,30)\n"
                    "## 当前界面\n"
                    f"{text}\n"
                )
                f = self.probe.parse_probe_fields(state, "正在运行")
                self.assertEqual(f["fest"], "1")
                self.assertEqual(f["menu"], "1")


if __name__ == "__main__":
    unittest.main()
