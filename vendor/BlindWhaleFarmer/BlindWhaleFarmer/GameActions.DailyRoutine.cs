using System.Collections.Generic;
using System.Linq;
using StardewValley;
using StardewValley.Buildings;
using StardewValley.Locations;
using SObject = StardewValley.Object;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        /// <summary>
        /// 晨间农场例行事务：出门 -> 浇水 -> 收菜 -> 出货非保留作物 -> 照顾动物 -> 可选前往姜岛。
        /// 每步之间检查体力与阻挡状态，安全提前收尾并统一汇总结果。
        /// </summary>
        public IEnumerable<object> MorningFarmRoutine(bool shipHarvested = true, bool goIslandAfter = false)
        {
            if (Blocked(out string why))
            {
                yield return ActionResult.Fail(why);
                yield break;
            }

            var notes = new List<string>();
            var o = new Outcome();

            // 若在山谷农舍或小屋内，先走到农场
            if (Loc is FarmHouse && Loc?.InIslandContext() != true)
            {
                foreach (var s in TravelInner("Farm", o))
                    yield return s;
                if (!o.Ok)
                {
                    yield return ActionResult.Fail("离开农舍到农场失败：" + o.Message);
                    yield break;
                }
            }

            bool CheckStop(out string stopReason)
            {
                if (Blocked(out string blockWhy))
                {
                    stopReason = $"中途被界面或事件打断：{blockWhy}";
                    return true;
                }
                if (Player.Stamina < 20)
                {
                    stopReason = $"体力偏低（{(int)Player.Stamina}），提前收尾";
                    return true;
                }
                stopReason = null;
                return false;
            }

            static string StripPrefix(string msg) =>
                string.IsNullOrEmpty(msg) ? ""
                : msg.StartsWith("成功：") || msg.StartsWith("失败：") ? msg.Substring(3)
                : msg;

            // 1. 浇水（非雨天）
            if (!Game1.isRaining)
            {
                ActionResult waterRes = null;
                foreach (var s in WaterCrops(200))
                {
                    if (s is ActionResult ar)
                        waterRes = ar;
                    else
                        yield return s;
                }
                if (waterRes != null)
                    notes.Add("浇水：" + StripPrefix(waterRes.Message));
            }
            else
            {
                notes.Add("浇水：下雨天无需浇水");
            }

            if (CheckStop(out string stop))
            {
                notes.Add(stop);
                yield return ActionResult.Success(string.Join("；", notes));
                yield break;
            }

            // 2. 收获作物
            ActionResult harvestRes = null;
            foreach (var s in HarvestCrops(200))
            {
                if (s is ActionResult ar)
                    harvestRes = ar;
                else
                    yield return s;
            }
            if (harvestRes != null)
                notes.Add("收菜：" + StripPrefix(harvestRes.Message));

            if (CheckStop(out stop))
            {
                notes.Add(stop);
                yield return ActionResult.Success(string.Join("；", notes));
                yield break;
            }

            // 3. 出货刚收获或非保留作物
            if (shipHarvested)
            {
                var isReserved = ReservedChecker();
                var shipSlots = new List<int>();
                for (int i = 0; i < Player.Items.Count; i++)
                {
                    if (Player.Items[i] is SObject obj
                        && obj.Category is SObject.VegetableCategory or SObject.FruitsCategory or SObject.flowersCategory or SObject.GreensCategory
                        && obj.canBeShipped()
                        && isReserved(obj) == null
                        && !IsCollectionItem(obj, out _))
                    {
                        shipSlots.Add(i);
                    }
                }

                if (shipSlots.Count == 0)
                {
                    notes.Add("出货：背包里没有可出货的非保留作物");
                }
                else
                {
                    int shippedStacks = 0;
                    string shipErr = null;
                    foreach (int slot in shipSlots)
                    {
                        if (Blocked(out string blockWhy))
                        {
                            shipErr = blockWhy;
                            break;
                        }
                        ActionResult shipRes = null;
                        foreach (var s in ShipItems(slot.ToString(), null, force: false))
                        {
                            if (s is ActionResult ar)
                                shipRes = ar;
                            else
                                yield return s;
                        }
                        if (shipRes != null && shipRes.Ok)
                            shippedStacks++;
                        else if (shipRes != null)
                            shipErr = StripPrefix(shipRes.Message);
                    }
                    notes.Add(shippedStacks > 0
                        ? $"出货：已放 {shippedStacks} 组作物进出货箱" + (shipErr != null ? $"（部分跳过：{shipErr}）" : "")
                        : $"出货：未能出货（{shipErr ?? "无"}）");
                }

                if (CheckStop(out stop))
                {
                    notes.Add(stop);
                    yield return ActionResult.Success(string.Join("；", notes));
                    yield break;
                }
            }

            // 4. 照顾动物（有鸡舍/畜棚或农场上有动物时）
            bool hasAnimalBuildings = Game1.getFarm().buildings.Any(b => !b.isUnderConstruction() && b.GetIndoors() is AnimalHouse);
            if (hasAnimalBuildings || Game1.getFarm().animals.Length > 0)
            {
                ActionResult animalRes = null;
                foreach (var s in CareAnimals("open"))
                {
                    if (s is ActionResult ar)
                        animalRes = ar;
                    else
                        yield return s;
                }
                if (animalRes != null)
                    notes.Add("动物：" + StripPrefix(animalRes.Message));

                if (CheckStop(out stop))
                {
                    notes.Add(stop);
                    yield return ActionResult.Success(string.Join("；", notes));
                    yield break;
                }
            }

            // 5. 可选前往姜岛汇合
            if ((goIslandAfter || SleepMode == SleepValleyThenIsland)
                && Exits.BoatRepaired
                && Loc?.InIslandContext() != true
                && Game1.timeOfDay < 2000)
            {
                var islandOutcome = new Outcome();
                foreach (var s in TravelInner("IslandWest", islandOutcome))
                    yield return s;

                if (islandOutcome.Ok)
                    notes.Add("姜岛：已乘船前往 IslandWest");
                else
                    notes.Add($"姜岛：暂时去不了（{islandOutcome.Message}；若因威利鱼店未开门，需等 08:00 开门后再坐船）");
            }

            yield return ActionResult.Success($"晨间农场例行事务完成。{string.Join("；", notes)}，剩余体力 {(int)Player.Stamina}，时间 {Util.TimeString(Game1.timeOfDay)}");
        }
    }
}
