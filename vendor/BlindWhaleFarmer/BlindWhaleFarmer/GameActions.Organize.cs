using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json.Nodes;
using Microsoft.Xna.Framework;
using StardewValley;
using StardewValley.Objects;
using SObject = StardewValley.Object;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        // ───────────────────────── 一键整理仓库与统一分类 ─────────────────────────
        // 1) 所有箱子整理（organize_chests）、日常顺手收纳（tidy_backpack / store_items / 回农场自动收战利品）
        //    与箱子搬运（chest_move）共用同一套官方常量分类 ItemBucket，确保平时不会破坏分类。
        // 2) 哪个箱子装哪类由当前“种类格数”决定（不被单格大堆叠抢主题）；产量大的类别一个箱子装不下或接近满时，
        //    自动分配离主箱最近的临近箱子作为同类扩展箱。

        private static readonly (string id, string label, string group)[] BucketDefs =
        {
            ("crops_veg", "蔬菜", "grp:crops"),
            ("crops_fruit", "水果", "grp:crops"),
            ("flowers", "花", "grp:crops"),
            ("seeds", "种子", "grp:seeds"),
            ("fertilizer", "肥料", "grp:seeds"),
            ("animal_raw", "动物产品", "grp:animal"),
            ("artisan", "工匠物品", "grp:animal"),
            ("syrup", "树液制品", "grp:animal"),
            ("cooking", "烹饪", "grp:cooking"),
            ("ingredients", "食材", "grp:cooking"),
            ("fish", "鱼", "grp:fish"),
            ("crab_sea", "蟹笼与海产", "grp:fish"),
            ("bait", "鱼饵", "grp:tackle"),
            ("tackle", "渔具", "grp:tackle"),
            ("ores_bars", "矿石与矿锭", "grp:resources"),
            ("building_res", "建材资源", "grp:resources"),
            ("machines", "加工机器", "grp:crafting"),
            ("crafting", "制作物品", "grp:crafting"),
            ("gems", "宝石", "grp:minerals"),
            ("minerals", "矿物与晶球", "grp:minerals"),
            ("artifacts", "古物", "grp:minerals"),
            ("monster_loot", "怪物战利品", "grp:monster"),
            ("forage", "采集", "grp:forage"),
            ("tools_weapons", "工具与武器", "grp:gear"),
            ("trinkets", "饰品", "grp:gear"),
            ("rings", "戒指", "grp:gear"),
            ("boots", "鞋子", "grp:gear"),
            ("clothing", "服饰与帽子", "grp:gear"),
            ("furniture", "家具与地板", "grp:misc"),
            ("books", "书籍", "grp:misc"),
            ("special_misc", "珍品与特殊道具", "grp:misc"),
            ("trash", "垃圾", "grp:misc"),
        };

        private static readonly (string id, string label)[] GroupDefs =
        {
            ("grp:crops", "农作物与花"),
            ("grp:seeds", "种子与肥料"),
            ("grp:animal", "动物与工匠"),
            ("grp:cooking", "料理与食材"),
            ("grp:fish", "鱼与海产"),
            ("grp:tackle", "鱼饵与渔具"),
            ("grp:resources", "资源与矿石"),
            ("grp:crafting", "机器与制作"),
            ("grp:minerals", "宝石矿物与古物"),
            ("grp:monster", "怪物战利品"),
            ("grp:forage", "野外采集"),
            ("grp:gear", "装备与穿戴"),
            ("grp:misc", "杂项"),
        };

        private static readonly Dictionary<string, string> BucketLabelMap =
            BucketDefs.ToDictionary(x => x.id, x => x.label, StringComparer.OrdinalIgnoreCase);

        private static readonly Dictionary<string, string> BucketGroupMap =
            BucketDefs.ToDictionary(x => x.id, x => x.group, StringComparer.OrdinalIgnoreCase);

        private static readonly Dictionary<string, string> GroupLabelMap =
            GroupDefs.ToDictionary(x => x.id, x => x.label, StringComparer.OrdinalIgnoreCase);

        private static readonly string[] BucketNames = BucketDefs.Select(x => x.label).ToArray();

        private static readonly Dictionary<string, string> LegacyBucketUpgrade = new(StringComparer.OrdinalIgnoreCase)
        {
            ["seeds_fert"] = "grp:seeds",
            ["bait_tackle"] = "grp:tackle",
            ["materials"] = "grp:crafting",
            ["gems_minerals"] = "grp:minerals",
            ["gear_furniture"] = "grp:gear",
            ["gear_tools"] = "grp:gear",
            ["grp:gear_misc"] = "grp:misc",
            ["trash_misc"] = "trash",
        };

        internal static string NormalizeRuleBucketId(string id) =>
            id != null && LegacyBucketUpgrade.TryGetValue(id.Trim(), out var mapped) ? mapped : (id?.Trim() ?? "");

        internal static bool IsGroupId(string id) =>
            !string.IsNullOrEmpty(id) && id.StartsWith("grp:", StringComparison.OrdinalIgnoreCase);

        internal static string GroupOfBucket(string subId) =>
            subId != null && BucketGroupMap.TryGetValue(subId, out var g) ? g : "grp:misc";

        internal static string GroupLabel(string grpId) =>
            grpId != null && GroupLabelMap.TryGetValue(grpId, out var lbl) ? lbl : "杂项";

        /// <summary>兼容 26 细分类 / 12 大类 / 旧 11 类别名（供 chest_move 与面板通用）。</summary>
        private static readonly Dictionary<string, string> BucketAliases = new(StringComparer.OrdinalIgnoreCase)
        {
            ["农产品"] = "蔬菜",
            ["作物"] = "蔬菜",
            ["农作物"] = "蔬菜",
            ["农作物与花"] = "蔬菜",
            ["花朵"] = "花",
            ["种子与肥料"] = "种子",
            ["畜牧"] = "动物产品",
            ["蛋奶畜产"] = "动物产品",
            ["畜牧与工匠品"] = "工匠物品",
            ["工匠品"] = "工匠物品",
            ["工匠制品"] = "工匠物品",
            ["料理"] = "烹饪",
            ["食物"] = "烹饪",
            ["料理与食材"] = "烹饪",
            ["鱼获"] = "鱼",
            ["鱼类"] = "鱼",
            ["鱼获与海产"] = "鱼",
            ["海产"] = "蟹笼与海产",
            ["贝壳"] = "蟹笼与海产",
            ["鱼籽"] = "蟹笼与海产",
            ["蟹笼贝壳与鱼籽"] = "蟹笼与海产",
            ["钓具"] = "渔具",
            ["鱼饵与渔具"] = "渔具",
            ["矿石"] = "矿石与矿锭",
            ["矿锭"] = "矿石与矿锭",
            ["素材"] = "建材资源",
            ["建材"] = "建材资源",
            ["资源"] = "建材资源",
            ["矿石与建材"] = "建材资源",
            ["机器"] = "加工机器",
            ["制作"] = "制作物品",
            ["建材与机器"] = "制作物品",
            ["矿物"] = "矿物与晶球",
            ["晶球"] = "矿物与晶球",
            ["宝石矿物与古物"] = "矿物与晶球",
            ["宝石与矿物"] = "宝石",
            ["怪物"] = "怪物战利品",
            ["战利品"] = "怪物战利品",
            ["野外"] = "采集",
            ["采集与野外"] = "采集",
            ["采集与蘑菇"] = "采集",
            ["蘑菇"] = "采集",
            ["工具"] = "工具与武器",
            ["装备"] = "工具与武器",
            ["武器"] = "工具与武器",
            ["工具与武器"] = "工具与武器",
            ["工具武器与穿戴"] = "工具与武器",
            ["装备工具与家具"] = "工具与武器",
            ["饰品"] = "饰品",
            ["戒指"] = "戒指",
            ["鞋子"] = "鞋子",
            ["靴子"] = "鞋子",
            ["服饰"] = "服饰与帽子",
            ["服装"] = "服饰与帽子",
            ["帽子"] = "服饰与帽子",
            ["服饰与帽子"] = "服饰与帽子",
            ["家具"] = "家具与地板",
            ["书籍"] = "书籍",
            ["书"] = "书籍",
            ["技能书"] = "书籍",
            ["珍品"] = "珍品与特殊道具",
            ["珍品与特殊道具"] = "珍品与特殊道具",
            ["杂项"] = "珍品与特殊道具",
            ["杂物"] = "珍品与特殊道具",
            ["垃圾"] = "垃圾",
            ["垃圾与杂物"] = "垃圾",
        };

        /// <summary>平时产量大、容易超出一箱的类别：在有临近空箱时会更积极地预留同类扩展箱。</summary>
        private static readonly HashSet<string> HighVolumeBuckets = new()
        {
            "蔬菜", "水果", "鱼", "矿石与矿锭", "建材资源", "矿物与晶球", "动物产品", "工匠物品", "采集",
        };

        private static readonly HashSet<string> GeodeOrBoxIds = new()
        {
            "(O)535", "(O)536", "(O)537", "(O)749", "(O)275", "(O)791", "(O)MysteryBox", "(O)GoldenMysteryBox"
        };

        private static readonly HashSet<string> SeaForageIds = new()
        {
            "(O)152", "(O)153", "(O)157", // 海草、绿藻、白藻
            "(O)SeaJelly", "(O)RiverJelly", "(O)CaveJelly" // 海/河/洞穴凝胶
        };

        private static readonly HashSet<string> IslandFossilIds = new()
        {
            "(O)820", "(O)821", "(O)822", "(O)823", "(O)824", "(O)825", "(O)826", "(O)827", "(O)828"
        };

        private static readonly HashSet<string> AnimalExtraIds = new()
        {
            "(O)430", "(O)178", // 松露、干草
            "(O)413", "(O)437", "(O)439", "(O)680", "(O)857", // 五色史莱姆蛋
            "(O)GoldenAnimalCracker" // 金色动物饼干
        };

        private static readonly HashSet<string> CrabPotShellfishIds = new()
        {
            "(O)372", "(O)715", "(O)716", "(O)717", "(O)718", "(O)719", "(O)720", "(O)721", "(O)722", "(O)723"
        };

        private static readonly HashSet<string> CookingIngredientIds = new()
        {
            "(O)245", "(O)246", "(O)247", "(O)419", "(O)423", "(O)917" // 糖、大麦粉、油、醋、大米、齐氏调味料
        };

        private static readonly HashSet<string> CraftingExtraIds = new()
        {
            "(O)913", "(O)915", "(O)441" // 施肥器、加压喷头、爆炸弹丸
        };

        internal static string BucketLabel(string bucketId)
        {
            if (string.IsNullOrEmpty(bucketId)) return "珍品与特殊道具";
            if (GroupLabelMap.TryGetValue(bucketId, out var gl)) return gl;
            return BucketLabelMap.TryGetValue(bucketId, out var lbl) ? lbl : "珍品与特殊道具";
        }

        /// <summary>把用户输入/ID/旧类别名解析成标准类别名；不是类别名返回 null。</summary>
        private static string ResolveBucketName(string token)
        {
            if (string.IsNullOrWhiteSpace(token))
                return null;
            string t = token.Trim();
            if (BucketLabelMap.TryGetValue(t, out var byId))
                return byId;
            if (BucketNames.Contains(t))
                return t;
            return BucketAliases.TryGetValue(t, out var mapped) ? mapped : null;
        }

        private static readonly Dictionary<string, string> ToolFamilyCanon = new(StringComparer.OrdinalIgnoreCase)
        {
            ["(T)CopperAxe"] = "(T)Axe",
            ["(T)SteelAxe"] = "(T)Axe",
            ["(T)GoldAxe"] = "(T)Axe",
            ["(T)IridiumAxe"] = "(T)Axe",
            ["(T)CopperHoe"] = "(T)Hoe",
            ["(T)SteelHoe"] = "(T)Hoe",
            ["(T)GoldHoe"] = "(T)Hoe",
            ["(T)IridiumHoe"] = "(T)Hoe",
            ["(T)CopperPickaxe"] = "(T)Pickaxe",
            ["(T)SteelPickaxe"] = "(T)Pickaxe",
            ["(T)GoldPickaxe"] = "(T)Pickaxe",
            ["(T)IridiumPickaxe"] = "(T)Pickaxe",
            ["(T)CopperWateringCan"] = "(T)WateringCan",
            ["(T)SteelWateringCan"] = "(T)WateringCan",
            ["(T)GoldWateringCan"] = "(T)WateringCan",
            ["(T)IridiumWateringCan"] = "(T)WateringCan",
            ["(T)SteelPan"] = "(T)Pan",
            ["(T)GoldPan"] = "(T)Pan",
            ["(T)IridiumPan"] = "(T)Pan",
            ["(T)TrainingRod"] = "(T)BambooPole",
            ["(T)FiberglassRod"] = "(T)BambooPole",
            ["(T)IridiumRod"] = "(T)BambooPole",
            ["(T)AdvancedIridiumRod"] = "(T)BambooPole",
        };

        /// <summary>将可升级工具按“种”归并（如铜/钢/金/铱斧头统一匹配 (T)Axe）。</summary>
        internal static string CanonicalItemId(string qid) =>
            !string.IsNullOrEmpty(qid) && ToolFamilyCanon.TryGetValue(qid.Trim(), out var canon) ? canon : (qid ?? "");

        /// <summary>物品归到 32 个官方对齐的细分类 ID 之一。</summary>
        internal static string ItemBucketId(Item i)
        {
            if (i == null)
                return "special_misc";

            if (i.Category == SObject.baitCategory)
                return "bait";
            if (i.Category == SObject.tackleCategory)
                return "tackle";

            if (i is Furniture or Wallpaper || i.Category == SObject.furnitureCategory)
                return "furniture";

            if (i.GetType().Name == "Trinket"
                || (i.QualifiedItemId?.StartsWith("(TR)", StringComparison.OrdinalIgnoreCase) == true)
                || i.Category == SObject.trinketCategory)
                return "trinkets";
            if (i is Ring || i.Category == SObject.ringCategory)
                return "rings";
            if (i is Boots || i.Category == SObject.bootsCategory)
                return "boots";
            if (i is Hat or Clothing || i.Category is SObject.hatCategory or SObject.clothingCategory)
                return "clothing";
            if (i is Tool || i.Category is SObject.equipmentCategory or SObject.weaponCategory or SObject.toolCategory)
                return "tools_weapons";

            if (i is not SObject o)
                return "special_misc";

            string qid = o.QualifiedItemId ?? "";
            if (o.Type == "Arch" || IslandFossilIds.Contains(qid))
                return "artifacts";
            if (GeodeOrBoxIds.Contains(qid) || o.Type == "Minerals")
                return o.Category == SObject.GemCategory ? "gems" : "minerals";
            if (SeaForageIds.Contains(qid) || CrabPotShellfishIds.Contains(qid))
                return "crab_sea";
            if (AnimalExtraIds.Contains(qid))
                return "animal_raw";
            if (CookingIngredientIds.Contains(qid))
                return "ingredients";
            if (qid == "(O)382") // 煤炭
                return "ores_bars";
            if (qid == "(O)787") // 电池组
                return "building_res";
            if (qid == "(O)852") // 龙牙
                return "monster_loot";
            if (CraftingExtraIds.Contains(qid))
                return "crafting";
            if (qid == "(O)417") // 宝石甜莓
                return "crops_fruit";
            if (o.bigCraftable.Value)
                return "machines";
            if (qid == "(O)710" || o.Name?.Contains("Floor") == true || o.Name?.Contains("Path") == true)
            {
                if (o.Category == SObject.furnitureCategory)
                    return "furniture";
            }

            switch (o.Category)
            {
                case SObject.VegetableCategory:       return "crops_veg";
                case SObject.FruitsCategory:          return "crops_fruit";
                case SObject.flowersCategory:         return "flowers";
                case SObject.SeedsCategory:           return "seeds";
                case SObject.fertilizerCategory:      return "fertilizer";
                case SObject.EggCategory:
                case SObject.MilkCategory:
                case SObject.meatCategory:
                case SObject.sellAtPierresAndMarnies: return "animal_raw";
                case SObject.artisanGoodsCategory:    return "artisan";
                case SObject.syrupCategory:           return "syrup";
                case SObject.CookingCategory:         return "cooking";
                case SObject.ingredientsCategory:     return "ingredients";
                case SObject.FishCategory:            return "fish";
                case SObject.sellAtFishShopCategory:  return "crab_sea";
                case SObject.metalResources:          return "ores_bars";
                case SObject.buildingResources:       return "building_res";
                case SObject.BigCraftableCategory:    return "machines";
                case SObject.CraftingCategory:        return "crafting";
                case SObject.GemCategory:             return "gems";
                case SObject.mineralsCategory:        return "minerals";
                case SObject.monsterLootCategory:     return "monster_loot";
                case SObject.GreensCategory:          return "forage";
                case SObject.booksCategory:
                case SObject.skillBooksCategory:      return "books";
                case SObject.junkCategory:
                case SObject.litterCategory:          return "trash";
            }

            if (o.Type == "Crafting")
                return "crafting";
            if (o.Type == "Seeds")
                return "seeds";

            return "special_misc";
        }

        /// <summary>物品归到哪个细分类显示名。</summary>
        private static string ItemBucket(Item i) => BucketLabel(ItemBucketId(i));

        private sealed class LocationThemePlan
        {
            /// <summary>每个大类的主题箱列表：[0] 是主箱，[1..] 是按离主箱从近到远排列的同类扩展箱。</summary>
            public Dictionary<string, List<Chest>> HomeByBucket { get; } = new();
            /// <summary>每个箱子的显示主题（主箱标类别名，扩展箱标“类别名(扩展)”）。</summary>
            public Dictionary<Chest, List<string>> LabelsByChest { get; } = new();
            /// <summary>每个箱子归属的标准大类名列表。</summary>
            public Dictionary<Chest, List<string>> BucketsByChest { get; } = new();
            /// <summary>每个大类合并堆叠后预计占用的真实格数。</summary>
            public Dictionary<string, int> MergedSlots { get; } = new();
        }

        /// <summary>模拟堆叠合并，估算这批同类物品归位后真正需要占多少格（严格遵循品质/可堆叠规则）。</summary>
        private static int EstimateMergedSlots(IEnumerable<Item> bucketItems)
        {
            var stacks = new List<(Item sample, int count)>();
            foreach (var it in bucketItems)
            {
                int rem = Math.Max(1, it.Stack);
                int max = Math.Max(1, it.maximumStackSize());
                for (int k = 0; k < stacks.Count && rem > 0; k++)
                {
                    if (stacks[k].sample.canStackWith(it) && stacks[k].count < max)
                    {
                        int take = Math.Min(rem, max - stacks[k].count);
                        stacks[k] = (stacks[k].sample, stacks[k].count + take);
                        rem -= take;
                    }
                }
                while (rem > 0)
                {
                    int put = Math.Min(rem, max);
                    stacks.Add((it, put));
                    rem -= put;
                }
            }
            return stacks.Count;
        }

        /// <summary>
        /// 为同一地点的一组箱子规划主题：
        /// 1) 每个有物品的大类按「格数最多」挑一个主箱（优先独占未分配的箱子，避免大堆叠树液抢主题）；
        /// 2) 某大类合并后超过主箱容量，或高产量大类接近满且旁边有空箱（曼哈顿距离 <= 4）时，
        ///    自动分配离主箱最近的临近箱子作为同类扩展箱；
        /// 3) 箱子总数少于类别数时，才按剩余容量把小类合并进有空位的箱子。
        /// </summary>
        private static LocationThemePlan BuildLocationThemePlan(
            List<(Point tile, Chest chest)> pool,
            Func<Item, bool> locked = null)
        {
            var plan = new LocationThemePlan();
            if (pool.Count == 0)
                return plan;

            var items = pool.ToDictionary(c => c.chest, c => c.chest.GetItemsForPlayer().Where(i => i != null).ToList());
            var tileOf = pool.ToDictionary(c => c.chest, c => c.tile);
            var capOf = pool.ToDictionary(c => c.chest, c => c.chest.GetActualCapacity());
            var lockedSlots = pool.ToDictionary(c => c.chest, c => locked == null ? 0 : items[c.chest].Count(locked));
            var estUsed = pool.ToDictionary(c => c.chest, c => lockedSlots[c.chest]);

            foreach (var c in pool)
            {
                plan.LabelsByChest[c.chest] = new List<string>();
                plan.BucketsByChest[c.chest] = new List<string>();
            }

            int SlotCount(Chest chest, string bucket) =>
                items[chest].Count(i => (locked == null || !locked(i)) && ItemBucket(i) == bucket);
            int StackSum(Chest chest, string bucket) =>
                items[chest].Where(i => (locked == null || !locked(i)) && ItemBucket(i) == bucket).Sum(i => i.Stack);

            // 收集所有未锁定物品并按大类计算真实合并格数
            var movableByBucket = new Dictionary<string, List<Item>>();
            foreach (var c in pool)
            {
                foreach (var it in items[c.chest])
                {
                    if (locked != null && locked(it))
                        continue;
                    string b = ItemBucket(it);
                    if (!movableByBucket.TryGetValue(b, out var list))
                        movableByBucket[b] = list = new List<Item>();
                    list.Add(it);
                }
            }
            if (movableByBucket.Count == 0)
                return plan;

            foreach (var (b, list) in movableByBucket)
                plan.MergedSlots[b] = EstimateMergedSlots(list);

            int BucketOrder(string b)
            {
                int idx = Array.IndexOf(BucketNames, b);
                return idx >= 0 ? idx : 99;
            }

            // 格数多的大类优先挑箱子
            var buckets = movableByBucket.Keys
                .OrderByDescending(b => plan.MergedSlots[b])
                .ThenByDescending(b => movableByBucket[b].Sum(i => i.Stack))
                .ThenBy(BucketOrder)
                .ToList();

            var assigned = new HashSet<Chest>();

            // 第一步：为每个大类挑主箱
            foreach (var bucket in buckets)
            {
                var unused = pool.Where(c => !assigned.Contains(c.chest)).ToList();
                (Point tile, Chest chest) pick;
                if (unused.Count > 0)
                {
                    pick = unused
                        .OrderByDescending(c => SlotCount(c.chest, bucket))
                        .ThenByDescending(c => StackSum(c.chest, bucket))
                        .ThenByDescending(c => capOf[c.chest] - lockedSlots[c.chest])
                        .ThenBy(c => c.tile.X)
                        .ThenBy(c => c.tile.Y)
                        .First();
                }
                else
                {
                    // 箱子少于类别数，必须合箱：挑预计剩余格数最多的箱子
                    pick = pool
                        .OrderByDescending(c => capOf[c.chest] - estUsed[c.chest])
                        .ThenBy(c => plan.BucketsByChest[c.chest].Count)
                        .ThenByDescending(c => SlotCount(c.chest, bucket))
                        .ThenBy(c => c.tile.X)
                        .ThenBy(c => c.tile.Y)
                        .First();
                }
                plan.HomeByBucket[bucket] = new List<Chest> { pick.chest };
                plan.BucketsByChest[pick.chest].Add(bucket);
                plan.LabelsByChest[pick.chest].Add(bucket);
                assigned.Add(pick.chest);
                estUsed[pick.chest] += plan.MergedSlots[bucket];
            }

            // 重新准确估算某大类在其所有主题箱里的可用总容量
            int AssignedFreeCapacity(string bucket)
            {
                int total = 0;
                foreach (var c in plan.HomeByBucket[bucket])
                {
                    // 独占箱子用全部非锁定容量；共享箱子扣除其它大类的预估占用
                    int otherNeed = plan.BucketsByChest[c]
                        .Where(ob => ob != bucket)
                        .Sum(ob => plan.MergedSlots.TryGetValue(ob, out var m) ? m : 0);
                    total += Math.Max(0, capOf[c] - lockedSlots[c] - otherNeed);
                }
                return total;
            }

            // 第二步 A（刚需扩容）：某大类主箱装不下，立即分配离主箱最近的临近扩展箱
            for (int guard = 0; guard < pool.Count; guard++)
            {
                var overflowBucket = buckets
                    .Select(b => (bucket: b, overflow: plan.MergedSlots[b] - AssignedFreeCapacity(b)))
                    .Where(x => x.overflow > 0)
                    .OrderByDescending(x => x.overflow)
                    .ThenBy(x => BucketOrder(x.bucket))
                    .Select(x => x.bucket)
                    .FirstOrDefault();
                if (overflowBucket == null)
                    break;

                var existing = plan.HomeByBucket[overflowBucket];
                var primaryTile = tileOf[existing[0]];

                // 优先从未分配的箱子里选离主箱最近的；若全已分配，再从仍有余量的箱子里选离主箱最近的
                var unused = pool.Where(c => !assigned.Contains(c.chest)).ToList();
                Chest extra = null;
                if (unused.Count > 0)
                {
                    extra = unused
                        .OrderBy(c => Util.Manhattan(c.tile, primaryTile))
                        .ThenByDescending(c => SlotCount(c.chest, overflowBucket))
                        .ThenByDescending(c => capOf[c.chest] - lockedSlots[c.chest])
                        .ThenBy(c => c.tile.X)
                        .ThenBy(c => c.tile.Y)
                        .First().chest;
                }
                else
                {
                    var shareable = pool
                        .Where(c => !existing.Contains(c.chest) && capOf[c.chest] - estUsed[c.chest] > 0)
                        .OrderBy(c => Util.Manhattan(c.tile, primaryTile))
                        .ThenByDescending(c => capOf[c.chest] - estUsed[c.chest])
                        .FirstOrDefault();
                    extra = shareable.chest;
                }
                if (extra == null)
                    break;

                existing.Add(extra);
                plan.BucketsByChest[extra].Add(overflowBucket);
                plan.LabelsByChest[extra].Add($"{overflowBucket}(扩展)");
                assigned.Add(extra);
            }

            // 第二步 B（高产量预留扩容）：还有未分配的临近箱子（距离主箱 <= 4 格）时，
            // 给已比较满或高产量大类提前配一个隔壁扩展箱，平时收割/下矿不用频繁重新大整理
            const int NeighborMaxDist = 4;
            var skipPreAlloc = new HashSet<string>();
            for (int guard = 0; guard < pool.Count; guard++)
            {
                var unused = pool.Where(c => !assigned.Contains(c.chest)).ToList();
                if (unused.Count == 0)
                    break;

                string pickBucket = null;
                Chest pickNeighbor = null;
                double bestScore = -1;

                foreach (var b in buckets)
                {
                    if (skipPreAlloc.Contains(b))
                        continue;
                    int cap = Math.Max(1, AssignedFreeCapacity(b));
                    double ratio = (double)plan.MergedSlots[b] / cap;
                    bool isHighVol = HighVolumeBuckets.Contains(b);
                    bool qualifies = ratio >= 0.65 || (isHighVol && ratio >= 0.50);
                    if (!qualifies)
                        continue;

                    var primaryTile = tileOf[plan.HomeByBucket[b][0]];
                    var neighbor = unused
                        .Where(c => Util.Manhattan(c.tile, primaryTile) <= NeighborMaxDist)
                        .OrderBy(c => Util.Manhattan(c.tile, primaryTile))
                        .ThenByDescending(c => SlotCount(c.chest, b))
                        .ThenBy(c => c.tile.X)
                        .ThenBy(c => c.tile.Y)
                        .FirstOrDefault();
                    if (neighbor.chest == null)
                    {
                        skipPreAlloc.Add(b);
                        continue;
                    }

                    // 分数越高越优先配临近箱：占用率高、属于高产量大类优先
                    double score = ratio + (isHighVol ? 0.15 : 0.0);
                    if (score > bestScore)
                    {
                        bestScore = score;
                        pickBucket = b;
                        pickNeighbor = neighbor.chest;
                    }
                }

                if (pickBucket == null || pickNeighbor == null)
                    break;

                plan.HomeByBucket[pickBucket].Add(pickNeighbor);
                plan.BucketsByChest[pickNeighbor].Add(pickBucket);
                plan.LabelsByChest[pickNeighbor].Add($"{pickBucket}(扩展)");
                assigned.Add(pickNeighbor);
            }

            return plan;
        }

        /// <summary>
        /// 确定性箱子整理（同步主线程执行，供面板 HTTP 与 organize_chests 共用）：
        /// 1) 先用 modData["stardew-watch/chestId"] 追踪被推走的非空箱子，再回退坐标匹配；
        /// 2) 锁定箱（locked）完全跳过；
        /// 3) 优先级：单物品绑定 > 18 细分类绑定 > 兜底（strictMode=true 时不碰未绑定箱，false 时仅在未绑定且未锁定箱中走主题聚合）。
        /// </summary>
        internal static JsonObject OrganizeChestsImmediate(string where, bool dryRun)
        {
            if (!StardewModdingAPI.Context.IsWorldReady)
                return new JsonObject { ["ok"] = false, ["error"] = "世界尚未就绪" };

            string w = where?.Trim();
            bool all = string.Equals(w, "all", StringComparison.OrdinalIgnoreCase) || w == "全部";
            bool farmOnly = string.IsNullOrEmpty(w) || string.Equals(w, "farm", StringComparison.OrdinalIgnoreCase);
            GameLocation only = null;
            string note = "";
            if (!all && !farmOnly)
            {
                only = ResolvePlace(w);
                if (only == null)
                    note = $"没认出地点“{w}”，按 where=farm 处理。\n";
            }

            var inScope = AllChests()
                .Where(c => all || (only != null ? c.loc == only : c.loc is Farm))
                .ToList();
            var chests = inScope
                .Where(c => !(c.loc is StardewValley.Locations.FarmHouse fh && c.chest == fh.fridge.Value))
                .Where(c => c.chest.SpecialChestType != Chest.SpecialChestTypes.MiniShippingBin)
                .ToList();

            if (chests.Count == 0)
            {
                return new JsonObject
                {
                    ["ok"] = false,
                    ["error"] = note + "没有找到可整理的箱子",
                    ["warnings"] = new JsonArray(),
                    ["moves"] = new JsonArray(),
                };
            }

            var rulesCfg = ChestRulesStore.Load();
            var items = chests.ToDictionary(c => c.chest, c => c.chest.GetItemsForPlayer().Where(i => i != null).ToList());
            var tileOf = chests.ToDictionary(c => c.chest, c => c.tile);
            var groups = chests.GroupBy(c => c.loc).ToList();
            var warnings = new JsonArray();
            var overflows = new JsonArray();
            var simChestsArr = new JsonArray();
            var overflowChests = new HashSet<Chest>();
            var moves = new List<(GameLocation loc, Chest src, Chest dst, Item item, int qty, string bucket, string reason)>();
            bool splitMode = string.Equals(rulesCfg.MultiChestMode, "split", StringComparison.OrdinalIgnoreCase);
            var report = new StringBuilder();
            var poolsByLoc = new Dictionary<GameLocation, List<(Point tile, Chest chest)>>();
            var lockedSet = new HashSet<Chest>();

            string LocKey(GameLocation loc) => loc is Farm ? "Farm" : loc is StardewValley.Locations.IslandWest ? "IslandWest" : PlaceLabel(loc);
            string ChestTag(Chest chest) => $"({tileOf[chest].X},{tileOf[chest].Y})";

            foreach (var g in groups)
            {
                var pool = g.Select(c => (c.tile, c.chest)).ToList();
                poolsByLoc[g.Key] = pool;
                string locKey = LocKey(g.Key);
                var locRules = rulesCfg.Chests
                    .Where(r => string.Equals(r.Location, locKey, StringComparison.OrdinalIgnoreCase))
                    .ToList();

                var ruleByChest = new Dictionary<Chest, ChestRuleEntry>();
                var p1Spec = new Dictionary<string, List<(Chest chest, HashSet<int> q)>>(StringComparer.OrdinalIgnoreCase);
                var p1Any = new Dictionary<string, List<Chest>>(StringComparer.OrdinalIgnoreCase);
                var p2Spec = new Dictionary<string, List<(Chest chest, HashSet<int> q)>>(StringComparer.OrdinalIgnoreCase);
                var p2Any = new Dictionary<string, List<Chest>>(StringComparer.OrdinalIgnoreCase);
                var p3Spec = new Dictionary<string, List<(Chest chest, HashSet<int> q)>>(StringComparer.OrdinalIgnoreCase);
                var p3Any = new Dictionary<string, List<Chest>>(StringComparer.OrdinalIgnoreCase);

                foreach (var r in locRules)
                {
                    var hit = ChestRulesStore.ReconcileChest(r, pool);
                    if (hit == null)
                    {
                        warnings.Add($"{locKey} 规则箱子 {(string.IsNullOrEmpty(r.Label) ? "" : r.Label + " ")}({r.X},{r.Y}) 在地图上未找到，已跳过");
                        continue;
                    }
                    var ch = hit.Value.chest;
                    ruleByChest[ch] = r;
                    if (r.Locked)
                    {
                        lockedSet.Add(ch);
                        continue;
                    }
                    foreach (var rawIid in r.Items)
                    {
                        var (rawKey, qs) = ChestRulesStore.ParseRuleToken(rawIid);
                        string iid = CanonicalItemId(rawKey);
                        if (string.IsNullOrEmpty(iid)) continue;
                        if (qs != null)
                        {
                            if (!p1Spec.TryGetValue(iid, out var lst)) p1Spec[iid] = lst = new List<(Chest, HashSet<int>)>();
                            lst.Add((ch, qs));
                        }
                        else
                        {
                            if (!p1Any.TryGetValue(iid, out var lst)) p1Any[iid] = lst = new List<Chest>();
                            if (!lst.Contains(ch)) lst.Add(ch);
                        }
                    }
                    foreach (var rawBid in r.Buckets)
                    {
                        var (rawBase, qs) = ChestRulesStore.ParseRuleToken(rawBid);
                        string bid = NormalizeRuleBucketId(rawBase);
                        if (string.IsNullOrEmpty(bid)) continue;
                        bool isGrp = IsGroupId(bid);
                        var specMap = isGrp ? p3Spec : p2Spec;
                        var anyMap = isGrp ? p3Any : p2Any;
                        if (qs != null)
                        {
                            if (!specMap.TryGetValue(bid, out var lst)) specMap[bid] = lst = new List<(Chest, HashSet<int>)>();
                            lst.Add((ch, qs));
                        }
                        else
                        {
                            if (!anyMap.TryGetValue(bid, out var lst)) anyMap[bid] = lst = new List<Chest>();
                            if (!lst.Contains(ch)) lst.Add(ch);
                        }
                    }
                }

                var unlocked = g.Where(c => !lockedSet.Contains(c.chest)).ToList();
                var unboundPool = unlocked
                    .Where(c => !ruleByChest.TryGetValue(c.chest, out var r) || (r.Items.Count == 0 && r.Buckets.Count == 0))
                    .Select(c => (c.tile, c.chest))
                    .ToList();
                var unboundSet = unboundPool.Select(x => x.chest).ToHashSet();
                LocationThemePlan fallbackPlan = !rulesCfg.StrictMode && unboundPool.Count > 0
                    ? BuildLocationThemePlan(unboundPool, locked: _ => false)
                    : null;

                var fallbackChests = unboundPool
                    .Select(x => x.chest)
                    .OrderBy(ch => tileOf[ch].X)
                    .ThenBy(ch => tileOf[ch].Y)
                    .ToList();

                var simItems = new Dictionary<Chest, List<(Item sample, int count, bool isIn, Point? fromTile, string reason)>>();
                var simCap = new Dictionary<Chest, int>();
                foreach (var c in unlocked)
                {
                    simCap[c.chest] = c.chest.GetActualCapacity();
                    simItems[c.chest] = new List<(Item, int, bool, Point?, string)>();
                }

                List<Chest> TargetChestsFor(Item it, Chest srcChest, out string reason)
                {
                    string qid = CanonicalItemId(it.QualifiedItemId ?? "");
                    int iq = ChestRulesStore.ItemQuality(it);
                    if (p1Spec.TryGetValue(qid, out var p1s))
                    {
                        var matched = p1s.Where(x => x.q.Contains(iq)).Select(x => x.chest).Distinct().ToList();
                        if (matched.Count > 0) { reason = "指定物品(星级)"; return matched; }
                    }
                    if (p1Any.TryGetValue(qid, out var p1) && p1.Count > 0)
                    {
                        reason = "指定物品";
                        return p1;
                    }
                    string bid = ItemBucketId(it);
                    if (p2Spec.TryGetValue(bid, out var p2s))
                    {
                        var matched = p2s.Where(x => x.q.Contains(iq)).Select(x => x.chest).Distinct().ToList();
                        if (matched.Count > 0) { reason = "游戏细类(星级)"; return matched; }
                    }
                    if (p2Any.TryGetValue(bid, out var p2) && p2.Count > 0)
                    {
                        reason = "游戏细类";
                        return p2;
                    }
                    string gid = GroupOfBucket(bid);
                    if (p3Spec.TryGetValue(gid, out var p3s))
                    {
                        var matched = p3s.Where(x => x.q.Contains(iq)).Select(x => x.chest).Distinct().ToList();
                        if (matched.Count > 0) { reason = "大类(星级)"; return matched; }
                    }
                    if (p3Any.TryGetValue(gid, out var p3) && p3.Count > 0)
                    {
                        reason = "大类";
                        return p3;
                    }
                    if (!rulesCfg.StrictMode && fallbackPlan != null && unboundSet.Contains(srcChest)
                        && fallbackPlan.HomeByBucket.TryGetValue(ItemBucket(it), out var fb) && fb.Count > 0)
                    {
                        reason = "智能兜底";
                        return fb;
                    }
                    reason = null;
                    return null;
                }

                bool CanStackIntoSim(Chest dst, Item item)
                {
                    int max = Math.Max(1, item.maximumStackSize());
                    return simItems[dst].Any(s => s.sample.canStackWith(item) && s.count < max);
                }

                Chest PickBestChest(List<Chest> candidates, Item item, bool overflowOrder = false)
                {
                    if (candidates == null || candidates.Count == 0)
                        return null;
                    if (overflowOrder)
                    {
                        return candidates.FirstOrDefault(h => CanStackIntoSim(h, item))
                            ?? candidates.FirstOrDefault(h => simItems[h].Count < simCap[h]);
                    }
                    var stackable = candidates
                        .Where(h => CanStackIntoSim(h, item))
                        .OrderBy(h => simItems[h].Count)
                        .ThenBy(h => tileOf[h].X)
                        .ThenBy(h => tileOf[h].Y)
                        .FirstOrDefault();
                    if (stackable != null)
                        return stackable;
                    return candidates
                        .Where(h => simItems[h].Count < simCap[h])
                        .OrderBy(h => simItems[h].Count)
                        .ThenBy(h => tileOf[h].X)
                        .ThenBy(h => tileOf[h].Y)
                        .FirstOrDefault();
                }

                Chest PickFallbackChest(Item item) => PickBestChest(fallbackChests, item, false);

                void AddToSim(Chest dst, Item item, int qty, Point? fromTile = null, string reason = null)
                {
                    int rem = Math.Max(1, qty);
                    int max = Math.Max(1, item.maximumStackSize());
                    var list = simItems[dst];
                    bool isIn = fromTile.HasValue;
                    for (int k = 0; k < list.Count && rem > 0; k++)
                    {
                        if (list[k].sample.canStackWith(item) && list[k].count < max)
                        {
                            int take = Math.Min(rem, max - list[k].count);
                            list[k] = (list[k].sample, list[k].count + take, list[k].isIn || isIn, list[k].fromTile ?? fromTile, list[k].reason ?? reason);
                            rem -= take;
                        }
                    }
                    while (rem > 0)
                    {
                        int put = Math.Min(rem, max);
                        list.Add((item, put, isIn, fromTile, reason));
                        rem -= put;
                    }
                }

                // Identify split-eligible items (only when multiChestMode == "split" and targets >= 2)
                var splitItemSet = new HashSet<Item>();
                var splitGroups = new List<(Item sample, List<Chest> targets, string tgtKey, string reason, List<(Chest src, Item item)> entries)>();
                if (splitMode)
                {
                    foreach (var c in unlocked)
                    {
                        foreach (var it in items[c.chest])
                        {
                            if (it.maximumStackSize() <= 1) continue;
                            var targets = TargetChestsFor(it, c.chest, out string reason);
                            if (targets == null || targets.Count < 2) continue;
                            splitItemSet.Add(it);
                            string tgtKey = string.Join("|", targets.Select(t => $"{tileOf[t].X},{tileOf[t].Y}").OrderBy(s => s));
                            var grp = splitGroups.FirstOrDefault(g2 => g2.tgtKey == tgtKey && g2.sample.canStackWith(it));
                            if (grp.sample == null)
                            {
                                var ordTargets = targets.OrderBy(t => tileOf[t].X).ThenBy(t => tileOf[t].Y).ToList();
                                grp = (it, ordTargets, tgtKey, reason, new List<(Chest, Item)>());
                                splitGroups.Add(grp);
                            }
                            grp.entries.Add((c.chest, it));
                        }
                    }
                }

                // Pre-populate simItems with non-split items that stay in place
                foreach (var c in unlocked)
                {
                    foreach (var it in items[c.chest])
                    {
                        if (splitItemSet.Contains(it)) continue;
                        var targets = TargetChestsFor(it, c.chest, out _);
                        bool stays = (targets != null && targets.Contains(c.chest))
                            || (targets == null && rulesCfg.StrictMode && unboundSet.Contains(c.chest));
                        if (stays)
                            simItems[c.chest].Add((it, it.Stack, false, null, null));
                    }
                }

                // Pass 1: move misplaced non-split items (in overflowOrder when multiChestMode == "overflow")
                foreach (var c in unlocked)
                {
                    foreach (var item in items[c.chest])
                    {
                        if (splitItemSet.Contains(item)) continue;
                        var targets = TargetChestsFor(item, c.chest, out string reason);
                        bool stays = (targets != null && targets.Contains(c.chest))
                            || (targets == null && rulesCfg.StrictMode && unboundSet.Contains(c.chest));
                        if (stays)
                            continue;

                        if (targets != null && targets.Count > 0)
                        {
                            var dst = PickBestChest(targets, item, !splitMode);
                            if (dst != null)
                            {
                                AddToSim(dst, item, item.Stack, tileOf[c.chest], reason);
                                moves.Add((g.Key, c.chest, dst, item, item.Stack, ItemBucket(item), reason));
                                continue;
                            }
                            foreach (var tc in targets) overflowChests.Add(tc);
                            string tgtDesc = string.Join("/", targets.Select(ChestTag));
                            if (unboundSet.Contains(c.chest))
                            {
                                simItems[c.chest].Add((item, item.Stack, false, null, null));
                                overflowChests.Add(c.chest);
                                string msg = $"⚠ 目标箱 {tgtDesc} 已满，{item.DisplayName}×{item.Stack} 暂留容错箱 {ChestTag(c.chest)}";
                                warnings.Add(msg);
                                overflows.Add(msg);
                            }
                            else
                            {
                                var fb = PickFallbackChest(item);
                                if (fb != null)
                                {
                                    AddToSim(fb, item, item.Stack, tileOf[c.chest], "满箱溢出→容错箱");
                                    overflowChests.Add(fb);
                                    moves.Add((g.Key, c.chest, fb, item, item.Stack, ItemBucket(item), "满箱溢出→容错箱"));
                                    string msg = $"⚠ 目标箱 {tgtDesc} 已满，{item.DisplayName}×{item.Stack} 将溢出至容错箱 {ChestTag(fb)}";
                                    warnings.Add(msg);
                                    overflows.Add(msg);
                                }
                                else
                                {
                                    simItems[c.chest].Add((item, item.Stack, false, null, null));
                                    overflowChests.Add(c.chest);
                                    string msg = $"⚠ 目标箱 {tgtDesc} 与容错箱均已满，{item.DisplayName}×{item.Stack} 暂留 {ChestTag(c.chest)}";
                                    warnings.Add(msg);
                                    overflows.Add(msg);
                                }
                            }
                        }
                        else
                        {
                            if (!rulesCfg.StrictMode && fallbackPlan != null
                                && fallbackPlan.HomeByBucket.TryGetValue(ItemBucket(item), out var fbHomes))
                            {
                                var dst = PickBestChest(fbHomes, item, true) ?? PickFallbackChest(item);
                                if (dst != null && dst != c.chest)
                                {
                                    AddToSim(dst, item, item.Stack, tileOf[c.chest], "智能兜底");
                                    moves.Add((g.Key, c.chest, dst, item, item.Stack, ItemBucket(item), "智能兜底"));
                                    continue;
                                }
                            }
                            var fb = PickFallbackChest(item);
                            if (fb != null && fb != c.chest)
                            {
                                AddToSim(fb, item, item.Stack, tileOf[c.chest], "容错箱");
                                moves.Add((g.Key, c.chest, fb, item, item.Stack, ItemBucket(item), "容错箱"));
                            }
                            else
                            {
                                simItems[c.chest].Add((item, item.Stack, false, null, null));
                                if (fb == null && !unboundSet.Contains(c.chest))
                                {
                                    overflowChests.Add(c.chest);
                                    string msg = $"⚠ 无可用容错箱，{item.DisplayName}×{item.Stack} 暂留 {ChestTag(c.chest)}";
                                    warnings.Add(msg);
                                    overflows.Add(msg);
                                }
                            }
                        }
                    }
                }

                // Pass 2: direct single-hop quantity split when multiChestMode == "split"
                if (splitMode)
                {
                    foreach (var grp in splitGroups)
                    {
                        var sample = grp.sample;
                        int totalQty = grp.entries.Sum(e => e.item.Stack);
                        var eligible = grp.targets.Where(h => simItems[h].Count < simCap[h] || CanStackIntoSim(h, sample)).ToList();
                        if (eligible.Count == 0)
                        {
                            foreach (var tc in grp.targets) overflowChests.Add(tc);
                            string tgtDesc = string.Join("/", grp.targets.Select(ChestTag));
                            foreach (var (src, item) in grp.entries)
                            {
                                var fb = unboundSet.Contains(src) ? null : PickFallbackChest(item);
                                if (fb != null)
                                {
                                    AddToSim(fb, item, item.Stack, tileOf[src], "满箱溢出→容错箱");
                                    overflowChests.Add(fb);
                                    moves.Add((g.Key, src, fb, item, item.Stack, ItemBucket(item), "满箱溢出→容错箱"));
                                    string msg = $"⚠ 目标箱 {tgtDesc} 已满，{item.DisplayName}×{item.Stack} 将溢出至容错箱 {ChestTag(fb)}";
                                    warnings.Add(msg); overflows.Add(msg);
                                }
                                else
                                {
                                    simItems[src].Add((item, item.Stack, false, null, null));
                                    overflowChests.Add(src);
                                    string msg = $"⚠ 目标箱 {tgtDesc} 已满，{item.DisplayName}×{item.Stack} 暂留 {ChestTag(src)}";
                                    warnings.Add(msg); overflows.Add(msg);
                                }
                            }
                            continue;
                        }

                        if (totalQty < 2 || eligible.Count == 1)
                        {
                            var dst = grp.entries.Select(e => e.src).FirstOrDefault(s => eligible.Contains(s)) ?? eligible[0];
                            foreach (var (src, item) in grp.entries)
                            {
                                if (src == dst)
                                    AddToSim(dst, item, item.Stack, null, null);
                                else
                                {
                                    AddToSim(dst, item, item.Stack, tileOf[src], grp.reason);
                                    moves.Add((g.Key, src, dst, item, item.Stack, ItemBucket(item), grp.reason));
                                }
                            }
                            continue;
                        }

                        var cur = eligible.ToDictionary(h => h, h => grp.entries.Where(e => e.src == h).Sum(e => e.item.Stack));
                        int m = eligible.Count;
                        int baseQ = totalQty / m;
                        int remQ = totalQty % m;
                        var byCurDesc = eligible.OrderByDescending(h => cur[h]).ThenBy(h => tileOf[h].X).ThenBy(h => tileOf[h].Y).ToList();
                        var quota = new Dictionary<Chest, int>();
                        for (int idx = 0; idx < byCurDesc.Count; idx++)
                            quota[byCurDesc[idx]] = baseQ + (idx < remQ ? 1 : 0);

                        foreach (var h in eligible)
                        {
                            int kept = Math.Min(cur[h], quota[h]);
                            if (kept > 0)
                                AddToSim(h, sample, kept, null, null);
                        }

                        var surplus = new List<(Chest src, Item item, int avail)>();
                        foreach (var (src, item) in grp.entries)
                        {
                            if (!eligible.Contains(src))
                                surplus.Add((src, item, item.Stack));
                        }
                        foreach (var h in eligible)
                        {
                            int excess = cur[h] - quota[h];
                            if (excess <= 0) continue;
                            foreach (var (_, item) in grp.entries.Where(e => e.src == h))
                            {
                                if (excess <= 0) break;
                                int take = Math.Min(excess, item.Stack);
                                surplus.Add((h, item, take));
                                excess -= take;
                            }
                        }

                        var deficits = new List<(Chest dst, int need)>();
                        foreach (var h in eligible)
                        {
                            int need = quota[h] - cur[h];
                            if (need > 0) deficits.Add((h, need));
                        }

                        int si = 0, di = 0;
                        while (si < surplus.Count && di < deficits.Count)
                        {
                            var s = surplus[si];
                            var d = deficits[di];
                            int take = Math.Min(s.avail, d.need);
                            if (take > 0)
                            {
                                AddToSim(d.dst, s.item, take, tileOf[s.src], "多箱平分");
                                moves.Add((g.Key, s.src, d.dst, s.item, take, ItemBucket(s.item), "多箱平分"));
                            }
                            if (s.avail - take <= 0) si++; else surplus[si] = (s.src, s.item, s.avail - take);
                            if (d.need - take <= 0) di++; else deficits[di] = (d.dst, d.need - take);
                        }
                    }
                }

                report.Append($"【{PlaceLabel(g.Key)}】({(rulesCfg.StrictMode ? "容错箱静默" : "容错箱自动归类")} · {(splitMode ? "多箱平分" : "多箱顺延")})\n");
                foreach (var c in g.OrderBy(x => x.tile.X).ThenBy(x => x.tile.Y))
                {
                    ruleByChest.TryGetValue(c.chest, out var r);
                    string tag = r?.Locked == true ? "🔒锁定"
                        : r != null && (r.Items.Count > 0 || r.Buckets.Count > 0)
                            ? (string.IsNullOrEmpty(r.Label) ? string.Join("、", r.Buckets.Select(b => BucketLabel(ChestRulesStore.ParseRuleToken(b).baseKey)).Distinct()) : r.Label)
                            : "🛟容错箱";
                    report.Append($"- {ChestTag(c.chest)}：{tag}（{items[c.chest].Count}/{c.chest.GetActualCapacity()} 格）\n");

                    if (dryRun)
                    {
                        var simArr = new JsonArray();
                        if (lockedSet.Contains(c.chest))
                        {
                            foreach (var it in items[c.chest])
                            {
                                string bid = ItemBucketId(it);
                                simArr.Add(new JsonObject
                                {
                                    ["id"] = it.QualifiedItemId ?? "",
                                    ["name"] = it.DisplayName ?? it.Name ?? "",
                                    ["qty"] = it.Stack,
                                    ["quality"] = ChestRulesStore.ItemQuality(it),
                                    ["bucket"] = bid,
                                    ["bucketLabel"] = BucketLabel(bid),
                                    ["isIn"] = false,
                                });
                            }
                        }
                        else
                        {
                            foreach (var s in simItems[c.chest])
                            {
                                string bid = ItemBucketId(s.sample);
                                var o = new JsonObject
                                {
                                    ["id"] = s.sample.QualifiedItemId ?? "",
                                    ["name"] = s.sample.DisplayName ?? s.sample.Name ?? "",
                                    ["qty"] = s.count,
                                    ["quality"] = ChestRulesStore.ItemQuality(s.sample),
                                    ["bucket"] = bid,
                                    ["bucketLabel"] = BucketLabel(bid),
                                    ["isIn"] = s.isIn,
                                };
                                if (s.fromTile.HasValue)
                                {
                                    o["fromX"] = s.fromTile.Value.X;
                                    o["fromY"] = s.fromTile.Value.Y;
                                }
                                if (!string.IsNullOrEmpty(s.reason))
                                    o["reason"] = s.reason;
                                simArr.Add(o);
                            }
                        }
                        var remArr = new JsonArray();
                        int addedCount = 0;
                        foreach (var mv in moves)
                        {
                            if (mv.dst == c.chest) addedCount++;
                            if (mv.src == c.chest)
                            {
                                var tt = tileOf[mv.dst];
                                remArr.Add(new JsonObject
                                {
                                    ["id"] = mv.item.QualifiedItemId ?? "",
                                    ["name"] = mv.item.DisplayName ?? mv.item.Name ?? "",
                                    ["qty"] = mv.qty,
                                    ["quality"] = ChestRulesStore.ItemQuality(mv.item),
                                    ["toX"] = tt.X,
                                    ["toY"] = tt.Y,
                                    ["reason"] = mv.reason,
                                });
                            }
                        }
                        simChestsArr.Add(new JsonObject
                        {
                            ["location"] = locKey,
                            ["x"] = c.tile.X,
                            ["y"] = c.tile.Y,
                            ["beforeUsed"] = items[c.chest].Count,
                            ["used"] = simArr.Count,
                            ["capacity"] = c.chest.GetActualCapacity(),
                            ["addedCount"] = addedCount,
                            ["removedCount"] = remArr.Count,
                            ["hasOverflow"] = overflowChests.Contains(c.chest),
                            ["items"] = simArr,
                            ["removed"] = remArr,
                        });
                    }
                }
                if (overflows.Count > 0)
                    report.Append($"⚠ 满箱/溢出预警：{overflows.Count} 项\n");
            }

            var movesArr = new JsonArray();
            foreach (var m in moves)
            {
                var ft = tileOf[m.src];
                var tt = tileOf[m.dst];
                movesArr.Add(new JsonObject
                {
                    ["location"] = LocKey(m.loc),
                    ["fromX"] = ft.X,
                    ["fromY"] = ft.Y,
                    ["toX"] = tt.X,
                    ["toY"] = tt.Y,
                    ["itemId"] = m.item.QualifiedItemId ?? "",
                    ["itemName"] = m.item.DisplayName ?? m.item.Name ?? "",
                    ["qty"] = m.qty,
                    ["bucket"] = m.bucket,
                    ["reason"] = m.reason,
                });
            }

            if (dryRun)
            {
                return new JsonObject
                {
                    ["ok"] = true,
                    ["dryRun"] = true,
                    ["strictMode"] = rulesCfg.StrictMode,
                    ["multiChestMode"] = rulesCfg.MultiChestMode,
                    ["movedCount"] = 0,
                    ["totalPlanned"] = moves.Count,
                    ["summary"] = $"整理预览（{(rulesCfg.StrictMode ? "容错箱静默" : "容错箱自动归类")} · {(splitMode ? "多箱平分" : "多箱顺延")}，计划搬运 {moves.Count} 笔）：\n{note}{report}",
                    ["warnings"] = warnings,
                    ["overflows"] = overflows,
                    ["moves"] = movesArr,
                    ["simulatedChests"] = simChestsArr,
                };
            }

            int done = 0;
            var noRoom = new List<string>();
            var pending = new List<(GameLocation loc, Chest src, Chest dst, Item item, int qty, string bucket, string reason)>(moves);

            bool progressed = true;
            while (pending.Count > 0 && progressed)
            {
                progressed = false;
                var nextPending = new List<(GameLocation loc, Chest src, Chest dst, Item item, int qty, string bucket, string reason)>();
                foreach (var m in pending)
                {
                    var srcList = m.src.GetItemsForPlayer();
                    if (!srcList.Contains(m.item))
                        continue;
                    int take = Math.Min(m.qty, m.item.Stack);
                    if (take <= 0) continue;
                    bool partial = take < m.item.Stack;
                    Item moving = m.item;
                    if (partial)
                    {
                        moving = m.item.getOne();
                        moving.Stack = take;
                    }
                    if (!ChestHasRoomFor(m.dst, moving))
                    {
                        nextPending.Add(m);
                        continue;
                    }
                    if (partial)
                        m.item.Stack -= take;
                    else
                        srcList.Remove(m.item);
                    var left = m.dst.addItem(moving);
                    if (left == null)
                    {
                        done++;
                        progressed = true;
                    }
                    else
                    {
                        if (partial)
                            m.item.Stack += left.Stack;
                        else
                            m.src.addItem(left);
                        nextPending.Add((m.loc, m.src, m.dst, m.item, left.Stack, m.bucket, m.reason));
                    }
                }
                foreach (var c in chests)
                    c.chest.clearNulls();
                pending = nextPending;
            }

            if (pending.Count > 0)
            {
                var holding = new List<(GameLocation loc, Chest src, Chest dst, Item item, int qty, Item moving, bool partial, string bucket, string reason)>();
                foreach (var m in pending)
                {
                    var srcList = m.src.GetItemsForPlayer();
                    if (!srcList.Contains(m.item))
                        continue;
                    int take = Math.Min(m.qty, m.item.Stack);
                    if (take <= 0) continue;
                    bool partial = take < m.item.Stack;
                    Item moving = m.item;
                    if (partial)
                    {
                        moving = m.item.getOne();
                        moving.Stack = take;
                        m.item.Stack -= take;
                    }
                    else
                    {
                        srcList.Remove(m.item);
                    }
                    holding.Add((m.loc, m.src, m.dst, m.item, take, moving, partial, m.bucket, m.reason));
                }
                foreach (var c in chests)
                    c.chest.clearNulls();

                foreach (var m in holding)
                {
                    var left = m.dst.addItem(m.moving);
                    if (left == null)
                    {
                        done++;
                        continue;
                    }
                    if (m.partial && m.src.GetItemsForPlayer().Contains(m.item))
                        m.item.Stack += left.Stack;
                    else
                        m.src.addItem(left);
                    noRoom.Add($"{LocKey(m.loc)} {ChestTag(m.dst)} 满，{left.DisplayName}x{left.Stack} 已退回 {ChestTag(m.src)}");
                }
            }

            foreach (var c in chests)
                c.chest.clearNulls();
            foreach (var nr in noRoom)
                warnings.Add(nr);

            string summary = $"整理完成（{(rulesCfg.StrictMode ? "容错箱静默" : "容错箱自动归类")} · {(splitMode ? "多箱平分" : "多箱顺延")}）：搬运 {done} / {moves.Count} 笔"
                + (noRoom.Count > 0 ? $"；{noRoom.Count} 项因目标箱满已退回原箱" : "");

            return new JsonObject
            {
                ["ok"] = true,
                ["dryRun"] = false,
                ["strictMode"] = rulesCfg.StrictMode,
                ["multiChestMode"] = rulesCfg.MultiChestMode,
                ["movedCount"] = done,
                ["totalPlanned"] = moves.Count,
                ["summary"] = summary,
                ["warnings"] = warnings,
                ["overflows"] = overflows,
                ["moves"] = movesArr,
            };
        }

        /// <summary>organize_chests 协程包装。</summary>
        public IEnumerable<object> OrganizeChests(string where, bool dryRun)
        {
            var res = OrganizeChestsImmediate(where, dryRun);
            bool ok = res["ok"]?.GetValue<bool>() ?? false;
            string msg = ok
                ? (res["summary"]?.ToString() ?? "整理完成")
                : (res["error"]?.ToString() ?? "整理失败");
            yield return ok ? ActionResult.Success(msg) : ActionResult.Fail(msg);
        }
    }
}
