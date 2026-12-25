import os
import sys
import tempfile
import unittest
from http import HTTPStatus

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.dirname(HERE)
sys.path.insert(0, DASH)

import server  # noqa: E402
import sources  # noqa: E402


class FarmDraftsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mem_dir = os.path.join(self.tmp.name, "mem")
        os.makedirs(self.mem_dir, exist_ok=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_drafts_crud_and_sanitization(self):
        d0 = sources.load_farm_drafts(self.mem_dir)
        self.assertEqual(d0["drafts"], [])

        saved, all_d = sources.save_farm_draft(self.mem_dir, {
            "name": "四角酿酒区",
            "location": "Farm",
            "buildings": [
                {"uid": "b1", "type": "Junimo Hut", "name": "祝尼魔屋", "x": 20, "y": 20, "w": 3, "h": 2, "fixed": False},
                {"type": "", "x": 1, "y": 1},  # invalid type ignored
            ],
            "tiles": {
                "10,10": "crop",
                "11,10": "sprinkler_3",
                "12,10": "invalid_tile",  # ignored
                "999,1": "crop",          # out of bounds ignored
            },
        })
        self.assertTrue(saved["id"].startswith("draft-"))
        self.assertEqual(len(saved["buildings"]), 1)
        self.assertEqual(saved["tiles"], {"10,10": "crop", "11,10": "sprinkler_3"})
        self.assertEqual(len(all_d), 1)

        # Update existing draft with layer-separated ground + objects (artisan machines & crops)
        updated, all_d2 = sources.save_farm_draft(self.mem_dir, {
            "id": saved["id"],
            "name": "四角酿酒区 v2",
            "location": "IslandWest",
            "buildings": [],
            "ground": {"5,5": "crop", "6,5": "path", "7,5": "tree", "8,5": "fruit_tree", "9,5": "grass", "999,1": "crop"},
            "objects": {"5,5": "crop_ancient", "6,5": "keg", "7,5": "workbench", "8,5": "invalid_obj"},
        })
        self.assertEqual(updated["id"], saved["id"])
        self.assertEqual(updated["location"], "IslandWest")
        self.assertEqual(updated["ground"], {"5,5": "crop", "6,5": "path", "7,5": "tree", "8,5": "fruit_tree", "9,5": "grass"})
        self.assertEqual(updated["objects"], {"5,5": "crop_ancient", "6,5": "keg", "7,5": "workbench"})
        self.assertEqual(len(all_d2), 1)
        # Legacy tiles auto-split verification
        self.assertEqual(saved["ground"], {"10,10": "crop"})
        self.assertEqual(saved["objects"], {"11,10": "sprinkler_3"})

        # Delete
        ok, rem = sources.delete_farm_draft(self.mem_dir, saved["id"])
        self.assertTrue(ok)
        self.assertEqual(rem, [])
        ok2, _ = sources.delete_farm_draft(self.mem_dir, "nonexistent")
        self.assertFalse(ok2)

    def test_drafts_cap_at_20(self):
        for i in range(25):
            sources.save_farm_draft(self.mem_dir, {"id": f"d-{i}", "name": f"草图{i}", "tiles": {}})
        all_d = sources.load_farm_drafts(self.mem_dir)["drafts"]
        self.assertEqual(len(all_d), sources.FARM_DRAFTS_MAX)

    def test_app_endpoints_and_static_registration(self):
        self.assertIn("/static/farm_draft.js", server.STATIC_FILES)
        self.assertTrue(os.path.isfile(os.path.join(DASH, "static", "farm_draft.js")))

        cfg = sources.Config({"MEM_DIR": self.mem_dir, "DASHBOARD_PASSWORD": "test"})
        app = server.App(cfg)
        st, g0 = app.api_farm_drafts_get()
        self.assertEqual(st, HTTPStatus.OK)
        self.assertEqual(g0["drafts"], [])

        st, p1 = app.api_farm_drafts_post({"name": "测试", "location": "Farm", "tiles": {"1,1": "crop"}})
        self.assertEqual(st, HTTPStatus.OK)
        did = p1["draft"]["id"]

        st, g1 = app.api_farm_drafts_get()
        self.assertEqual(len(g1["drafts"]), 1)

        st, d1 = app.api_farm_drafts_delete({"id": did})
        self.assertEqual(st, HTTPStatus.OK)
        self.assertEqual(d1["drafts"], [])


if __name__ == "__main__":
    unittest.main()
