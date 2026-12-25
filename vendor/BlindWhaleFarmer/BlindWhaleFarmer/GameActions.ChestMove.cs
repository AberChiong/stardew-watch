using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Xna.Framework;
using StardewValley;
using StardewValley.Objects;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        // ───────────────────────── 箱子搬箱子 ─────────────────────────
        // 东西必须经过背包搬运。不变量：每一帧结束时，每件东西都在源箱子、目标箱子或背包里，不会丢。
        // 类别列表与别名统一定义在 GameActions.Organize.cs（BucketNames / ResolveBucketName）。

        private static string ChestRef(GameLocation loc, Point tile) => $"{PlaceLabel(loc)} ({tile.X},{tile.Y})";

        /// <summary>解析“地点名 x,y”：坐标可省略（该地点只有一个箱子时）。FindChest 只看当前地点，这里要跨地点，所以直接查 AllChests()。</summary>
        private static bool TryFindChestAt(string spec, string role, out (GameLocation loc, Point tile, Chest chest) found, out string error)
        {
            found = default;
            error = null;
            string text = spec?.Trim() ?? "";
            if (text.Length == 0)
            {
                error = $"{role}没写：用地点名加坐标，例如 'Farm 47,39'、'小屋#2 7,4'";
                return false;
            }
            var m = Regex.Match(text, @"^(.*?)[\s(（]*(\d{1,3})\s*[,，]\s*(\d{1,3})\s*[)）]?\s*$");
            string placeText = m.Success ? m.Groups[1].Value.Trim() : text;
            Point? tile = m.Success ? (Point?)new Point(int.Parse(m.Groups[2].Value), int.Parse(m.Groups[3].Value)) : null;

            var all = AllChests();
            string places = string.Join("、", all.Select(c => PlaceLabel(c.loc)).Distinct());
            var locs = placeText.Length == 0 ? new List<GameLocation> { Loc } : ResolvePlaces(placeText);
            if (locs.Count == 0)
            {
                error = $"{role}：不认识地点“{placeText}”。有箱子的地点：{places}";
                return false;
            }
            var privateLoc = locs.FirstOrDefault(l => !IsPublicChestLocation(l));
            if (privateLoc != null)
            {
                error = $"{PlaceLabel(privateLoc)} 是私人地点，里面的箱子不能动。";
                return false;
            }
            var inPlace = all.Where(c => locs.Contains(c.loc)).ToList();
            if (tile.HasValue)
            {
                var hit = inPlace.Where(c => c.tile == tile.Value).ToList();
                if (hit.Count > 0)
                {
                    found = hit[0];
                    return true;
                }
                error = $"{role}：{PlaceLabel(locs[0])} 的 ({tile.Value.X},{tile.Value.Y}) 不是箱子。"
                    + (inPlace.Count > 0 ? $"这个地点的箱子在：{string.Join("、", inPlace.Select(c => ChestRef(c.loc, c.tile)))}" : $"这个地点没有箱子；有箱子的地点：{places}");
                return false;
            }
            if (inPlace.Count == 1)
            {
                found = inPlace[0];
                return true;
            }
            error = inPlace.Count == 0
                ? $"{role}：{PlaceLabel(locs[0])} 没有箱子。有箱子的地点：{places}"
                : $"{role}：{PlaceLabel(locs[0])} 有 {inPlace.Count} 个箱子，请加坐标：{string.Join("、", inPlace.Select(c => ChestRef(c.loc, c.tile)))}";
            return false;
        }

        /// <summary>items：空=全部；逗号分隔，每项是类别名（工具/鱼获/…）就按类别，否则按物品名。</summary>
        private static Func<Item, bool> ChestMoveFilter(string items)
        {
            if (string.IsNullOrWhiteSpace(items))
                return _ => true;
            var preds = new List<Func<Item, bool>>();
            foreach (var token in items.Split(new[] { ',', '，', '、', ';', '；' }, StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
            {
                string bucket = ResolveBucketName(token);
                if (bucket != null)
                {
                    preds.Add(i => ItemBucket(i) == bucket);
                }
                else
                {
                    preds.Add(ItemFilter(token));
                }
            }
            return preds.Count == 0 ? (_ => true) : i => preds.Any(p => p(i));
        }

        /// <summary>背包里最靠后的空格（尽量不动快捷栏）。物品直接放进空格，不和别的堆合并，这样搬运中始终能按对象找回它。</summary>
        private static int FreeInventorySlot()
        {
            for (int i = Math.Min(Player.Items.Count, Player.MaxItems) - 1; i >= 0; i--)
                if (Player.Items[i] == null)
                    return i;
            return -1;
        }

        private IEnumerable<object> GoToChest(GameLocation loc, Point tile, Outcome o)
        {
            if (!Loc.NameOrUniqueName.Equals(loc.NameOrUniqueName, StringComparison.OrdinalIgnoreCase))
            {
                foreach (var s in TravelInner(loc.NameOrUniqueName, o, exactName: true))
                    yield return s;
                if (!o.Ok)
                    yield break;
                if (!Loc.NameOrUniqueName.Equals(loc.NameOrUniqueName, StringComparison.OrdinalIgnoreCase))
                {
                    o.Fail($"没能到达 {PlaceLabel(loc)}（可能被剧情打断了）");
                    yield break;
                }
            }
            var adj = new Outcome();
            foreach (var s in GoAdjacent(tile, adj))
                yield return s;
            if (adj.Ok)
                o.Succeed();
            else
                o.Fail(adj.Message);
        }

        private static string StackList(IEnumerable<Item> list) => string.Join("、", list.Select(i => $"{i.DisplayName}x{i.Stack}"));

        /// <summary>chest_move：把一个箱子里的东西（可按名字/类别筛）整批搬到另一个箱子，可跨地点，自己走过去。</summary>
        public IEnumerable<object> ChestMove(string from, string to, string items, bool dryRun)
        {
            if (!TryFindChestAt(from, "源箱子", out var src, out string err) || !TryFindChestAt(to, "目标箱子", out var dst, out err))
            {
                yield return ActionResult.Fail(err);
                yield break;
            }
            if (src.chest == dst.chest)
            {
                yield return ActionResult.Fail("from 和 to 是同一个箱子");
                yield break;
            }
            if (dst.chest.SpecialChestType == Chest.SpecialChestTypes.MiniShippingBin)
            {
                yield return ActionResult.Fail("目标是迷你出货箱，里面的东西当晚就卖掉了，不能当搬运目标");
                yield break;
            }
            string srcLabel = ChestRef(src.loc, src.tile);
            string dstLabel = ChestRef(dst.loc, dst.tile);
            var match = ChestMoveFilter(items);
            List<Item> Matched() => src.chest.GetItemsForPlayer().Where(i => i != null && match(i)).ToList();

            var matched = Matched();
            if (matched.Count == 0)
            {
                yield return ActionResult.Fail($"{srcLabel} 里没有符合{(string.IsNullOrWhiteSpace(items) ? "" : $"“{items}”")}的东西。{ChestSummary(src.chest)}");
                yield break;
            }
            int total = matched.Count;

            if (dryRun)
            {
                int used = dst.chest.GetItemsForPlayer().Count(i => i != null);
                int free = dst.chest.GetActualCapacity() - used;
                string more = matched.Count > 40 ? $"……还有 {matched.Count - 40} 样" : "";
                yield return ActionResult.Success($"dry_run（没搬）：从 {srcLabel} 搬到 {dstLabel}：{total} 样共 {matched.Sum(i => i.Stack)} 个：{StackList(matched.Take(40))}{more}。"
                    + $"目标箱子 {used}/{dst.chest.GetActualCapacity()} 格，空位 {free} 个"
                    + (free < total ? "（空位可能不够，能叠进已有堆的除外；装不下的会放回源箱子）" : ""));
                yield break;
            }

            // 单次动作最多 300 秒，超时会被直接中止；所以 200 秒后不再开始新的一趟，留出收尾的时间
            int start = Game1.ticks;
            bool CanStartTrip() => Game1.ticks - start < 200 * 60;

            var carrying = new List<Item>();
            var detail = new Dictionary<string, int>();
            int moved = 0, vanished = 0;
            string stop = null;
            bool cannotWalk = false;
            MainThread.Progress = $"搬箱子：0 / {total} 样";

            while (true)
            {
                // 1) 去源箱子，拿：背包有空格才拿，拿多少从箱子里移除多少
                var o = new Outcome();
                foreach (var s in GoToChest(src.loc, src.tile, o))
                    yield return s;
                if (!o.Ok)
                {
                    stop = $"走不到源箱子：{o.Message}";
                    cannotWalk = true;
                    break;
                }
                foreach (var item in Matched())
                {
                    int slot = FreeInventorySlot();
                    if (slot < 0)
                        break;
                    if (!Player.couldInventoryAcceptThisItem(item))
                        continue;
                    src.chest.GetItemsForPlayer().Remove(item);
                    Player.Items[slot] = item;
                    carrying.Add(item);
                }
                src.chest.clearNulls();
                yield return null;
                if (carrying.Count == 0)
                {
                    if (Matched().Count > 0)
                        stop = "背包没有空位，拿不了";
                    break;
                }

                // 2) 去目标箱子，放；放不下的留在背包里下一轮再试
                o = new Outcome();
                foreach (var s in GoToChest(dst.loc, dst.tile, o))
                    yield return s;
                if (!o.Ok)
                {
                    stop = $"走不到目标箱子：{o.Message}";
                    cannotWalk = true;
                    break;
                }
                int deposited = 0;
                for (int k = 0; k < carrying.Count; k++)
                {
                    var item = carrying[k];
                    int idx = Player.Items.IndexOf(item);
                    if (idx < 0)
                    {
                        vanished++; // 路上被游戏自动处理了（比如穿上了）
                        carrying.RemoveAt(k--);
                        continue;
                    }
                    string name = item.DisplayName;
                    int before = item.Stack;
                    var left = dst.chest.addItem(item);
                    int put = before - (left?.Stack ?? 0);
                    if (put > 0)
                    {
                        detail[name] = (detail.TryGetValue(name, out int d) ? d : 0) + put;
                        deposited += put;
                    }
                    if (left == null)
                    {
                        Player.Items[idx] = null;
                        moved++;
                        carrying.RemoveAt(k--);
                    }
                    else if (!ReferenceEquals(left, item))
                    {
                        Player.Items[idx] = left;
                        carrying[k] = left;
                    }
                }
                dst.chest.clearNulls();
                MainThread.Progress = $"搬箱子：{moved} / {total} 样";
                yield return null;

                if (carrying.Count > 0 && deposited == 0)
                {
                    stop = "目标箱子装不下了";
                    break;
                }
                if (carrying.Count == 0 && Matched().Count == 0)
                    break;
                if (!CanStartTrip())
                {
                    stop = "时间快到了（单次动作最多 5 分钟），先停在这里";
                    break;
                }
            }

            // 3) 收尾：没放下的东西放回源箱子（走得动、时间够才回去），否则留在背包里并如实报告
            var notTaken = Matched();
            string unfit = carrying.Count > 0 ? StackList(carrying) : null;
            bool returned = false;
            if (carrying.Count > 0 && !cannotWalk && CanStartTrip())
            {
                var o = new Outcome();
                foreach (var s in GoToChest(src.loc, src.tile, o))
                    yield return s;
                if (o.Ok)
                {
                    for (int k = 0; k < carrying.Count; k++)
                    {
                        var item = carrying[k];
                        int idx = Player.Items.IndexOf(item);
                        if (idx < 0)
                        {
                            vanished++;
                            carrying.RemoveAt(k--);
                            continue;
                        }
                        var left = src.chest.addItem(item);
                        if (left == null)
                        {
                            Player.Items[idx] = null;
                            carrying.RemoveAt(k--);
                        }
                        else if (!ReferenceEquals(left, item))
                        {
                            Player.Items[idx] = left;
                            carrying[k] = left;
                        }
                    }
                    src.chest.clearNulls();
                    returned = true;
                }
            }
            yield return null;

            var sb = new StringBuilder($"从 {srcLabel} 搬到 {dstLabel}：{moved} 样");
            if (detail.Count > 0)
                sb.Append($"；明细：{string.Join("、", detail.Select(kv => $"{kv.Key}x{kv.Value}"))}");
            if (unfit != null)
            {
                sb.Append($"；装不下的：{unfit}");
                if (returned && carrying.Count == 0)
                    sb.Append($"（已放回 {PlaceLabel(src.loc)} 的源箱子）");
                else
                    sb.Append($"（{(returned ? "源箱子也满了，" : "没能走回去，")}还在背包里：{StackList(carrying)}，现在人在 {PlaceLabel(Loc)}）");
            }
            if (notTaken.Count > 0)
                sb.Append($"；没搬的 {notTaken.Count} 样还在 {PlaceLabel(src.loc)} 的源箱子里：{StackList(notTaken.Take(15))}{(notTaken.Count > 15 ? "……" : "")}");
            if (vanished > 0)
                sb.Append($"；另有 {vanished} 样路上被游戏自动处理了（比如自动穿上），不在背包里了");
            if (stop != null)
                sb.Append($"。停下的原因：{stop}");
            sb.Append(stop != null || unfit != null || notTaken.Count > 0 ? "。所有东西都还在源箱子、目标箱子或背包里，没有丢" : "");

            yield return moved == 0 && detail.Count == 0
                ? ActionResult.Fail(sb.ToString())
                : ActionResult.Success(sb.ToString());
        }
    }
}
