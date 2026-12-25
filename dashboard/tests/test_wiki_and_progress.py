import json
import os
import sys
import tempfile
import unittest
from http import HTTPStatus
from io import BytesIO

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.dirname(HERE)
sys.path.insert(0, DASH)

import parse  # noqa: E402
import server  # noqa: E402
import sources  # noqa: E402


class SaveProgressTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saves_dir = os.path.join(self.tmp.name, "Saves")
        self.save_dir = os.path.join(self.saves_dir, "MyFarm_123456789")
        os.makedirs(self.save_dir)
        with open(os.path.join(self.save_dir, "SaveGameInfo"), "w", encoding="utf-8") as f:
            f.write("<Farmer><year>4</year><currentSeason>fall</currentSeason><dayOfMonth>17</dayOfMonth></Farmer>")
        xml = """<?xml version="1.0" encoding="utf-8"?>
<SaveGame xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <player>
    <name>Boss</name>
    <UniqueMultiplayerID>1001</UniqueMultiplayerID>
    <mailReceived><string>ccIsComplete</string></mailReceived>
    <basicShipped><item><key><string>24</string></key><value><int>5</int></value></item></basicShipped>
    <fishCaught />
    <recipesCooked />
    <cookingRecipes />
    <craftingRecipes />
    <archaeologyFound />
    <mineralsFound />
    <friendshipData />
  </player>
  <goldenWalnutsFound>130</goldenWalnutsFound>
  <whichFarm>5</whichFarm>
  <uniqueIDForThisGame>123456789</uniqueIDForThisGame>
  <useLegacyRandom>false</useLegacyRandom>
  <dailyLuck>0.049</dailyLuck>
  <collectedNutTracker><string>Bush_IslandEast_17_37</string></collectedNutTracker>
  <farmhands>
    <Farmer>
      <name>Player1</name>
      <UniqueMultiplayerID>2002</UniqueMultiplayerID>
      <mailReceived><string>CF_Fair</string><string>CF_Mines</string></mailReceived>
      <hasSpecialCharm>true</hasSpecialCharm>
      <farmingLevel>10</farmingLevel>
      <fishingLevel>10</fishingLevel>
      <foragingLevel>9</foragingLevel>
      <miningLevel>8</miningLevel>
      <combatLevel>7</combatLevel>
      <experiencePoints><int>20000</int><int>18000</int><int>12000</int><int>9000</int><int>6000</int><int>0</int></experiencePoints>
      <professions><int>1</int><int>4</int><int>6</int></professions>
      <stats><Values>
        <item><key><string>MasteryExp</string></key><value><unsignedInt>54414</unsignedInt></value></item>
        <item><key><string>masteryLevelsSpent</string></key><value><unsignedInt>2</unsignedInt></value></item>
        <item><key><string>mastery_0</string></key><value><unsignedInt>1</unsignedInt></value></item>
        <item><key><string>mastery_3</string></key><value><unsignedInt>1</unsignedInt></value></item>
      </Values></stats>
      <basicShipped><item><key><string>196</string></key><value><int>2</int></value></item></basicShipped>
      <fishCaught><item><key><string>(O)129</string></key><value><ArrayOfInt><int>3</int><int>18</int></ArrayOfInt></value></item></fishCaught>
      <recipesCooked><item><key><string>196</string></key><value><int>1</int></value></item></recipesCooked>
      <cookingRecipes><item><key><string>Salad</string></key><value><int>0</int></value></item></cookingRecipes>
      <craftingRecipes><item><key><string>Chest</string></key><value><int>4</int></value></item></craftingRecipes>
      <archaeologyFound><item><key><string>96</string></key><value><ArrayOfInt><int>2</int><int>2</int></ArrayOfInt></value></item></archaeologyFound>
      <mineralsFound><item><key><string>68</string></key><value><int>1</int></value></item></mineralsFound>
      <friendshipData>
        <item><key><string>Abigail</string></key><value><Friendship><Points>2000</Points><GiftsThisWeek>1</GiftsThisWeek><GiftsToday>0</GiftsToday></Friendship></value></item>
      </friendshipData>
    </Farmer>
    <Farmer>
      <name>名字</name>
      <UniqueMultiplayerID>9999</UniqueMultiplayerID>
      <basicShipped /><fishCaught /><archaeologyFound /><mineralsFound /><friendshipData />
    </Farmer>
  </farmhands>
  <locations>
    <GameLocation xsi:type="LibraryMuseum">
      <museumPieces>
        <item><key><Vector2><X>1</X><Y>2</Y></Vector2></key><value><string>96</string></value></item>
        <item><key><Vector2><X>2</X><Y>2</Y></Vector2></key><value><string>68</string></value></item>
      </museumPieces>
    </GameLocation>
    <GameLocation xsi:type="Farm">
      <buildings>
        <Building><buildingType>Water Obelisk</buildingType></Building>
        <Building><buildingType>Silo</buildingType></Building>
        <Building><buildingType>Silo</buildingType></Building>
      </buildings>
    </GameLocation>
  </locations>
</SaveGame>"""
        with open(os.path.join(self.save_dir, "MyFarm_123456789"), "w", encoding="utf-8") as f:
            f.write(xml)

        self.cfg = sources.Config({
            "DASHBOARD_PASSWORD": "pw",
            "MEM_DIR": self.tmp.name,
            "SAVES_DIR": self.saves_dir,
        })
        self.app = server.App(self.cfg)

    def tearDown(self):
        self.tmp.cleanup()

    def test_read_save_progress_and_dummy_filter(self):
        p = sources.read_save_progress(self.saves_dir)
        self.assertEqual(p["gameDay"], "4年秋17日")
        names = [x["name"] for x in p["players"]]
        self.assertEqual(names, ["Player1", "Boss"])
        player_p = p["players"][0]
        self.assertFalse(player_p["isHost"])
        self.assertEqual(player_p["basicShipped"], ["(O)196"])
        self.assertEqual(player_p["fishCaught"], {"(O)129": [3, 18]})
        self.assertEqual(player_p["recipesCooked"], {"(O)196": 1})
        self.assertEqual(player_p["craftingRecipes"], {"Chest": 4})
        self.assertEqual(player_p["friendship"]["Abigail"]["hearts"], 8)
        self.assertEqual(player_p["skills"]["farming"], 10)
        self.assertEqual(player_p["skills"]["combat"], 7)
        self.assertEqual(player_p["professions"], [1, 4, 6])
        self.assertEqual(player_p["mastery"]["exp"], 54414)
        self.assertEqual(player_p["mastery"]["spent"], 2)
        self.assertEqual(player_p["mastery"]["unlocked"], [0, 3])
        self.assertEqual(p["goldenWalnutsFound"], 130)
        self.assertEqual(p["farmType"], "5")
        self.assertEqual(p["booksellerDays"], {"春": [12, 25], "夏": [12, 27], "秋": [8, 22], "冬": [12, 24]})
        self.assertEqual(p["dailyLuck"], 0.049)
        self.assertTrue(player_p["hasSpecialCharm"])
        self.assertEqual(player_p["stardrops"], ["CF_Fair", "CF_Mines"])
        self.assertEqual(p["collectedNutTracker"], ["Bush_IslandEast_17_37"])
        self.assertTrue(p["ccCompleted"])
        self.assertEqual(sorted(p["museumDonated"]), ["(O)68", "(O)96"])
        self.assertEqual(p["farmBuildings"], {"Water Obelisk": 1, "Silo": 2})

    def test_api_wiki_progress_and_static_img_security(self):
        st, wiki = self.app.api_wiki()
        self.assertEqual(st, HTTPStatus.OK)
        self.assertTrue(wiki["ok"])
        self.assertIn("(O)196", wiki["items"])

        st, prog1 = self.app.api_progress({})
        self.assertEqual(st, HTTPStatus.OK)
        self.assertEqual(prog1["farmBuildings"]["Silo"], 2)
        # Cached hit returns identical dict object
        _, prog2 = self.app.api_progress({})
        self.assertIs(prog1, prog2)

        # Static path traversal check
        sent = []
        h = server.Handler.__new__(server.Handler)
        h.app = self.app
        h._send = lambda status, body, ctype, headers=None: sent.append((status, body, ctype, headers))
        h._page("/static/img/../server.py")
        self.assertEqual(sent[-1][0], HTTPStatus.NOT_FOUND)
        h._page("/static/img/maps/../server.py")
        self.assertEqual(sent[-1][0], HTTPStatus.NOT_FOUND)
        h._page("/static/img/objects.png")
        self.assertEqual(sent[-1][0], HTTPStatus.OK)
        self.assertEqual(sent[-1][2], "image/png")
        h._page("/static/img/maps/world.png")
        self.assertEqual(sent[-1][0], HTTPStatus.OK)
        self.assertEqual(sent[-1][2], "image/png")

        # Spend threshold configuration (incl. 0g)
        st_sp, sp0 = self.app.api_spend()
        self.assertEqual(st_sp, HTTPStatus.OK)
        self.assertEqual(sp0["threshold"], 5000)
        st_s1, s1 = self.app.api_spend_post({"action": "set_threshold", "threshold": 2000})
        self.assertEqual(st_s1, HTTPStatus.OK)
        self.assertEqual(s1["threshold"], 2000)
        self.assertEqual(self.app.api_spend()[1]["threshold"], 2000)
        st_s2, _ = self.app.api_spend_post({"action": "set_threshold", "threshold": 0})
        self.assertEqual(st_s2, HTTPStatus.OK)
        self.assertEqual(self.app.api_spend()[1]["threshold"], 0)


class WikiDataIntegrityTest(unittest.TestCase):
    def test_wiki_json_and_calendar_guides(self):
        with open(os.path.join(DASH, "data", "wiki.json"), encoding="utf-8") as f:
            wiki = json.load(f)
        with open(os.path.join(DASH, "data", "calendar.json"), encoding="utf-8") as f:
            cal = json.load(f)

        # Salad baseline exact check
        salad = wiki["items"]["(O)196"]
        self.assertEqual(salad["name"], "沙拉")
        self.assertEqual(salad["price"], 110)
        self.assertEqual(salad["edible"]["energy"], 113)
        self.assertEqual(salad["edible"]["health"], 50)
        self.assertEqual(salad["edible"]["goldPerEnergy"], 0.97)
        self.assertEqual(salad["edible"]["goldPerHealth"], 2.2)

        # Core collections
        self.assertEqual(len(wiki["villagers"]), 34)
        self.assertGreaterEqual(len(wiki["buildings"]), 20)
        self.assertEqual(len(wiki["collections"]["cooking"]), 81)
        self.assertGreaterEqual(len(wiki["collections"]["crafting"]), 140)
        self.assertEqual(len(wiki["collections"]["museum"]), 95)

        # Zero unresolved localization tokens
        with open(os.path.join(DASH, "data", "wiki.json"), encoding="utf-8") as f:
            raw_txt = f.read()
        self.assertNotIn("[LocalizedText", raw_txt)

        # Festival guides present on all 12 festivals
        self.assertEqual(len(cal["festivals"]), 12)
        for f in cal["festivals"]:
            self.assertIn("guide", f)
            self.assertTrue(f["guide"]["summary"])
            self.assertTrue(f["guide"]["tips"])

        # CSP allows inline styles for sprite atlases & layout bars
        self.assertIn("style-src 'self' 'unsafe-inline'", server.CSP)

        # Tools & Hats present with valid icons
        for nm in ("钢斧头", "锄头", "铜喷壶", "骨发夹", "大鸡蛋", "大壶牛奶"):
            self.assertIn(nm, wiki["nameIndex"], f"{nm} missing from nameIndex")
            self.assertTrue(wiki["items"][wiki["nameIndex"][nm]]["icon"])

        # Cooking unlocks show real heart counts (no 0-heart bug)
        self.assertIn("3心", wiki["items"]["(O)196"]["cook"]["unlock"])
        for it in wiki["items"].values():
            if it.get("cook"):
                self.assertNotIn("0心", it["cook"]["unlock"])
                self.assertNotIn("0 颗心", it["cook"]["unlock"])

        # Weapon stats & Galaxy -> Infinity upgrade chains
        gsword = wiki["items"]["(W)4"]
        isword = wiki["items"]["(W)62"]
        self.assertEqual(gsword["equip"]["minDmg"], 60)
        self.assertEqual(gsword["equip"]["maxDmg"], 80)
        self.assertEqual(gsword["upgrade"]["next"], "(W)62")
        self.assertEqual(isword["upgrade"]["prev"], "(W)4")
        self.assertEqual(isword["upgrade"]["materials"], [{"id": "(O)896", "qty": 3}, {"id": "(O)848", "qty": 60}])

        # Tool upgrade chains
        saxe = wiki["items"]["(T)SteelAxe"]
        self.assertEqual(saxe["upgrade"]["prev"], "(T)CopperAxe")
        self.assertEqual(saxe["upgrade"]["next"], "(T)GoldAxe")
        self.assertEqual(saxe["upgrade"]["cost"], 5000)

        # Quality tiers on Large Milk (O)186
        lmilk = wiki["items"]["(O)186"]
        self.assertEqual(lmilk["hasQuality"], "4")
        self.assertEqual(lmilk["edible"]["edibility"], 20)
        self.assertEqual(lmilk["price"], 190)

        # Fish collection excludes seaweed/algae and has pure Chinese times/locations
        self.assertNotIn("(O)152", wiki["collections"]["fish"])
        self.assertNotIn("(O)153", wiki["collections"]["fish"])
        self.assertNotIn("(O)157", wiki["collections"]["fish"])
        for fid in wiki["collections"]["fish"]:
            f = wiki["items"][fid]["fish"]
            joined = f["time"] + " " + " ".join(f.get("locationsCn") or [])
            for bad in ("Requires", "Anytime", "am ", "pm "):
                self.assertNotIn(bad, joined, f"English left in {fid}: {joined}")

        # Enchantment catalog completeness
        ench = wiki.get("enchantments") or {}
        wm = ench.get("weaponMain", {}).get("entries", [])
        self.assertEqual({e["name"] for e in wm}, {"巧妙", "虫子杀手", "十字军", "干草", "吸血"})

        wi = ench.get("weaponInnate", {})
        self.assertEqual(len(wi.get("primary", [])), 5)
        self.assertEqual(len(wi.get("secondary", [])), 3)
        wi_names = {e["name"] for e in wi["primary"] + wi["secondary"]}
        self.assertIn("史莱姆专杀", wi_names)
        self.assertIn("史莱姆刮泥", wi_names)

        tfs = ench.get("toolFamilies", [])
        self.assertEqual([f["key"] for f in tfs], ["pickaxe", "axe", "hoe", "wateringCan", "fishingRod", "pan"])
        for fam in tfs:
            self.assertIn(fam["repId"], wiki["items"])
            for tid in fam["ids"]:
                self.assertIn(tid, wiki["items"])
        pan = next(f for f in tfs if f["key"] == "pan")
        self.assertEqual({e["name"] for e in pan["entries"]}, {"考古学家", "捕鱼", "丰富", "范围"})

        # Skills, Mastery & World Atlas completeness
        sk = wiki.get("skills") or {}
        self.assertEqual(len(sk.get("trees", [])), 5)
        self.assertEqual(len(sk.get("mastery", [])), 5)
        for m in sk["mastery"]:
            for iid in m["unlockItems"]:
                self.assertIn(iid, wiki["items"])

        wa = wiki.get("worldAtlas") or {}
        self.assertGreaterEqual(len(wa.get("shops", [])), 10)
        self.assertEqual(len(wa.get("zones", [])), 15)
        self.assertGreaterEqual(len(wa.get("mines", [])), 4)
        self.assertEqual(sum(w["total"] for w in wa.get("walnuts", [])), 130)
        self.assertEqual(len(wa.get("farmTypes", {})), 8)
        self.assertEqual(len(wa.get("stardrops", [])), 7)
        self.assertEqual(len(wa.get("rarecrows", [])), 8)
        self.assertTrue(any(z["id"] == "IslandSouthEast" for z in wa["zones"]))
        ie = next(z for z in wa["zones"] if z["id"] == "IslandEast")
        self.assertEqual(ie["name"], "姜岛东部·丛林")
        ish = next(z for z in wa["zones"] if z["id"] == "IslandShrine")
        self.assertEqual(ish["name"], "姜岛东部·宝石鸟神龛")
        for z in wa["zones"]:
            self.assertTrue(z.get("exits"), f"Missing exits on {z['id']}")
            if z.get("mapImg"):
                rel = z["mapImg"].lstrip("/")
                self.assertTrue(os.path.exists(os.path.join(DASH, rel)), f"Missing map image: {rel}")
        for ft, fv in wa["farmTypes"].items():
            rel = fv["mapImg"].lstrip("/")
            self.assertTrue(os.path.exists(os.path.join(DASH, rel)), f"Missing farmType image {ft}: {rel}")

        shops = wiki.get("shops") or []
        self.assertGreaterEqual(len(shops), 16)
        bs = next(s for s in shops if s["id"] == "Blacksmith")
        self.assertTrue(any(it["id"] == "(O)378" for it in bs["items"]))
        dt = next(s for s in shops if s["id"] == "DesertTrade")
        self.assertTrue(any(it.get("tradeId") for it in dt["items"]))
        bk = next(s for s in shops if s["id"] == "Bookseller")
        self.assertEqual(bk.get("scheduleType"), "bookseller")
        it_shop = next(s for s in shops if s["id"] == "IslandTrade")
        gs = next(e for e in it_shop["items"] if e["id"] == "(O)896")
        self.assertIn("每季 28 日", gs["cond"])
        self.assertIn("51", gs["cond"])

        # Enriched crop fields
        parsnip = wiki["items"]["(O)24"]["crop"]
        self.assertIn("harvestMin", parsnip)
        self.assertIn("extraChance", parsnip)

    def test_bookseller_schedule(self):
        bd = sources.compute_bookseller_days(123456789, 4, use_legacy=False)
        self.assertEqual(bd, {"春": [12, 25], "夏": [12, 27], "秋": [8, 22], "冬": [12, 24]})
        bd_leg = sources.compute_bookseller_days(123456789, 4, use_legacy=True)
        self.assertEqual(len(bd_leg), 4)
        for days in bd_leg.values():
            self.assertEqual(len(days), 2)
            self.assertEqual(days, sorted(days))
