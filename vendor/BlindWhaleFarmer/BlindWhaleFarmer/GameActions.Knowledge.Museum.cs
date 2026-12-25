using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using StardewValley;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        /// <summary>博物馆还没捐的矿物/古物，或社区中心还没交的收集包材料：默认不卖、不出货、不扔。</summary>
        internal static bool IsCollectionItem(Item item, out string why)
        {
            why = null;
            if (item == null) return false;
            var museum = Knowledge.Museum;
            if (museum != null && museum.isItemSuitableForDonation(item) && !museum.museumPieces.Values.Contains(item.ItemId))
            { why = "博物馆还没捐（捐了有奖励）"; return true; }
            var hit = Knowledge.Bundles().Where(b => !b.Complete && Knowledge.IsBundleAvailable(b)
                    && b.Ingredients.Any(ing => Knowledge.Matches(item, ing)))
                .Select(b => Knowledge.AreaDisplayName(b.Area) + b.DisplayName).FirstOrDefault();
            if (hit != null) { why = "社区中心还没交：" + hit; return true; }
            return false;
        }

        /// <summary>按名字找一个可以卖/出货的格子，跳过收集品（force 时不跳过）。找不到时 keptNote 说明哪个被留着了。</summary>
        private static int FindSellableIndex(string itemSpec, bool force, out string keptNote)
        {
            keptNote = null;
            int any = Util.FindItemIndex(itemSpec);
            if (any < 0 || force)
                return any;
            int idx = Util.FindItemIndex(itemSpec, i => !IsCollectionItem(i, out _));
            if (idx != any)
            {
                var kept = Player.Items[any];
                IsCollectionItem(kept, out string why);
                keptNote = $"以下东西留着（force=true 才会卖）：{kept.DisplayName}（{why}）";
            }
            return idx;
        }

        public IEnumerable<object> MuseumInfoResult()
        {
            const string failPrefix = "失败：";
            string text = MuseumInfo();
            yield return text.StartsWith(failPrefix) ? ActionResult.Fail(text.Substring(failPrefix.Length)) : ActionResult.Success(text);
        }

        public string MuseumInfo()
        {
            var museum = Knowledge.Museum;
            if (museum == null)
                return "失败：找不到博物馆（ArchaeologyHouse）";

            var donatedIds = new HashSet<string>(museum.museumPieces.Values);
            var sb = new StringBuilder();
            sb.Append($"已捐 {museum.museumPieces.Length}/{StardewValley.Locations.LibraryMuseum.totalArtifacts} 件");
            var donatedNames = donatedIds.Select(DisplayNameOf).Take(20).ToList();
            if (donatedNames.Count > 0)
                sb.Append("：" + string.Join("、", donatedNames) + (donatedIds.Count > donatedNames.Count ? "……" : ""));

            int rewards = museum.getRewardsForPlayer(Player).Count;
            if (rewards > 0)
                sb.Append($"；博物馆有 {rewards} 个奖励可以领（走过去用 donate_museum 自动领）");

            var donatable = Knowledge.MuseumDonatable();
            sb.Append(donatable.Count > 0
                ? "；背包里现在能捐：" + string.Join("、", donatable.Take(10).Select(i => i.DisplayName)) + (donatable.Count > 10 ? "……" : "")
                : "；背包里没有可捐的矿物/古物");

            try
            {
                var missing = new List<string>();
                foreach (var pair in Game1.objectData)
                {
                    string type = pair.Value.Type ?? "";
                    if (!(type.Contains("Arch") || type.Contains("Artifact") || type.Contains("Mineral")))
                        continue;
                    if (donatedIds.Contains(pair.Key))
                        continue;
                    missing.Add(DisplayNameOf(pair.Key));
                }
                sb.Append($"；还缺 {missing.Count} 件");
                if (missing.Count > 0)
                    sb.Append("：" + string.Join("、", missing.Take(12)) + (missing.Count > 12 ? "……" : ""));
            }
            catch (Exception)
            {
                int left = StardewValley.Locations.LibraryMuseum.totalArtifacts - museum.museumPieces.Length;
                sb.Append($"；还缺约 {left} 件（读不到物品数据，没法列出名字）");
            }
            return sb.ToString();
        }

        private static string DisplayNameOf(string objectId) => ItemRegistry.GetDataOrErrorItem("(O)" + objectId).DisplayName;
    }
}
