using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using StardewValley;
using StardewValley.Objects;
using StardewValley.Tools;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        // ───────────────────────── 工具锁定：斧头、镐子、锄头、水壶、鱼竿、最好的武器要一直带在身上 ─────────────────────────

        private sealed class LoadoutSlot
        {
            public string Label;
            public Func<Item, bool> Is;
            public Func<Item, (int, int, int)> Rank;
        }

        private sealed class LoadoutEntry
        {
            public LoadoutSlot Slot;
            /// <summary>背包里这一类里最好的一件（没有为 null）。</summary>
            public Item Held;
            /// <summary>背包和箱子里这一类最好的一件；背包里的和箱子里的一样好时算背包里的。</summary>
            public Item Best;
            /// <summary>Best 在箱子里时，它所在的箱子；否则为 null。</summary>
            public (GameLocation loc, Point tile, Chest chest)? Source;
            public bool NeedMove;
        }

        private static readonly LoadoutSlot WeaponSlot = new LoadoutSlot
        {
            Label = "武器",
            Is = i => i is MeleeWeapon w && !w.isScythe(),
            Rank = i => { var w = (MeleeWeapon)i; return (w.maxDamage.Value, w.speed.Value, w.minDamage.Value); }
        };

        private static readonly LoadoutSlot[] LoadoutSlots =
        {
            new LoadoutSlot { Label = "斧头", Is = i => i is Axe, Rank = i => (((Tool)i).UpgradeLevel, 0, 0) },
            new LoadoutSlot { Label = "镐子", Is = i => i is Pickaxe, Rank = i => (((Tool)i).UpgradeLevel, 0, 0) },
            new LoadoutSlot { Label = "锄头", Is = i => i is Hoe, Rank = i => (((Tool)i).UpgradeLevel, 0, 0) },
            new LoadoutSlot { Label = "水壶", Is = i => i is WateringCan, Rank = i => (((Tool)i).UpgradeLevel, 0, 0) },
            new LoadoutSlot { Label = "鱼竿", Is = i => i is FishingRod, Rank = i => (RodScore((FishingRod)i), 0, 0) },
            WeaponSlot
        };

        private static bool loadoutFullWarned;

        private static int RankCompare((int, int, int) a, (int, int, int) b) => Comparer<(int, int, int)>.Default.Compare(a, b);

        /// <summary>每一类工具：背包里最好的、背包和箱子里最好的、要不要从箱子里搬。只读，不动任何东西。</summary>
        private static List<LoadoutEntry> PlanLoadout(bool allowUpgradeFromChest = false)
        {
            var chests = AllChests();
            var plan = new List<LoadoutEntry>();
            foreach (var slot in LoadoutSlots)
            {
                Item held = null;
                foreach (var it in Player.Items)
                    if (it != null && slot.Is(it) && (held == null || RankCompare(slot.Rank(it), slot.Rank(held)) > 0))
                        held = it;

                Item inChest = null;
                (GameLocation loc, Point tile, Chest chest) src = default;
                foreach (var c in chests)
                    foreach (var it in c.chest.GetItemsForPlayer())
                        if (it != null && slot.Is(it) && (inChest == null || RankCompare(slot.Rank(it), slot.Rank(inChest)) > 0))
                        {
                            inChest = it;
                            src = c;
                        }

                var entry = new LoadoutEntry { Slot = slot, Held = held, Best = held };
                if (inChest != null && (held == null || (allowUpgradeFromChest && RankCompare(slot.Rank(inChest), slot.Rank(held)) > 0)))
                {
                    entry.Best = inChest;
                    entry.Source = src;
                    entry.NeedMove = true;
                }
                plan.Add(entry);
            }
            return plan;
        }

        /// <summary>把计划里要搬的从箱子搬进背包，返回每一类的结果说明。背包满了放回去，只在日志里提醒一次。</summary>
        private static Dictionary<LoadoutSlot, string> ApplyLoadout(List<LoadoutEntry> plan)
        {
            var outcome = new Dictionary<LoadoutSlot, string>();
            bool anyFull = false;
            foreach (var e in plan.Where(p => p.NeedMove))
            {
                var item = e.Best;
                var (loc, tile, chest) = e.Source.Value;
                string place = ChestRef(loc, tile);
                var list = chest.GetItemsForPlayer();
                if (!list.Contains(item))
                {
                    outcome[e.Slot] = "箱子里的已经不在了，没搬";
                    continue;
                }
                if (!Player.couldInventoryAcceptThisItem(item))
                {
                    anyFull = true;
                    outcome[e.Slot] = $"背包满了，{item.DisplayName} 还在 {place}";
                    continue;
                }
                int index = list.IndexOf(item);
                list.Remove(item);
                var left = Player.addItemToInventory(item);
                if (left != null)
                {
                    anyFull = true;
                    list.Insert(Math.Min(Math.Max(index, 0), list.Count), left);
                    outcome[e.Slot] = $"背包满了，{item.DisplayName} 放回了 {place}";
                }
                else
                {
                    outcome[e.Slot] = $"已把 {item.DisplayName} 从 {place} 搬进背包";
                }
                chest.clearNulls();
            }
            if (anyFull && !loadoutFullWarned)
                LogMonitor?.Log("工具锁定：背包满了，没法把箱子里的工具拿回身上。", StardewModdingAPI.LogLevel.Warn);
            loadoutFullWarned = anyFull;
            return outcome;
        }

        /// <summary>每类工具（斧头、镐子、锄头、水壶、鱼竿、最好的武器）都带一把在身上；默认仅缺工具时从箱子补，不抢队友的高级工具。</summary>
        public static void EnsureLoadout(bool allowUpgradeFromChest = false)
        {
            if (Game1.player?.Items == null || Game1.getFarm() == null)
                return;
            ApplyLoadout(PlanLoadout(allowUpgradeFromChest));
        }

        /// <summary>
        /// 存东西时用的“不许存”判断：
        /// - allowDuplicateTools=false（tidy_backpack）：每类核心工具保护背包里最好的那一把，多余低级工具允许存箱；
        /// - allowDuplicateTools=true（store_items 显式点名）：同类工具若背包有 ≥2 把，允许存走任意点名那把（至少还留 1 把在身上）。
        /// </summary>
        internal static Func<Item, bool> StorageLock(bool allowDuplicateTools = false)
        {
            var slotCounts = new Dictionary<LoadoutSlot, int>();
            var slotBest = new Dictionary<LoadoutSlot, Item>();
            var otherToolCounts = new Dictionary<Type, int>();
            try
            {
                foreach (var it in Player.Items)
                {
                    if (it == null)
                        continue;
                    var slot = LoadoutSlots.FirstOrDefault(s => s.Is(it));
                    if (slot != null)
                    {
                        slotCounts[slot] = slotCounts.GetValueOrDefault(slot) + 1;
                        if (!slotBest.TryGetValue(slot, out var cur) || RankCompare(slot.Rank(it), slot.Rank(cur)) > 0)
                            slotBest[slot] = it;
                    }
                    else if (it is Tool)
                    {
                        var t = it.GetType();
                        otherToolCounts[t] = otherToolCounts.GetValueOrDefault(t) + 1;
                    }
                }
            }
            catch
            {
                return i => i is Tool;
            }

            return i =>
            {
                if (i is not Tool)
                    return false;
                var slot = LoadoutSlots.FirstOrDefault(s => s.Is(i));
                if (slot != null)
                {
                    int cnt = slotCounts.GetValueOrDefault(slot);
                    if (cnt <= 1)
                        return true;
                    return allowDuplicateTools ? false : slotBest.TryGetValue(slot, out var best) && ReferenceEquals(i, best);
                }
                return otherToolCounts.GetValueOrDefault(i.GetType()) <= 1;
            };
        }

        /// <summary>loadout_check：报告每类工具身上有没有、最好的在哪、要不要搬；dry_run=false 时真的搬。</summary>
        public IEnumerable<object> LoadoutCheck(bool dryRun)
        {
            var plan = PlanLoadout(allowUpgradeFromChest: false);
            var outcome = dryRun ? new Dictionary<LoadoutSlot, string>() : ApplyLoadout(plan);
            var sb = new System.Text.StringBuilder();
            sb.AppendLine(dryRun ? "工具检查（dry_run，只看不搬）：" : "工具检查（已执行）：");
            foreach (var e in plan)
            {
                string held = e.Held != null ? e.Held.DisplayName : "缺";
                if (e.Held == null && Player.toolBeingUpgraded.Value is Tool upgrading && e.Slot.Is(upgrading))
                    held = $"缺（{ToolUpgradeStatus()}）";
                string best = e.Best == null
                    ? "没有（背包和箱子里都找不到）"
                    : e.Source.HasValue
                        ? $"{e.Best.DisplayName}，在 {ChestRef(e.Source.Value.loc, e.Source.Value.tile)}"
                        : $"{e.Best.DisplayName}，在背包里";
                string move = !e.NeedMove ? "不用搬" : dryRun ? "需要从箱子搬进背包" : outcome.GetValueOrDefault(e.Slot, "没搬");
                sb.AppendLine($"- {e.Slot.Label}：身上 {held}；最好的 {best}；{move}");
            }
            yield return ActionResult.Success(sb.ToString().TrimEnd());
        }
    }
}
