using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using StardewModdingAPI;
using StardewValley;
using StardewValley.Locations;
using StardewValley.Menus;
using xLocation = xTile.Dimensions.Location;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        // ───────────────────────── 跟屁虫 / 护航模式 ─────────────────────────

        public static bool FollowModeActive;
        public static string FollowTargetName = "";
        public static bool FollowAutoCombat = true;
        public static Action<bool, string> FollowModeChanged = null;

        /// <summary>识别聊天里的跟屁虫模式开关词。命中返回 true。</summary>
        internal static bool TryHandleFollowChat(string speakerName, string phrase)
        {
            switch (phrase)
            {
                case "跟我走":
                case "跟着我":
                case "跟屁虫":
                case "开启跟屁虫":
                case "陪我下矿":
                case "陪我进火山":
                case "陪我走":
                    FollowModeActive = true;
                    FollowTargetName = speakerName ?? "";
                    FollowModeChanged?.Invoke(true, FollowTargetName);
                    Game1.chatBox?.textBoxEnter("好的，开启跟屁虫模式，我跟着你（说「自由活动」可结束）");
                    incomingChat.Add($"（{speakerName}开启了跟屁虫模式，跟随目标：{FollowTargetName}）");
                    if (incomingChat.Count > 20)
                        incomingChat.RemoveAt(0);
                    return true;

                case "自由活动":
                case "别跟了":
                case "不用跟了":
                case "关闭跟屁虫":
                case "解散":
                    FollowModeActive = false;
                    FollowModeChanged?.Invoke(false, FollowTargetName);
                    Game1.chatBox?.textBoxEnter("好的，关闭跟屁虫模式，我去自由活动了");
                    incomingChat.Add($"（{speakerName}关闭了跟屁虫模式）");
                    if (incomingChat.Count > 20)
                        incomingChat.RemoveAt(0);
                    return true;

                default:
                    return false;
            }
        }

        internal static Farmer ResolveFollowTarget()
        {
            var others = Game1.getOnlineFarmers().Where(f => !f.IsLocalPlayer).ToList();
            if (others.Count == 0)
                return null;
            if (!string.IsNullOrWhiteSpace(FollowTargetName))
            {
                string key = FollowTargetName.Trim();
                var exact = others.FirstOrDefault(f => string.Equals(f.Name, key, StringComparison.OrdinalIgnoreCase));
                if (exact != null)
                    return exact;
                var partial = others.FirstOrDefault(f => (f.Name ?? "").Contains(key, StringComparison.OrdinalIgnoreCase));
                if (partial != null)
                    return partial;
            }
            return OtherPlayer();
        }

        /// <summary>开启跟屁虫模式时给 Observer 的醒目提示；未开启返回 null。</summary>
        public static string FollowModeHint()
        {
            if (!FollowModeActive)
                return null;
            var target = ResolveFollowTarget();
            string where = target != null
                ? $"{target.Name} 当前在 {target.currentLocation?.NameOrUniqueName ?? "未知地点"} ({target.TilePoint.X},{target.TilePoint.Y})"
                : $"目标 {FollowTargetName} 当前不在线";
            return $"【跟屁虫模式已开启】正在跟随 {where}。请保持调用 follow 陪在对方身边护航，不要擅自接委托、逛商店或整理箱子。";
        }

        public IEnumerable<object> SetFollowMode(bool enabled, string targetName = null)
        {
            FollowModeActive = enabled;
            if (!string.IsNullOrWhiteSpace(targetName))
                FollowTargetName = targetName.Trim();
            FollowModeChanged?.Invoke(FollowModeActive, FollowTargetName);
            yield return ActionResult.Success(FollowModeActive
                ? $"已开启跟屁虫模式（跟随目标：{(string.IsNullOrWhiteSpace(FollowTargetName) ? "默认联机玩家" : FollowTargetName)}）"
                : "已关闭跟屁虫模式");
        }

        /// <summary>
        /// 护航跟随：支持跨地图/跨矿洞/跨火山追随、同图自动清怪护航、低血量自动吃食物保命与清障移动。
        /// 兼容未开启 FollowModeActive 时的单次跟随。
        /// </summary>
        public IEnumerable<object> FollowEscort(int seconds, string targetName = null)
        {
            if (Blocked(out string why))
            {
                yield return ActionResult.Fail(why);
                yield break;
            }
            if (!string.IsNullOrWhiteSpace(targetName))
                FollowTargetName = targetName.Trim();
            if (!Context.IsMultiplayer || ResolveFollowTarget() == null)
            {
                yield return ActionResult.Fail("现在没有别的玩家在线，没有人可以跟");
                yield break;
            }

            seconds = Math.Clamp(seconds, 10, 600);
            var o = new Outcome();
            var st = new FightStats();
            bool remindedSleep = false;
            int start = Game1.ticks;

            while (Game1.ticks - start < seconds * 60)
            {
                if (incomingChat.Count > 0)
                {
                    yield return ActionResult.Success("跟屁虫模式中有人说话了，先用 say 回一句，回完继续 follow");
                    yield break;
                }
                if (Blocked(out why))
                {
                    yield return ActionResult.Success("先不跟了：" + why);
                    yield break;
                }
                if (Game1.timeOfDay >= 2430)
                {
                    yield return ActionResult.Success($"时间太晚了（{Game1.timeOfDay}），先退出本次跟随，准备 sleep");
                    yield break;
                }
                if (Game1.timeOfDay >= 2330 && !remindedSleep)
                {
                    remindedSleep = true;
                    Game1.chatBox?.textBoxEnter("时间不早了，该准备睡觉啦");
                }

                var target = ResolveFollowTarget();
                if (target == null)
                {
                    yield return ActionResult.Fail("对方下线了");
                    yield break;
                }

                // 生存优先：低血量或低体力自动吃最高回血食物
                if (Player.health < Player.maxHealth * 0.45f || Player.Stamina < 25)
                {
                    int food = BestHealingFood(out _);
                    if (food >= 0)
                    {
                        foreach (var s in Eat(food.ToString(), force: true))
                            if (s is not ActionResult)
                                yield return s;
                        continue;
                    }
                    if (Player.health < Player.maxHealth * 0.25f)
                    {
                        Game1.chatBox?.textBoxEnter("我残血且没吃的了，先撤退保命！");
                        yield return ActionResult.Fail("我残血且没吃的了，先撤退保命！");
                        yield break;
                    }
                }

                var where = target.currentLocation;
                string name = where?.NameOrUniqueName;

                // 1) 跨地图 / 跨楼层追随
                if (name != Loc.NameOrUniqueName)
                {
                    if (where is VolcanoDungeon or Caldera)
                    {
                        int targetL = where is Caldera ? 10 : ((VolcanoDungeon)where).level.Value;
                        if (Loc is not VolcanoDungeon && Loc is not Caldera)
                        {
                            foreach (var s in TravelInner("VolcanoDungeon0", o, exactName: true))
                                yield return s;
                            foreach (var s in WaitSceneSettled())
                                yield return s;
                            if (Loc is not VolcanoDungeon && Loc is not Caldera)
                            {
                                yield return ActionResult.Fail($"{target.Name} 在火山，进不去：{o.Message}");
                                yield break;
                            }
                            yield return null;
                            continue;
                        }
                        if (Loc is VolcanoDungeon myVd)
                        {
                            if (myVd.level.Value > targetL)
                            {
                                Game1.chatBox?.textBoxEnter($"我在火山第 {myVd.level.Value} 层，你在第 {targetL} 层，我先在这里等你");
                                yield return ActionResult.Success($"我在火山第 {myVd.level.Value} 层，比 {target.Name}（第 {targetL} 层）更深，先停下来等待");
                                yield break;
                            }
                            // 0/5 层顺手补水
                            if (myVd.level.Value == 0 || myVd.level.Value == 5)
                            {
                                var notes = new List<string>();
                                foreach (var s in RefillCanInVolcano(myVd, notes))
                                    yield return s;
                            }
                            if (FollowAutoCombat && LiveMonsters(myVd).Any(m => Util.Manhattan(m.TilePoint, Player.TilePoint) <= 5))
                            {
                                foreach (var s in FightInner(5, 0.35f, 15, st, o))
                                    yield return s;
                                o.Succeed();
                            }
                            var exits = VolcanoExits(myVd);
                            var exitPath = exits.Count > 0
                                ? Pathfinder.FindPath(myVd, Player.TilePoint, exits, 30000, clearable: ClearableObstacle, clearCost: 6)
                                : null;
                            if (exitPath != null)
                            {
                                foreach (var s in GoToAnyClearing(exits, o, "火山下一层出口"))
                                    yield return s;
                                if (o.Ok && Loc == myVd && exits.Contains(Player.TilePoint) && !Game1.isWarping && Game1.locationRequest == null)
                                {
                                    var warp = myVd.warps.FirstOrDefault(w => w.X == Player.TilePoint.X && w.Y == Player.TilePoint.Y);
                                    if (warp != null)
                                        Game1.warpFarmer(warp.TargetName, warp.TargetX, warp.TargetY, 0);
                                }
                                for (int t = 0; t < 300 && Loc == myVd; t++)
                                    yield return null;
                                foreach (var s in WaitSceneSettled())
                                    yield return s;
                                o.Succeed();
                                continue;
                            }
                            var sw = VolcanoSwitches(myVd).OrderBy(p => Util.Manhattan(p, Player.TilePoint)).ToList();
                            if (sw.Count > 0)
                            {
                                foreach (var s in GoToAnyClearing(new[] { sw[0] }, o, $"火山开关 ({sw[0].X},{sw[0].Y})"))
                                    yield return s;
                                foreach (var s in WaitTicks(20))
                                    yield return s;
                                for (int t = 0; t < 180 && myVd.dwarfGates.Any(g => !g.opened.Value && g.switches.Values.All(v => v)); t++)
                                    yield return null;
                                o.Succeed();
                                continue;
                            }
                            foreach (var s in WaitTicks(20))
                                yield return s;
                            continue;
                        }
                        if (Loc is Caldera && targetL < 10)
                        {
                            Game1.chatBox?.textBoxEnter($"我在火山口，你在第 {targetL} 层，我先在这里等你");
                            yield return ActionResult.Success($"我在火山口，比 {target.Name}（第 {targetL} 层）更深，先停下来等待");
                            yield break;
                        }
                    }
                    else if (where is MineShaft targetMine)
                    {
                        int targetL = targetMine.mineLevel;
                        if (Loc is not MineShaft)
                        {
                            if (targetL <= 120)
                            {
                                foreach (var s in TravelInner("Mine", o, exactName: true))
                                    yield return s;
                                if (!o.Ok)
                                {
                                    yield return ActionResult.Fail($"{target.Name} 在矿洞第 {targetL} 层，去入口失败：{o.Message}");
                                    yield break;
                                }
                                int elev = Math.Min(MineShaft.lowestLevelReached, targetL) / 5 * 5;
                                int enterLvl = elev >= 5 ? elev : 1;
                                var entry = FindTileAction(Loc, enterLvl > 1 ? "MineElevator" : "Mine");
                                if (entry.HasValue)
                                {
                                    foreach (var s in GoAdjacent(entry.Value, o))
                                        yield return s;
                                }
                                if (enterLvl > 1)
                                    Game1.enterMine(enterLvl);
                                else if (entry.HasValue)
                                    Loc.checkAction(new xLocation(entry.Value.X, entry.Value.Y), Game1.viewport, Player);
                                else
                                    Game1.enterMine(1);
                                for (int t = 0; t < 600 && Loc is not MineShaft; t++)
                                    yield return null;
                                foreach (var s in WaitSceneSettled())
                                    yield return s;
                                o.Succeed();
                                continue;
                            }
                            else
                            {
                                foreach (var s in TravelInner("SkullCave", o, exactName: true))
                                    yield return s;
                                if (!o.Ok)
                                {
                                    yield return ActionResult.Fail($"{target.Name} 在骷髅洞穴，去入口失败：{o.Message}");
                                    yield break;
                                }
                                var door = FindTileAction(Loc, "SkullDoor");
                                if (door.HasValue)
                                {
                                    foreach (var s in GoAdjacent(door.Value, o))
                                        yield return s;
                                    for (int attempt = 0; attempt < 3 && Loc is not MineShaft; attempt++)
                                    {
                                        Loc.checkAction(new xLocation(door.Value.X, door.Value.Y), Game1.viewport, Player);
                                        for (int t = 0; t < 240 && Loc is not MineShaft; t++)
                                        {
                                            if (Game1.activeClickableMenu is DialogueBox { isQuestion: false } unlockMsg)
                                                unlockMsg.closeDialogue();
                                            yield return null;
                                        }
                                    }
                                }
                                foreach (var s in WaitSceneSettled())
                                    yield return s;
                                o.Succeed();
                                continue;
                            }
                        }
                        if (Loc is MineShaft myMine)
                        {
                            if (myMine.mineLevel > targetL)
                            {
                                Game1.chatBox?.textBoxEnter($"我在矿洞第 {myMine.mineLevel} 层，你在第 {targetL} 层，我先在这里等你");
                                yield return ActionResult.Success($"我在矿洞第 {myMine.mineLevel} 层，比 {target.Name}（第 {targetL} 层）更深，先停下来等待");
                                yield break;
                            }
                            var ladder = NearestMineTile(myMine, 173);
                            if (ladder.HasValue)
                            {
                                foreach (var s in GoAdjacent(ladder.Value, o))
                                    yield return s;
                                if (o.Ok)
                                {
                                    myMine.checkAction(new xLocation(ladder.Value.X, ladder.Value.Y), Game1.viewport, Player);
                                    for (int t = 0; t < 300 && Loc == myMine; t++)
                                        yield return null;
                                    foreach (var s in WaitSceneSettled())
                                        yield return s;
                                    o.Succeed();
                                    continue;
                                }
                            }
                            foreach (var s in WaitTicks(20))
                                yield return s;
                            continue;
                        }
                    }
                    else
                    {
                        if (name == null || Game1.isFestival() || where.IsTemporary)
                        {
                            yield return ActionResult.Fail($"{target.Name} 现在在节日或者临时的地方，跟不过去。要去节日用 festival enter");
                            yield break;
                        }
                        foreach (var s in TravelInner(name, o, exactName: true))
                            yield return s;
                        if (!o.Ok)
                        {
                            yield return ActionResult.Fail($"{target.Name} 在 {name}，走不过去：{o.Message}");
                            yield break;
                        }
                        yield return null;
                        continue;
                    }
                }

                // 2) 同图贴身护航：火山 0/5 层安全时顺手补水
                if (Loc is VolcanoDungeon curVd && (curVd.level.Value == 0 || curVd.level.Value == 5)
                    && !LiveMonsters(curVd).Any(m => Util.Manhattan(m.TilePoint, Player.TilePoint) <= 5))
                {
                    var notes = new List<string>();
                    foreach (var s in RefillCanInVolcano(curVd, notes))
                        yield return s;
                }

                // 自动陪打
                if (FollowAutoCombat)
                {
                    bool inDungeon = Loc is VolcanoDungeon or MineShaft;
                    bool hasNearThreat = LiveMonsters(Loc).Any(m =>
                        Util.Manhattan(m.TilePoint, Player.TilePoint) <= 5
                        || Util.Manhattan(m.TilePoint, target.TilePoint) <= 4);
                    if (hasNearThreat || (inDungeon && LiveMonsters(Loc).Any(m => Util.Manhattan(m.TilePoint, Player.TilePoint) <= 6)))
                    {
                        foreach (var s in FightInner(5, 0.35f, 15, st, o))
                            yield return s;
                        o.Succeed();
                        continue;
                    }
                }

                // 距离 > 3 格时靠近目标（地牢内带清障/浇岩浆，普通地图短段寻路）
                var me = Player.TilePoint;
                var there = target.TilePoint;
                if (Util.Manhattan(me, there) > 3)
                {
                    var goals = Pathfinder.AdjacentStandTiles(Loc, there);
                    if (goals.Count == 0)
                        goals = Pathfinder.NearestStandTiles(Loc, there, 2);

                    if (Loc is VolcanoDungeon or MineShaft)
                    {
                        var clearPath = goals.Count > 0
                            ? Pathfinder.FindPath(Loc, me, goals, 12000, clearable: ClearableObstacle, clearCost: 6)
                            : null;
                        if (clearPath != null && clearPath.Count >= 2)
                        {
                            var segGoal = clearPath[Math.Min(clearPath.Count - 1, 6)];
                            foreach (var s in GoToAnyClearing(new[] { segGoal }, o, target.Name))
                                yield return s;
                            o.Succeed();
                            continue;
                        }
                    }
                    else
                    {
                        var path = goals.Count > 0 ? Pathfinder.FindPath(Loc, me, goals, 8000) : null;
                        if (path != null && path.Count >= 2)
                        {
                            foreach (var s in WalkPath(path.Take(6).ToList(), o))
                                yield return s;
                            o.Succeed();
                            continue;
                        }
                    }
                }

                foreach (var s in WaitTicks(15))
                    yield return s;
            }

            var last = ResolveFollowTarget();
            yield return ActionResult.Success($"护航跟随了 {seconds} 秒" + (last != null ? $"，{last.Name} 在 {last.currentLocation?.NameOrUniqueName} ({last.TilePoint.X},{last.TilePoint.Y})" : ""));
        }
    }
}
