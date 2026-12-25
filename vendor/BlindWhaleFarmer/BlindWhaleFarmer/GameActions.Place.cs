using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using Microsoft.Xna.Framework;
using StardewValley;
using StardewValley.Buildings;
using StardewValley.Locations;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        // ───────────────────────── 地点的可读名字 ─────────────────────────
        // 小屋的内部名是 FarmHouse<uuid>，AI 没法对应到“离我最近的小屋”，所以按位置给小屋编号。

        /// <summary>农场上的小屋（按 tileX、tileY 排序，编号从 1 开始）。小屋在游戏里是内部地图为 Cabin 的普通 Building。</summary>
        private static List<Building> CabinBuildings() =>
            Game1.getFarm()?.buildings.Where(b => b.GetIndoors() is Cabin)
                .OrderBy(b => b.tileX.Value).ThenBy(b => b.tileY.Value).ToList()
            ?? new List<Building>();

        /// <summary>“门口”取建筑占地最下面一行、门（humanDoor）所在的那一列：玩家从那格进门。</summary>
        private static Point CabinDoorTile(Building b) =>
            new Point(b.tileX.Value + b.humanDoor.X, b.tileY.Value + b.tilesHigh.Value - 1);

        /// <summary>地点的可读名字：Farm、农舍、小屋#2（门口 31,17）；其他地点用内部名，带 GUID 的建筑内部用显示名。</summary>
        internal static string PlaceLabel(GameLocation loc)
        {
            if (loc == null)
                return "未知地点";
            if (loc is Farm)
                return "Farm";
            if (loc is Cabin cabin)
            {
                var cabins = CabinBuildings();
                int idx = cabins.FindIndex(b => b.GetIndoors() == loc);
                if (idx >= 0)
                {
                    var door = CabinDoorTile(cabins[idx]);
                    string owner = CabinOwnerName(cabin);
                    return owner != null
                        ? $"小屋#{idx + 1}（{owner}，门口 {door.X},{door.Y}）"
                        : $"小屋#{idx + 1}（门口 {door.X},{door.Y}）";
                }
            }
            else if (loc is FarmHouse)
            {
                return "农舍";
            }
            string name = loc.NameOrUniqueName;
            if (name.Contains('-') && name.Length >= 30 && !string.IsNullOrWhiteSpace(loc.DisplayName))
                return loc.DisplayName;
            return name;
        }

        private static string CabinOwnerName(Cabin cabin)
        {
            string name = cabin.owner?.Name;
            if (string.IsNullOrWhiteSpace(name))
                name = Game1.getAllFarmers().FirstOrDefault(f => f.homeLocation.Value == cabin.NameOrUniqueName)?.Name;
            return string.IsNullOrWhiteSpace(name) ? null : name;
        }

        /// <summary>
        /// 把玩家/AI 写的地点名找回地点：不分大小写，认 小屋#2 / 小屋2 / Farm / 农舍 / Farm (39,40)（坐标忽略）/ 内部名 / 完整标签。找不到返回 null。
        /// </summary>
        internal static GameLocation ResolvePlace(string text) => ResolvePlaces(text).FirstOrDefault();

        /// <summary>同 ResolvePlace，但把同一档里所有匹配的地点都返回（几个棚子显示名相同时，调用方可以再用坐标挑）。</summary>
        internal static List<GameLocation> ResolvePlaces(string text)
        {
            var result = new List<GameLocation>();
            if (string.IsNullOrWhiteSpace(text))
                return result;
            text = text.Trim();

            var locs = new List<GameLocation>();
            Utility.ForEachLocation(l =>
            {
                locs.Add(l);
                return true;
            });

            // 1) 完整标签（含小屋的“门口 x,y”）
            var hit = locs.Where(l => PlaceLabel(l).Equals(text, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hit.Count > 0)
                return hit;

            // 2) 小屋#N / 小屋N / cabin N，后面跟什么都不管
            var cm = Regex.Match(text, @"^(?:小屋|cabin)\s*[#＃]?\s*(\d{1,2})(?!\d)", RegexOptions.IgnoreCase);
            if (cm.Success)
            {
                var cabins = CabinBuildings();
                int n = int.Parse(cm.Groups[1].Value);
                if (n >= 1 && n <= cabins.Count && cabins[n - 1].GetIndoors() is { } indoors)
                    result.Add(indoors);
                return result;
            }

            // 3) 去掉末尾的坐标再找
            string bare = Regex.Replace(text, @"[\s(（]*\d{1,3}\s*[,，]\s*\d{1,3}\s*[)）]?$", "").Trim();
            if (bare.Length == 0)
                return result;

            hit = locs.Where(l => PlaceLabel(l).Equals(bare, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hit.Count == 0 && (bare.Equals("farmhouse", StringComparison.OrdinalIgnoreCase) || bare == "农舍"))
                hit = locs.Where(l => l is FarmHouse && l is not Cabin).ToList();
            if (hit.Count == 0 && (bare.Equals("islandwest", StringComparison.OrdinalIgnoreCase)
                || bare.Equals("island", StringComparison.OrdinalIgnoreCase)
                || bare is "姜岛" or "姜岛农场" or "姜岛西部"))
                hit = locs.Where(l => l is IslandWest).ToList();
            if (hit.Count == 0)
                hit = locs.Where(l => l.NameOrUniqueName.Equals(bare, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hit.Count == 0)
                hit = locs.Where(l => l is not FarmHouse && l.DisplayName.Equals(bare, StringComparison.OrdinalIgnoreCase)).ToList();
            return hit;
        }
    }
}
