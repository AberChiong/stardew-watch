using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json.Nodes;
using Microsoft.Xna.Framework;
using StardewValley;
using StardewValley.Buildings;
using StardewValley.Locations;
using StardewValley.Objects;
using StardewValley.TerrainFeatures;
using StardewValley.TokenizableStrings;
using SObject = StardewValley.Object;

namespace BlindWhaleFarmer
{
    internal static class FarmMapSnapshot
    {
        public static GameLocation ResolveMapLocation(string where)
        {
            string w = (where ?? "Farm").Trim();
            if (w.Equals("IslandWest", StringComparison.OrdinalIgnoreCase)
                || w.Contains("姜岛")
                || w.Equals("island", StringComparison.OrdinalIgnoreCase))
            {
                return Game1.getLocationFromName("IslandWest");
            }
            return Game1.getFarm() ?? Game1.getLocationFromName("Farm");
        }

        public static JsonObject Build(string where)
        {
            if (!StardewModdingAPI.Context.IsWorldReady)
                return new JsonObject { ["ok"] = false, ["error"] = "世界尚未就绪" };

            var loc = ResolveMapLocation(where);
            if (loc == null)
                return new JsonObject { ["ok"] = false, ["error"] = $"找不到地图：{where}" };

            int w = Pathfinder.MapWidth(loc);
            int h = Pathfinder.MapHeight(loc);

            // Compact terrain grid rows:
            // W = water, D = HoeDirt, F = Flooring, T = Tree, R = FruitTree, G = Grass, . = diggable soil, # = non-diggable/wall, _ = other open
            var rows = new JsonArray();
            var tfMap = new Dictionary<Point, TerrainFeature>();
            foreach (var p in loc.terrainFeatures.Pairs)
                tfMap[new Point((int)p.Key.X, (int)p.Key.Y)] = p.Value;

            for (int y = 0; y < h; y++)
            {
                var sb = new StringBuilder(w);
                for (int x = 0; x < w; x++)
                {
                    if (loc.isWaterTile(x, y))
                    {
                        sb.Append('W');
                        continue;
                    }
                    if (tfMap.TryGetValue(new Point(x, y), out var tf))
                    {
                        if (tf is HoeDirt) { sb.Append('D'); continue; }
                        if (tf is Flooring) { sb.Append('F'); continue; }
                        if (tf is FruitTree) { sb.Append('R'); continue; }
                        if (tf is Tree) { sb.Append('T'); continue; }
                        if (tf is Grass) { sb.Append('G'); continue; }
                    }
                    bool diggable = loc.doesTileHaveProperty(x, y, "Diggable", "Back") != null;
                    if (diggable)
                        sb.Append('.');
                    else if (!loc.isTilePassable(new xTile.Dimensions.Location(x, y), Game1.viewport))
                        sb.Append('#');
                    else
                        sb.Append('_');
                }
                rows.Add(sb.ToString());
            }

            var buildings = new JsonArray();
            foreach (var b in loc.buildings)
            {
                string bType = b.buildingType.Value ?? "";
                string bName = bType;
                try
                {
                    var dataName = b.GetData()?.Name;
                    if (!string.IsNullOrEmpty(dataName))
                        bName = TokenParser.ParseText(dataName) ?? bType;
                }
                catch { }
                buildings.Add(new JsonObject
                {
                    ["type"] = bType,
                    ["name"] = bName,
                    ["x"] = b.tileX.Value,
                    ["y"] = b.tileY.Value,
                    ["w"] = b.tilesWide.Value,
                    ["h"] = b.tilesHigh.Value,
                });
            }

            var objects = new JsonArray();
            var chests = new JsonArray();
            foreach (var pair in loc.objects.Pairs.OrderBy(p => p.Key.Y).ThenBy(p => p.Key.X))
            {
                int x = (int)pair.Key.X;
                int y = (int)pair.Key.Y;
                var obj = pair.Value;
                if (obj is Chest c && c.playerChest.Value && !c.giftbox.Value && c.SpecialChestType != Chest.SpecialChestTypes.MiniShippingBin)
                {
                    c.modData.TryGetValue(ChestRulesStore.ChestIdModDataKey, out var chestId);
                    var col = c.playerChoiceColor.Value;
                    bool isDefault = col == Color.Black || col.A == 0;
                    var itemsArr = new JsonArray();
                    var list = c.GetItemsForPlayer();
                    int used = 0;
                    foreach (var it in list)
                    {
                        if (it == null) continue;
                        used++;
                        int q = it is SObject so ? so.Quality : 0;
                        string bId = GameActions.ItemBucketId(it);
                        string gId = GameActions.GroupOfBucket(bId);
                        itemsArr.Add(new JsonObject
                        {
                            ["id"] = it.QualifiedItemId ?? "",
                            ["name"] = it.DisplayName ?? it.Name ?? "",
                            ["qty"] = it.Stack,
                            ["quality"] = q,
                            ["bucket"] = bId,
                            ["bucketLabel"] = GameActions.BucketLabel(bId),
                            ["group"] = gId,
                            ["groupLabel"] = GameActions.GroupLabel(gId),
                        });
                    }
                    chests.Add(new JsonObject
                    {
                        ["x"] = x,
                        ["y"] = y,
                        ["chestId"] = chestId ?? "",
                        ["big"] = c.SpecialChestType == Chest.SpecialChestTypes.BigChest,
                        ["capacity"] = c.GetActualCapacity(),
                        ["used"] = used,
                        ["isDefaultColor"] = isDefault,
                        ["color"] = new JsonArray { col.R, col.G, col.B },
                        ["items"] = itemsArr,
                    });
                    continue;
                }

                string kind = "object";
                int radius = 0;
                if (obj.IsSprinkler())
                {
                    kind = "sprinkler";
                    radius = obj.GetBaseRadiusForSprinkler();
                }
                else if (obj.IsScarecrow())
                {
                    kind = "scarecrow";
                    radius = obj.GetRadiusForScarecrow();
                }
                else if (obj.bigCraftable.Value)
                {
                    kind = "machine";
                }
                else
                {
                    continue;
                }
                objects.Add(new JsonObject
                {
                    ["x"] = x,
                    ["y"] = y,
                    ["id"] = obj.QualifiedItemId ?? "",
                    ["name"] = obj.DisplayName ?? obj.Name ?? "",
                    ["kind"] = kind,
                    ["radius"] = radius,
                });
            }

            return new JsonObject
            {
                ["ok"] = true,
                ["source"] = "live",
                ["location"] = loc is Farm ? "Farm" : "IslandWest",
                ["width"] = w,
                ["height"] = h,
                ["terrain"] = rows,
                ["buildings"] = buildings,
                ["objects"] = objects,
                ["chests"] = chests,
            };
        }

        public static JsonObject ApplyChestUpdates(JsonObject body)
        {
            if (!StardewModdingAPI.Context.IsWorldReady)
                return new JsonObject { ["ok"] = false, ["error"] = "世界尚未就绪" };
            var arr = body?["chests"] as JsonArray;
            if (arr == null)
                return new JsonObject { ["ok"] = false, ["error"] = "缺少 chests 数组" };

            var applied = new JsonArray();
            var missing = new JsonArray();
            foreach (var el in arr.OfType<JsonObject>())
            {
                string locName = (el["location"]?.ToString() ?? "Farm").Trim();
                var loc = ResolveMapLocation(locName);
                if (loc == null)
                    continue;

                var pool = loc.objects.Pairs
                    .Where(p => p.Value is Chest c && c.playerChest.Value && !c.giftbox.Value && c.SpecialChestType != Chest.SpecialChestTypes.MiniShippingBin)
                    .Select(p => (tile: new Point((int)p.Key.X, (int)p.Key.Y), chest: (Chest)p.Value))
                    .ToList();

                string chestId = (el["chestId"]?.ToString() ?? "").Trim();
                int x = el["x"]?.GetValue<int>() ?? -1;
                int y = el["y"]?.GetValue<int>() ?? -1;

                var match = ChestRulesStore.ReconcileChest(new ChestRuleEntry
                {
                    ChestId = chestId,
                    Location = locName,
                    X = x,
                    Y = y,
                }, pool);

                if (match == null)
                {
                    missing.Add(new JsonObject { ["chestId"] = chestId, ["location"] = locName, ["x"] = x, ["y"] = y });
                    continue;
                }

                var chest = match.Value.chest;
                var tile = match.Value.tile;
                if (!string.IsNullOrEmpty(chestId))
                    chest.modData[ChestRulesStore.ChestIdModDataKey] = chestId;

                bool syncColor = el["syncColor"]?.GetValue<bool>() ?? false;
                if (syncColor)
                {
                    bool isDef = el["isDefaultColor"]?.GetValue<bool>() ?? false;
                    if (isDef)
                    {
                        chest.playerChoiceColor.Value = Color.Black;
                    }
                    else if (el["color"] is JsonArray col && col.Count >= 3)
                    {
                        int r = Math.Clamp(col[0]?.GetValue<int>() ?? 0, 0, 255);
                        int g = Math.Clamp(col[1]?.GetValue<int>() ?? 0, 0, 255);
                        int b = Math.Clamp(col[2]?.GetValue<int>() ?? 0, 0, 255);
                        chest.playerChoiceColor.Value = new Color(r, g, b);
                    }
                }

                var curCol = chest.playerChoiceColor.Value;
                bool curDef = curCol == Color.Black || curCol.A == 0;
                applied.Add(new JsonObject
                {
                    ["chestId"] = chestId,
                    ["location"] = loc is Farm ? "Farm" : "IslandWest",
                    ["x"] = tile.X,
                    ["y"] = tile.Y,
                    ["isDefaultColor"] = curDef,
                    ["color"] = new JsonArray { curCol.R, curCol.G, curCol.B },
                });
            }

            return new JsonObject
            {
                ["ok"] = true,
                ["applied"] = applied,
                ["missing"] = missing,
            };
        }
    }
}
