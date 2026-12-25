import os
import sys
import tempfile
import time
import unittest
from http import HTTPStatus
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.dirname(HERE)
sys.path.insert(0, DASH)

import server  # noqa: E402
import sources  # noqa: E402


class SourcesSaveAndLogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_list_saves_filters_and_sorts_by_mtime(self):
        missing = os.path.join(self.tmp.name, "nope")
        self.assertEqual(sources.list_saves(missing), [])

        old_dir = os.path.join(self.tmp.name, "OldFarm_111")
        new_dir = os.path.join(self.tmp.name, "MyFarm_123456789")
        junk_dir = os.path.join(self.tmp.name, "NotASave")
        os.makedirs(old_dir)
        os.makedirs(new_dir)
        os.makedirs(junk_dir)
        with open(os.path.join(self.tmp.name, "some_file.txt"), "w", encoding="utf-8") as f:
            f.write("x")

        old_info = os.path.join(old_dir, "SaveGameInfo")
        new_info = os.path.join(new_dir, "SaveGameInfo")
        with open(old_info, "w", encoding="utf-8") as f:
            f.write("old")
        with open(new_info, "w", encoding="utf-8") as f:
            f.write("new")
        os.utime(old_info, (1000, 1000))
        os.utime(new_info, (2000, 2000))

        self.assertEqual(sources.list_saves(self.tmp.name), ["MyFarm_123456789", "OldFarm_111"])

    def test_read_lines_from_offset_and_truncation(self):
        log_path = os.path.join(self.tmp.name, "SMAPI-latest.txt")
        with open(log_path, "wb") as f:
            f.write(b"line1\nline2\n")
        off = sources.file_size(log_path)
        with open(log_path, "ab") as f:
            f.write(b"line3\r\n\nline4\n")
        self.assertEqual(sources.read_lines_from(log_path, off), ["line3", "line4"])

        # Simulate log rotation / truncation (offset > current size)
        with open(log_path, "wb") as f:
            f.write(b"fresh1\nfresh2\n")
        self.assertEqual(sources.read_lines_from(log_path, 999999), ["fresh1", "fresh2"])


class ConsoleAndReloadApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saves_dir = os.path.join(self.tmp.name, "Saves")
        self.save_dir = os.path.join(self.saves_dir, "MyFarm_123456789")
        os.makedirs(self.save_dir)
        with open(os.path.join(self.save_dir, "SaveGameInfo"), "w", encoding="utf-8") as f:
            f.write("<SaveGameInfo />")
        self.smapi_log = os.path.join(self.tmp.name, "SMAPI-latest.txt")
        with open(self.smapi_log, "w", encoding="utf-8") as f:
            f.write("[00:00:00 INFO  SMAPI] ready\n")

        self.cfg = sources.Config({
            "DASHBOARD_PASSWORD": "secret",
            "MEM_DIR": self.tmp.name,
            "SAVES_DIR": self.saves_dir,
            "SMAPI_LOG": self.smapi_log,
            "FIFO": os.path.join(self.tmp.name, "smapi-fifo"),
        })
        self.app = server.App(self.cfg)

    def tearDown(self):
        self.tmp.cleanup()

    def test_api_console_rejects_empty_and_tgz_load_save(self):
        status, data = self.app.api_console({"cmd": "ServerCMD.load_save"})
        self.assertEqual(status, HTTPStatus.BAD_REQUEST)
        self.assertFalse(data["ok"])
        self.assertIn("MyFarm_123456789", data["error"])

        status, data = self.app.api_console({"cmd": "ServerCMD.load_save stardew-saves-20261220-220000.tgz"})
        self.assertEqual(status, HTTPStatus.BAD_REQUEST)
        self.assertFalse(data["ok"])
        self.assertIn(".tgz", data["error"])
        self.assertIn("MyFarm_123456789", data["error"])

    def test_api_console_captures_smapi_reply(self):
        def fake_fifo(_path, cmd):
            with open(self.smapi_log, "a", encoding="utf-8") as f:
                f.write(f"[23:25:58 INFO  SMAPI] $>{cmd}\n")
                f.write("[23:25:58 INFO  ServerCMD] Loading Save: MyFarm_123456789\n")

        with mock.patch("sources.fifo_write", side_effect=fake_fifo), \
             mock.patch("server.time.sleep"):
            status, data = self.app.api_console({"cmd": "ServerCMD.load_save MyFarm_123456789"})

        self.assertEqual(status, HTTPStatus.OK)
        self.assertTrue(data["ok"])
        self.assertEqual(data["reply"], ["[23:25:58 INFO  ServerCMD] Loading Save: MyFarm_123456789"])

    def test_api_reload_default_save_and_sequence(self):
        sent = []

        def fake_fifo(_path, cmd):
            sent.append(cmd)
            if cmd.startswith("ServerCMD.load_save "):
                with open(self.smapi_log, "a", encoding="utf-8") as f:
                    f.write(f"[23:26:00 INFO  SMAPI] $>{cmd}\n")
                    f.write("[23:26:00 INFO  ServerCMD] Loading Save: MyFarm_123456789\n")

        with mock.patch("sources.fifo_write", side_effect=fake_fifo), \
             mock.patch("server.time.sleep"):
            status, data = self.app.api_reload({})

        self.assertEqual(status, HTTPStatus.OK)
        self.assertTrue(data["ok"])
        self.assertEqual(data["save"], "MyFarm_123456789")
        self.assertEqual(sent, [
            "alos.powersave off",
            "ServerCMD.set_multiplayermode 2",
            "ServerCMD.load_save MyFarm_123456789",
        ])
        self.assertIn("[23:26:00 INFO  ServerCMD] Loading Save: MyFarm_123456789", data["reply"])

    def test_api_reload_rejects_bad_save_and_conflict(self):
        for bad in ("../etc", "no_such_save", "a/b"):
            status, data = self.app.api_reload({"save": bad})
            self.assertEqual(status, HTTPStatus.BAD_REQUEST)
            self.assertFalse(data["ok"])

        self.assertTrue(self.app._reload_lock.acquire(blocking=False))
        try:
            status, data = self.app.api_reload({})
            self.assertEqual(status, HTTPStatus.CONFLICT)
            self.assertFalse(data["ok"])
        finally:
            self.app._reload_lock.release()

    def test_resolve_backup_path_and_download_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            valid = os.path.join(tmp, "stardew-saves-20261223-120000.tgz")
            with open(valid, "wb") as f:
                f.write(b"\x1f\x8b\x08\x00test")
            self.assertEqual(sources.resolve_backup_path(tmp, "stardew-saves-20261223-120000.tgz"), os.path.realpath(valid))
            for bad in ("../etc/passwd", "stardew-saves-20261223-999999.tgz", "other.tgz", ""):
                self.assertIsNone(sources.resolve_backup_path(tmp, bad))

    def test_guest_and_admin_rbac_sessions(self):
        st_g, d_g = self.app.api_login("127.0.0.1", {"guest": True})
        self.assertEqual(st_g, HTTPStatus.OK)
        self.assertEqual(d_g["role"], "guest")
        tok_g = self.app.new_session("guest")
        self.assertEqual(self.app.session_role(tok_g), "guest")
        self.assertTrue(self.app.valid_session(tok_g))
        self.assertEqual(self.app.api_health("guest")[1]["role"], "guest")

        tok_a = self.app.new_session("admin")
        self.assertEqual(self.app.session_role(tok_a), "admin")


if __name__ == "__main__":
    unittest.main()
