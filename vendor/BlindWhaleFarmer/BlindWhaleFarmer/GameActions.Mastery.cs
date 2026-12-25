using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using StardewValley;
using StardewValley.Menus;
using xLocation = xTile.Dimensions.Location;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        // ───────────────────────── 精通山洞（Mastery Cave） ─────────────────────────

        private static readonly (int id, string en, string cn, string action, Point fallback)[] MasterySkills =
        {
            (0, "farming", "耕种", "MasteryCave_Farming", new Point(7, 5)),
            (1, "fishing", "钓鱼", "MasteryCave_Fishing", new Point(9, 5)),
            (2, "foraging", "采集", "MasteryCave_Foraging", new Point(5, 5)),
            (3, "mining", "采矿", "MasteryCave_Mining", new Point(11, 6)),
            (4, "combat", "战斗", "MasteryCave_Combat", new Point(3, 6)),
        };

        internal static bool MasteryUnlocked()
        {
            var p = Game1.player;
            if (p == null)
                return false;
            return p.farmingLevel.Value >= 10
                && p.fishingLevel.Value >= 10
                && p.foragingLevel.Value >= 10
                && p.miningLevel.Value >= 10
                && p.combatLevel.Value >= 10;
        }

        internal static (int exp, int earned, int spent, int avail, List<(int id, string en, string cn, bool claimed)> skills) GetMasterySnapshot()
        {
            int exp = (int)(Game1.stats?.Get("MasteryExp") ?? 0);
            int earned = MasteryTrackerMenu.getCurrentMasteryLevel();
            var list = new List<(int id, string en, string cn, bool claimed)>();
            int spent = 0;
            foreach (var s in MasterySkills)
            {
                bool claimed = (Game1.stats?.Get($"mastery_{s.id}") ?? 0) > 0;
                if (claimed)
                    spent++;
                list.Add((s.id, s.en, s.cn, claimed));
            }
            int avail = Math.Max(0, earned - spent);
            return (exp, earned, spent, avail, list);
        }

        internal static string MasteryHint()
        {
            if (!MasteryUnlocked())
                return null;
            var (exp, _, spent, avail, skills) = GetMasterySnapshot();
            if (avail <= 0)
                return null;
            var unclaimed = skills.Where(s => !s.claimed).Select(s => $"{s.cn}({s.en})");
            return $"精通山洞：当前精通经验 {exp}，已领 {spent}/5，还有 {avail} 点可领（未领：{string.Join("、", unclaimed)}）。用 claim_mastery skill=方向 可直接去精通山洞领取";
        }

        private static int ParseMasterySkill(string spec)
        {
            string s = (spec ?? "").Trim().ToLowerInvariant();
            return s switch
            {
                "0" or "farming" or "farm" or "耕种" or "种田" => 0,
                "1" or "fishing" or "fish" or "钓鱼" => 1,
                "2" or "foraging" or "forage" or "采集" => 2,
                "3" or "mining" or "mine" or "采矿" or "挖矿" => 3,
                "4" or "combat" or "fight" or "战斗" => 4,
                _ => -1,
            };
        }

        public IEnumerable<object> ClaimMastery(string skillSpec)
        {
            if (Blocked(out string why))
            {
                yield return ActionResult.Fail(why);
                yield break;
            }
            var (exp, earned, spent, avail, skills) = GetMasterySnapshot();
            if (string.IsNullOrWhiteSpace(skillSpec))
            {
                if (!MasteryUnlocked())
                {
                    yield return ActionResult.Success("精通山洞尚未解锁（需要五项基础技能全部达到 10 级）。");
                    yield break;
                }
                string claimedText = skills.Any(s => s.claimed)
                    ? string.Join("、", skills.Where(s => s.claimed).Select(s => s.cn))
                    : "无";
                string unclaimedText = skills.Any(s => !s.claimed)
                    ? string.Join("、", skills.Where(s => !s.claimed).Select(s => $"{s.cn}({s.en})"))
                    : "全部已领";
                yield return ActionResult.Success(
                    $"精通进度：经验 {exp}，已解锁点数 {earned}/5，已领取 {spent}/5，当前可领 {avail} 点。"
                    + $"已领：{claimedText}；未领：{unclaimedText}。");
                yield break;
            }

            int which = ParseMasterySkill(skillSpec);
            if (which < 0)
            {
                yield return ActionResult.Fail($"不认识精通方向“{skillSpec}”。可选：combat（战斗）、mining（采矿）、fishing（钓鱼）、farming（耕种）、foraging（采集）");
                yield break;
            }
            if (!MasteryUnlocked())
            {
                yield return ActionResult.Fail("五项基础技能尚未全部 10 级，还不能进入精通山洞领取精通。");
                yield break;
            }
            var info = MasterySkills[which];
            if ((Game1.stats?.Get($"mastery_{which}") ?? 0) > 0)
            {
                yield return ActionResult.Fail($"{info.cn}精通已经领取过了。");
                yield break;
            }
            if (avail <= 0)
            {
                int nextNeed = MasteryTrackerMenu.getMasteryExpNeededForLevel(earned + 1);
                yield return ActionResult.Fail($"当前没有可领的精通点数（经验 {exp}，已解锁 {earned}/5，已领 {spent}/5；下一级需要经验 {nextNeed}）。");
                yield break;
            }

            var o = new Outcome();
            if (!Loc.NameOrUniqueName.Equals("MasteryCave", StringComparison.OrdinalIgnoreCase))
            {
                foreach (var s in TravelInner("MasteryCave", o))
                    yield return s;
                if (!o.Ok)
                {
                    yield return ActionResult.Fail("前往精通山洞失败：" + o.Message);
                    yield break;
                }
            }

            Point? pillar = FindTileAction(Loc, info.action);
            Point targetTile = pillar ?? info.fallback;
            foreach (var s in GoAdjacent(targetTile, o, new Point(targetTile.X, targetTile.Y + 1)))
                yield return s;
            if (!o.Ok)
            {
                yield return ActionResult.Fail($"走不到{info.cn}神坛 ({targetTile.X},{targetTile.Y})：{o.Message}");
                yield break;
            }

            Loc.checkAction(new xLocation(targetTile.X, targetTile.Y), Game1.viewport, Player);
            for (int t = 0; t < 40 && Game1.activeClickableMenu is not MasteryTrackerMenu; t++)
                yield return null;

            if (Game1.activeClickableMenu is MasteryTrackerMenu mtm)
            {
                var mainBtn = reflection.GetField<ClickableTextureComponent>(mtm, "mainButton", false)?.GetValue();
                if (mainBtn != null)
                {
                    mtm.receiveLeftClick(mainBtn.bounds.Center.X, mainBtn.bounds.Center.Y, playSound: true);
                }
                else
                {
                    var claimMethod = mtm.GetType().GetMethod("claimReward",
                        System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic);
                    claimMethod?.Invoke(mtm, null);
                }
                for (int t = 0; t < 180; t++)
                {
                    if ((Game1.stats?.Get($"mastery_{which}") ?? 0) > 0 && Game1.activeClickableMenu == null)
                        break;
                    if (Game1.activeClickableMenu is DialogueBox { isQuestion: false } db)
                        db.closeDialogue();
                    yield return null;
                }
                if (Game1.activeClickableMenu is MasteryTrackerMenu)
                    Game1.activeClickableMenu.exitThisMenu(playSound: false);
            }

            foreach (var s in WaitTicks(10))
                yield return s;

            if ((Game1.stats?.Get($"mastery_{which}") ?? 0) > 0)
            {
                var (_, _, newSpent, newAvail, _) = GetMasterySnapshot();
                yield return ActionResult.Success($"已成功领取【{info.cn}精通】！（已领 {newSpent}/5，剩余可领 {newAvail} 点）");
            }
            else
            {
                yield return ActionResult.Fail($"打开了{info.cn}神坛但未能完成领取（请检查精通点数是否足够，或当前界面状态）。");
            }
        }
    }
}
