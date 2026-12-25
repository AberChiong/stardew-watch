using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using StardewValley;
using StardewValley.Locations;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        // ───────────────────────── 姜岛住宿模式 ─────────────────────────

        internal const string
            SleepValley = "valley",
            SleepIsland = "island",
            SleepValleyThenIsland = "valley_then_island",
            SleepNearest = "nearest";

        /// <summary>AI 晚上睡哪里的模式，可由聊天快捷词或 set_sleep_mode 切换。</summary>
        public static string SleepMode = SleepValley;

        /// <summary>住宿模式变化回调：供 ModEntry 持久化到 config.json。</summary>
        public static Action<string> SleepModeChanged;

        internal static string NormalizeSleepMode(string mode) =>
            (mode ?? "").Trim().ToLowerInvariant() switch
            {
                SleepValley => SleepValley,
                SleepIsland => SleepIsland,
                SleepValleyThenIsland => SleepValleyThenIsland,
                SleepNearest => SleepNearest,
                _ => SleepValley,
            };

        internal static string SleepModeName(string mode) =>
            NormalizeSleepMode(mode) switch
            {
                SleepIsland => "住姜岛",
                SleepValleyThenIsland => "本岛干完去姜岛",
                SleepNearest => "就近睡",
                _ => "住本岛",
            };

        /// <summary>
        /// 识别聊天里的住宿模式快捷词。命中返回 true（包含未解锁姜岛农舍时的拒绝提示）。
        /// </summary>
        internal static bool TryHandleSleepModeChat(string who, string phrase)
        {
            string mode = phrase switch
            {
                "住姜岛" or "睡姜岛" or "住岛上" => SleepIsland,
                "住本岛" or "回本岛睡" or "睡本岛" => SleepValley,
                "干完活来姜岛" or "干完活去姜岛" or "本岛干完去姜岛" or "早上本岛白天姜岛" => SleepValleyThenIsland,
                "就近睡" => SleepNearest,
                _ => null,
            };
            if (mode == null)
                return false;

            if (mode == SleepIsland && !IsIslandFarmHouseUnlocked())
            {
                Game1.chatBox?.textBoxEnter("姜岛农舍还没解锁（需要修复姜岛西边的农舍），暂时不能切到「住姜岛」");
                incomingChat.Add($"（{who}想把住宿模式切换成「住姜岛」，但姜岛农舍尚未解锁）");
                if (incomingChat.Count > 20)
                    incomingChat.RemoveAt(0);
                return true;
            }

            SleepMode = mode;
            SleepModeChanged?.Invoke(mode);
            Game1.chatBox?.textBoxEnter($"好的，住宿模式已切换为「{SleepModeName(mode)}」");
            incomingChat.Add($"（{who}把住宿模式切换成了「{SleepModeName(mode)}」）");
            if (incomingChat.Count > 20)
                incomingChat.RemoveAt(0);
            return true;
        }

        internal static bool IsIslandFarmHouseUnlocked() =>
            Game1.getLocationFromName("IslandFarmHouse") is IslandFarmHouse ifh
            && ((Game1.getLocationFromName("IslandWest") is IslandWest iw && iw.farmhouseRestored.Value)
                || Game1.MasterPlayer.hasOrWillReceiveMail("Island_UpgradeHouse")
                || ifh.furniture.OfType<StardewValley.Objects.BedFurniture>().Any());

        internal static GameLocation ResolveSleepHouse()
        {
            if (SleepMode == SleepIsland && IsIslandFarmHouseUnlocked())
                return Game1.getLocationFromName("IslandFarmHouse");
            if (SleepMode == SleepNearest && IsIslandFarmHouseUnlocked() && Loc?.InIslandContext() == true)
                return Game1.getLocationFromName("IslandFarmHouse");
            return Utility.getHomeOfFarmer(Player);
        }

        internal static Point ResolveBedSpot(GameLocation house)
        {
            if (house is FarmHouse fh)
                return fh.GetPlayerBedSpot();
            if (house is DecoratableLocation dl)
            {
                var bed = dl.furniture.OfType<StardewValley.Objects.BedFurniture>().FirstOrDefault();
                if (bed != null)
                    return bed.GetBedSpot();
            }
            return new Point(14, 15);
        }

        public IEnumerable<object> SetSleepMode(string mode)
        {
            string raw = (mode ?? "").Trim();
            string lower = raw.ToLowerInvariant();
            string target = lower switch
            {
                SleepValley or "住本岛" => SleepValley,
                SleepIsland or "住姜岛" => SleepIsland,
                SleepValleyThenIsland or "本岛干完去姜岛" => SleepValleyThenIsland,
                SleepNearest or "就近睡" => SleepNearest,
                _ => null,
            };
            if (target == null)
            {
                yield return ActionResult.Fail($"没有「{mode}」这个住宿模式，可选：{SleepValley}（住本岛）、{SleepIsland}（住姜岛）、{SleepValleyThenIsland}（本岛干完去姜岛）、{SleepNearest}（就近睡）");
                yield break;
            }
            if (target == SleepIsland && !IsIslandFarmHouseUnlocked())
            {
                yield return ActionResult.Fail("姜岛农舍尚未解锁或没有床位，暂时无法切换到「住姜岛」模式");
                yield break;
            }
            SleepMode = target;
            SleepModeChanged?.Invoke(target);
            yield return ActionResult.Success($"住宿模式已切换为「{SleepModeName(target)}」（{target}）");
        }

        /// <summary>给 Observer.Build() 的姜岛住宿/作息提示；默认「住本岛」返回 null 不占字数。</summary>
        public static string IslandRoutineHint()
        {
            return SleepMode switch
            {
                SleepIsland => "【住宿模式：住姜岛】晚上直接调用 sleep 会回姜岛农舍睡觉，不用回星露谷。",
                SleepValleyThenIsland => Loc?.InIslandContext() == true
                    ? "【住宿模式：本岛干完去姜岛】当前已在姜岛，先帮忙开发姜岛，晚上再回本岛农舍睡觉。"
                    : "【住宿模式：本岛干完去姜岛】早上先完成本岛农活（浇水/收菜/出货/摸动物，可用 morning_farm_routine），鱼店开门后（08:00/09:00）自动 travel_to IslandWest 去姜岛汇合，晚上回本岛睡。",
                SleepNearest => "【住宿模式：就近睡】在姜岛就直接睡姜岛农舍，在本岛就睡本岛农舍。",
                _ => null,
            };
        }
    }
}
