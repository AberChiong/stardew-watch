import json
import os
import sys
import tempfile
import unittest
from http import HTTPStatus
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.dirname(HERE)
sys.path.insert(0, DASH)

import server  # noqa: E402
import sources  # noqa: E402


class StorageV3Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mem_dir = os.path.join(self.tmp.name, "mem")
        self.saves_dir = os.path.join(self.tmp.name, "Saves")
        self.save_dir = os.path.join(self.saves_dir, "TestFarm_123456")
        os.makedirs(self.mem_dir)
        os.makedirs(self.save_dir)
        with open(os.path.join(self.save_dir, "SaveGameInfo"), "w", encoding="utf-8") as f:
            f.write("<Farmer><year>4</year><currentSeason>fall</currentSeason><dayOfMonth>26</dayOfMonth></Farmer>")

        xml = """<?xml version="1.0" encoding="utf-8"?>
<SaveGame xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <locations>
    <GameLocation xsi:type="Farm">
      <name>Farm</name>
      <buildings>
        <Building>
          <buildingType>Barn</buildingType>
          <tileX>20</tileX><tileY>15</tileY><tilesWide>7</tilesWide><tilesHigh>4</tilesHigh>
        </Building>
      </buildings>
      <terrainFeatures>
        <item>
          <key><Vector2><X>10</X><Y>10</Y></Vector2></key>
          <value><TerrainFeature xsi:type="HoeDirt" /></value>
        </item>
        <item>
          <key><Vector2><X>11</X><Y>10</Y></Vector2></key>
          <value><TerrainFeature xsi:type="Tree" /></value>
        </item>
        <item>
          <key><Vector2><X>12</X><Y>10</Y></Vector2></key>
          <value><TerrainFeature xsi:type="FruitTree" /></value>
        </item>
      </terrainFeatures>
      <objects>
        <item>
          <key><Vector2><X>61</X><Y>25</Y></Vector2></key>
          <value>
            <Object xsi:type="Chest">
              <SpecialChestType>BigChest</SpecialChestType>
              <giftbox>false</giftbox>
              <playerChoiceColor><R>85</R><G>85</G><B>255</B><A>255</A></playerChoiceColor>
              <modData>
                <item><key><string>stardew-watch/chestId</string></key><value><string>chest-fish-1</string></value></item>
              </modData>
              <items>
                <Item><QualifiedItemId>(O)129</QualifiedItemId><name>Tuna</name><stack>3</stack><quality>2</quality></Item>
              </items>
            </Object>
          </value>
        </item>
        <item>
          <key><Vector2><X>63</X><Y>25</Y></Vector2></key>
          <value>
            <Object xsi:type="Chest">
              <SpecialChestType>None</SpecialChestType>
              <giftbox>false</giftbox>
              <playerChoiceColor><R>85</R><G>85</G><B>255</B><A>255</A></playerChoiceColor>
              <items />
            </Object>
          </value>
        </item>
      </objects>
    </GameLocation>
    <GameLocation xsi:type="IslandWest">
      <name>IslandWest</name>
      <buildings />
      <terrainFeatures />
      <objects>
        <item>
          <key><Vector2><X>93</X><Y>38</Y></Vector2></key>
          <value>
            <Object xsi:type="Chest">
              <SpecialChestType>None</SpecialChestType>
              <giftbox>false</giftbox>
              <playerChoiceColor><R>0</R><G>0</G><B>0</B><A>255</A></playerChoiceColor>
              <items>
                <Item><QualifiedItemId>(O)832</QualifiedItemId><name>Pineapple</name><stack>12</stack><quality>0</quality></Item>
              </items>
            </Object>
          </value>
        </item>
      </objects>
    </GameLocation>
  </locations>
</SaveGame>"""
        with open(os.path.join(self.save_dir, "TestFarm_123456"), "w", encoding="utf-8") as f:
            f.write(xml)

    def tearDown(self):
        self.tmp.cleanup()

    def test_chest_rules_defaults_and_save(self):
        d = sources.load_chest_rules(self.mem_dir)
        self.assertTrue(d["strictMode"])
        self.assertEqual(d["multiChestMode"], "overflow")
        self.assertFalse(d["allowAiOrganize"])
        self.assertEqual(d["chests"], [])

        saved = sources.save_chest_rules(self.mem_dir, {
            "strictMode": False,
            "multiChestMode": "split",
            "chests": [{
                "chestId": "c1",
                "location": "Farm",
                "x": 61,
                "y": 25,
                "label": "鱼获箱",
                "color": [85, 85, 255],
                "isDefaultColor": False,
                "locked": False,
                "items": ["(O)129", "(O)129"],
                "buckets": ["fish"],
            }],
        })
        self.assertFalse(saved["strictMode"])
        self.assertEqual(len(saved["chests"]), 1)
        self.assertEqual(saved["chests"][0]["items"], ["(O)129"])
        reloaded = sources.load_chest_rules(self.mem_dir)
        self.assertEqual(reloaded["chests"][0]["label"], "鱼获箱")

    def test_read_farm_and_island_map_fallback(self):
        farm = sources.read_farm_map_from_save(self.saves_dir, "Farm")
        self.assertTrue(farm["ok"])
        self.assertEqual(farm["location"], "Farm")
        self.assertEqual(len(farm["buildings"]), 1)
        self.assertEqual(len(farm["chests"]), 2)
        self.assertEqual(farm["chests"][0]["chestId"], "chest-fish-1")
        self.assertTrue(farm["chests"][0]["big"])
        self.assertEqual(farm["chests"][0]["color"], [85, 85, 255])
        self.assertEqual(farm["terrain"][10][10], "D")
        self.assertEqual(farm["terrain"][10][11], "T")
        self.assertEqual(farm["terrain"][10][12], "R")

        iw = sources.read_farm_map_from_save(self.saves_dir, "IslandWest")
        self.assertTrue(iw["ok"])
        self.assertEqual(iw["location"], "IslandWest")
        self.assertEqual(len(iw["chests"]), 1)
        self.assertEqual(iw["chests"][0]["items"][0]["id"], "(O)832")

    def test_reconcile_tier1_moved_and_tier2_orphan(self):
        farm = sources.read_farm_map_from_save(self.saves_dir, "Farm")
        rules = {
            "chests": [
                # Tier 1: chest-fish-1 moved from (60,25) -> (61,25)
                {"chestId": "chest-fish-1", "location": "Farm", "x": 60, "y": 25, "label": "鱼", "color": [85, 85, 255], "isDefaultColor": False, "buckets": ["fish"], "items": []},
                # Tier 2: missing chest near (63,24), same color as (63,25)
                {"chestId": "lost-1", "location": "Farm", "x": 63, "y": 24, "label": "失踪箱", "color": [85, 85, 255], "isDefaultColor": False, "buckets": ["ores_bars"], "items": []},
            ]
        }
        rec = sources.reconcile_chest_rules(farm, rules)
        self.assertEqual(farm["chests"][0]["movedFrom"], [60, 25])
        self.assertEqual(farm["chests"][0]["rule"]["label"], "鱼")
        self.assertEqual(len(rec["orphanedRules"]), 1)
        cand = rec["orphanedRules"][0]["candidates"][0]
        self.assertEqual((cand["x"], cand["y"]), (63, 25))
        self.assertTrue(cand["sameColor"])

    def test_app_storage_endpoints(self):
        cfg = sources.Config({
            "MEM_DIR": self.mem_dir,
            "SAVES_DIR": self.saves_dir,
            "DASHBOARD_PASSWORD": "test",
        })
        app = server.App(cfg)
        with mock.patch.object(sources, "get_farm_map", side_effect=lambda u, s, where="Farm": sources.read_farm_map_from_save(s, where)):
            st, data = app.api_farm_map({"where": "Farm"})
            self.assertEqual(st, HTTPStatus.OK)
            self.assertEqual(len(data["groups"]), 13)
            self.assertEqual(len(data["buckets"]), 32)
            self.assertEqual(len(data["colors"]), 21)

        with mock.patch.object(sources, "post_chest_apply", return_value={"ok": True, "applied": [{"chestId": "chest-fish-1", "x": 61, "y": 25}]}):
            st, res = app.api_chest_rules_post({
                "strictMode": True,
                "chests": [{"chestId": "chest-fish-1", "location": "Farm", "x": 60, "y": 25, "buckets": ["fish"]}],
                "apply": [{"chestId": "chest-fish-1", "location": "Farm", "x": 60, "y": 25}],
            })
            self.assertEqual(st, HTTPStatus.OK)
            # Coordinate auto-healed to 61,25
            self.assertEqual(res["rules"]["chests"][0]["x"], 61)

        with mock.patch.object(sources, "post_organize_chests", return_value={"ok": True, "dryRun": True, "movedCount": 0, "totalPlanned": 2}):
            st, ores = app.api_organize({"where": "Farm", "dryRun": True})
            self.assertEqual(st, HTTPStatus.OK)
            self.assertEqual(ores["totalPlanned"], 2)

    def test_static_farm_canvas_registered(self):
        self.assertIn("/static/farm_canvas.js", server.STATIC_FILES)
        self.assertTrue(os.path.isfile(os.path.join(DASH, "static", "farm_canvas.js")))

    def test_quality_rule_token_normalization(self):
        self.assertEqual(sources._normalize_rule_token("(O)454@q4"), "(O)454@q4")
        self.assertEqual(sources._normalize_rule_token("(O)454@q4,0,4"), "(O)454@q0,4")
        self.assertEqual(sources._normalize_rule_token("(O)454@q0,1,2,4"), "(O)454")
        self.assertEqual(sources._normalize_rule_token("crops_fruit@q"), "crops_fruit")
        saved = sources.save_chest_rules(self.mem_dir, {
            "chests": [{
                "chestId": "q1",
                "location": "Farm",
                "x": 61,
                "y": 25,
                "items": ["(O)454@q4,2,4", "(O)129@q0,1,2,4"],
                "buckets": ["fish@q4"],
            }]
        })
        self.assertEqual(saved["chests"][0]["items"], ["(O)454@q2,4", "(O)129"])
        self.assertEqual(saved["chests"][0]["buckets"], ["fish@q4"])

    def test_two_level_groups_and_wiki_catname(self):
        self.assertEqual(len(sources.CHEST_GROUPS), 13)
        self.assertEqual(len(sources.CHEST_BUCKETS), 32)
        all_children = [cid for g in sources.CHEST_GROUPS for cid in g["children"]]
        self.assertEqual(set(all_children), {b["id"] for b in sources.CHEST_BUCKETS})
        gear_grp = next(g for g in sources.CHEST_GROUPS if g["id"] == "grp:gear")
        self.assertEqual(gear_grp["children"], ["tools_weapons", "trinkets", "rings", "boots", "clothing"])
        misc_grp = next(g for g in sources.CHEST_GROUPS if g["id"] == "grp:misc")
        self.assertEqual(misc_grp["children"], ["furniture", "books", "special_misc", "trash"])
        with open(os.path.join(DASH, "data", "wiki.json"), "r", encoding="utf-8") as f:
            wiki = json.load(f)
        self.assertEqual(wiki["items"]["(O)24"]["catName"], "蔬菜")
        self.assertEqual(wiki["items"]["(O)454"]["catName"], "水果")
        self.assertEqual(wiki["items"]["(O)72"]["catName"], "宝石")
        self.assertEqual(wiki["items"]["(O)96"]["catName"], "古物")
        self.assertEqual(wiki["items"]["(TR)BasiliskPaw"]["catName"], "饰品")
        self.assertEqual(wiki["items"]["(O)SkillBook_2"]["catName"], "技能书")


if __name__ == "__main__":
    unittest.main()
