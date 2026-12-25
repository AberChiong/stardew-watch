using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;
using StardewValley;
using StardewValley.Tools;

namespace BlindWhaleFarmer
{
    internal sealed partial class GameActions
    {
        // ───────────────────────── 花钱闸门：单笔 ≥5000g 要玩家批准 ─────────────────────────

        internal static StardewModdingAPI.IMonitor LogMonitor;

        internal static string SpendGatePath = "/stardew-mem/spend-gate.json";
        private const int DefaultSpendThreshold = 5000;
        private static readonly object spendLock = new();
        private static readonly JsonSerializerOptions SpendJson = new() { WriteIndented = true, Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };

        private static int ReadSpendThreshold()
        {
            try
            {
                if (System.IO.File.Exists(SpendGatePath))
                {
                    var node = JsonNode.Parse(System.IO.File.ReadAllText(SpendGatePath));
                    if (node?["threshold"] != null)
                        return Math.Clamp(SpendInt(node["threshold"]), 0, 10_000_000);
                }
            }
            catch { }
            return DefaultSpendThreshold;
        }

        /// <summary>最近一次 SpendAllowed 扣额度的那条批准；花钱没成时用它把额度还回去。小于 1000g 的不扣，为 null。</summary>
        private static string spendLastGrantId;
        private static bool spendWarned;

        private static readonly HashSet<string> NightAllowed = new()
        {
            "say", "wait", "sleep", "close_menu", "dialogue", "menu_click", "choose_profession", "set_name",
            "spend_request", "loadout_check", "update_notes", "cancel_action", "set_sleep_mode", "set_mode", "wait_chat",
            "get_state", "get_guide"
        };

        private static readonly HashSet<string> FestivalNightAllowed = new()
        {
            "festival", "leave_festival", "dialogue", "close_menu", "menu_click",
            "say", "wait", "wait_chat", "cancel_action", "set_mode", "update_notes",
            "get_state", "get_guide"
        };

        /// <summary>
        /// 夜晚守卫：22:00 以后 / 凌晨 06:00 以前 / 21:00 以后已经上床，只放行说话、等待、睡觉、关界面等。
        /// 节日进行中（水母节、万灵节都在 22:00 以后）优先放行节日和界面工具。
        /// 别拿 isInBed 单独判断：读档后它可能是上一晚残留的 true，会把早上 06:10 的正常动作全挡住。
        /// 返回 null 表示放行，否则是失败信息。必须在主线程调用。
        /// </summary>
        internal static string NightGuard(string toolName)
        {
            if (NightAllowed.Contains(toolName) || Game1.player == null)
                return null;
            if (Game1.CurrentEvent is { isFestival: true } && FestivalNightAllowed.Contains(toolName))
                return null;
            int t = Game1.timeOfDay;
            bool inBed = Game1.player.isInBed.Value;
            if (!(t >= 2200 || t < 600 || (inBed && t >= 2100)))
                return null;
            string why = inBed ? "已经上床了" : $"已经晚上 {Util.TimeString(t)} 点了";
            return ActionResult.Fail(why + "，除了说话、等待、睡觉、关界面以外不安排别的动作").Message;
        }

        private static string SpendDay() => $"{Game1.year}年{Util.Season}{Game1.dayOfMonth}日";

        private static string SpendDenial(int amount) =>
            $"这笔 {amount}g 的支出需要先申请：用 spend_request 说明买什么/多少钱/为什么，玩家在面板批准后就能花。";

        private static void SpendWarn(string msg) => LogMonitor?.Log(msg, StardewModdingAPI.LogLevel.Warn);

        private static string SpendStr(JsonNode n) =>
            n is JsonValue v && v.TryGetValue(out string s) ? s : n?.ToString();

        private static int SpendInt(JsonNode n)
        {
            if (n is JsonValue v)
            {
                if (v.TryGetValue(out int i))
                    return i;
                if (v.TryGetValue(out long l))
                    return (int)Math.Clamp(l, int.MinValue, int.MaxValue);
                if (v.TryGetValue(out double d))
                    return (int)d;
                if (v.TryGetValue(out string s) && int.TryParse(s, out int p))
                    return p;
            }
            return 0;
        }

        private static bool SpendNameMatch(string grantItem, string item) =>
            !string.IsNullOrWhiteSpace(grantItem) && !string.IsNullOrWhiteSpace(item)
            && (grantItem.Contains(item.Trim(), StringComparison.OrdinalIgnoreCase) || item.Contains(grantItem.Trim(), StringComparison.OrdinalIgnoreCase));

        /// <summary>
        /// 申请去重用的"核心词"：去掉括号里的补充说明、价格、单位和空白，只留东西本身。
        /// 「剪刀（Marnie 牧场 1000g）」与「剪刀（玛妮牧场）」都能归成「剪刀」，
        /// 否则同一件东西换个写法就会各建一条申请，玩家看到的就是"一直重复申请"。
        /// </summary>
        private static string SpendCoreName(string item)
        {
            if (string.IsNullOrWhiteSpace(item))
                return "";
            string s = item;
            int cut = 0;
            var sb = new System.Text.StringBuilder();
            foreach (char c in s)
            {
                if (c is '（' or '(' or '【' or '[')
                {
                    cut++;
                    continue;
                }
                if (c is '）' or ')' or '】' or ']')
                {
                    if (cut > 0)
                        cut--;
                    continue;
                }
                if (cut == 0)
                    sb.Append(c);
            }
            s = sb.ToString().ToLowerInvariant();
            // 价格、数量、单位、常见修饰词都当成噪音；先保留等级字再归一工具简称，避免"金镐"被削成"镐"无法与"金十字镐"匹配
            s = System.Text.RegularExpressions.Regex.Replace(s, @"\d+", "");
            s = s.Replace("金币", "");
            s = s.Replace("铱金", "铱");
            s = s.Replace("喷壶", "水壶");
            s = System.Text.RegularExpressions.Regex.Replace(s, @"(?<!十字)镐子?", "十字镐");
            s = System.Text.RegularExpressions.Regex.Replace(s, @"斧(?!头)", "斧头");
            s = System.Text.RegularExpressions.Regex.Replace(s, @"锄(?!头)", "锄头");
            foreach (string noise in new[] { "木材", "石头", "第一次", "第二次", "升级", "购买", "申请", "已备好", "已经", "个", "只", "把", "张", "块", "颗", "份", "套", "台", "棵", "袋", "买", "的", "g", "x", "×", "*" })
                s = s.Replace(noise, "");
            s = System.Text.RegularExpressions.Regex.Replace(s, @"[\s\-—_、,，.。:：/\\]+", "");
            return s;
        }

        /// <summary>
        /// 两条申请是不是同一件事：核心词一方包含另一方（或完全相同）。
        /// 只要待审队列里已有同类物品申请，即使换了数量或金额也视为重复，避免同物刷屏。
        /// </summary>
        private static bool SpendSameThing(string a, string b, int amountA, int amountB)
        {
            string ca = SpendCoreName(a);
            string cb = SpendCoreName(b);
            if (ca.Length >= 2 && cb.Length >= 2
                && (ca.Contains(cb, StringComparison.Ordinal) || cb.Contains(ca, StringComparison.Ordinal)))
                return true;
            return SpendNameMatch(a, b);
        }

        /// <summary>名字像、金额相同：用来判断"这条已经批过了"，不要求金额完全相等时用。</summary>
        private static bool SpendSimilar(string a, string b)
        {
            string ca = SpendCoreName(a);
            string cb = SpendCoreName(b);
            if (ca.Length >= 2 && cb.Length >= 2
                && (ca.Contains(cb, StringComparison.Ordinal) || cb.Contains(ca, StringComparison.Ordinal)))
                return true;
            return SpendNameMatch(a, b);
        }

        private static JsonObject SpendEmpty() => new JsonObject { ["requests"] = new JsonArray(), ["grants"] = new JsonArray(), ["denies"] = new JsonArray() };

        /// <summary>绝对游戏日序号（第1年春1日 = 0），用来算"拒绝后 N 天内别再申请"。</summary>
        private static int SpendDayNum()
        {
            int s = Util.Season switch { "春" => 0, "夏" => 1, "秋" => 2, _ => 3 };
            return (Game1.year - 1) * 112 + s * 28 + (Game1.dayOfMonth - 1);
        }

        private static int SpendParseDayNum(string label)
        {
            var m = System.Text.RegularExpressions.Regex.Match(label ?? "", @"(\d+)\s*年\s*([春夏秋冬])\s*(\d+)\s*日");
            if (!m.Success)
                return int.MinValue;
            int y = int.Parse(m.Groups[1].Value);
            int s = m.Groups[2].Value switch { "春" => 0, "夏" => 1, "秋" => 2, _ => 3 };
            int d = int.Parse(m.Groups[3].Value);
            return (y - 1) * 112 + s * 28 + (d - 1);
        }

        /// <summary>玩家最近拒绝过同类东西：返回提示语，否则 null。10 个游戏日内不再重复申请。</summary>
        private static string SpendDeniedRecently(JsonArray denies, string item, int amount)
        {
            int now = SpendDayNum();
            foreach (var node in denies)
            {
                if (node is not JsonObject d)
                    continue;
                if (!SpendSimilar(SpendStr(d["item"]), item))
                    continue;
                int at = SpendParseDayNum(SpendStr(d["day"]));
                if (at == int.MinValue)
                    continue;
                int age = now - at;
                if (age < 0 || age > 10)
                    continue;
                return $"玩家在 {SpendStr(d["day"])} 已经明确拒绝过「{SpendStr(d["item"])}」，这段时间别再申请了（要买等 10 个游戏日以后再说，或者等玩家主动提）。";
            }
            return null;
        }

        /// <summary>读审批文件：不存在就新建空的；读不出来（坏了、正被面板写）重试一次，还不行返回 null，日志里只警告一次。</summary>
        private static JsonObject SpendLoad()
        {
            var root = SpendLoadOnce(out Exception error);
            if (root == null)
            {
                System.Threading.Thread.Sleep(50);
                root = SpendLoadOnce(out error);
            }
            if (root != null)
            {
                spendWarned = false;
                return root;
            }
            if (!spendWarned)
            {
                spendWarned = true;
                SpendWarn($"花钱审批文件读不出来（{SpendGatePath}）：{error?.Message}。按“没有批准”处理");
            }
            return null;
        }

        private static JsonObject SpendLoadOnce(out Exception error)
        {
            error = null;
            try
            {
                if (!System.IO.File.Exists(SpendGatePath))
                {
                    var fresh = SpendEmpty();
                    SpendSave(fresh);
                    return fresh;
                }
                string text = System.IO.File.ReadAllText(SpendGatePath);
                if (string.IsNullOrWhiteSpace(text))
                    return SpendEmpty();
                var root = JsonNode.Parse(text) as JsonObject ?? throw new JsonException("根节点不是 JSON 对象");
                root["requests"] ??= new JsonArray();
                root["grants"] ??= new JsonArray();
                root["denies"] ??= new JsonArray();
                if (root["requests"] is not JsonArray || root["grants"] is not JsonArray || root["denies"] is not JsonArray)
                    throw new JsonException("requests / grants / denies 不是数组");
                return root;
            }
            catch (Exception ex)
            {
                error = ex;
                return null;
            }
        }

        /// <summary>先写临时文件再替换，面板读到的不会是写了一半的。</summary>
        private static bool SpendSave(JsonObject root)
        {
            try
            {
                string dir = System.IO.Path.GetDirectoryName(SpendGatePath);
                if (!string.IsNullOrEmpty(dir))
                    System.IO.Directory.CreateDirectory(dir);
                string tmp = SpendGatePath + ".tmp";
                System.IO.File.WriteAllText(tmp, root.ToJsonString(SpendJson));
                System.IO.File.Move(tmp, SpendGatePath, true);
                return true;
            }
            catch (Exception ex)
            {
                SpendWarn($"花钱审批文件写不进去（{SpendGatePath}）：{ex.Message}");
                return false;
            }
        }

        /// <summary>读档时调用：审批文件不存在就建一个，面板能直接读写。</summary>
        public static void EnsureSpendGateFile()
        {
            lock (spendLock)
                SpendLoad();
        }

        /// <summary>
        /// 找一条能付这笔钱的批准：物品名对得上、剩余额度够。
        /// 2026-12-06 起不再要求"批准日不是今天"：玩家在面板点了同意就是想让它现在去办，
        /// 之前那条"隔天才能花"的规矩让 AI 当天被拒后反复重新申请，玩家看到的就是"我同意了它还一直问"。
        /// </summary>
        private static JsonObject SpendFindGrant(JsonObject root, IEnumerable<string> names, int amount)
        {
            foreach (var node in (JsonArray)root["grants"])
            {
                if (node is not JsonObject g)
                    continue;
                if (SpendInt(g["amount"]) - SpendInt(g["used"]) < amount)
                    continue;
                string grantItem = SpendStr(g["item"]);
                if (names.Any(n => SpendSimilar(grantItem, n)))
                    return g;
            }
            return null;
        }

        private static bool SpendTry(IEnumerable<string> names, int amount, bool consume, out string denial)
        {
            denial = null;
            if (consume)
                spendLastGrantId = null;
            if (amount < ReadSpendThreshold())
                return true;
            lock (spendLock)
            {
                var root = SpendLoad();
                var grant = root == null ? null : SpendFindGrant(root, names.Where(n => !string.IsNullOrWhiteSpace(n)).ToList(), amount);
                if (grant == null)
                {
                    denial = SpendDenial(amount);
                    return false;
                }
                if (!consume)
                    return true;
                grant["used"] = SpendInt(grant["used"]) + amount;
                if (!SpendSave(root))
                {
                    denial = SpendDenial(amount) + "（批准记录写不回去，所以不能花）";
                    return false;
                }
                spendLastGrantId = SpendStr(grant["id"]);
                return true;
            }
        }

        /// <summary>
        /// 这笔钱能不能花：小于 1000g 直接行；否则要有前一天批准、还没用完的额度，找到就把 used 加上并写回文件。
        /// </summary>
        public static bool SpendAllowed(string item, int amount, out string denial) =>
            SpendTry(new[] { item }, amount, true, out denial);

        /// <summary>同 SpendAllowed，物品有几个叫法（显示名、内部名）时都试。</summary>
        internal static bool SpendAllowedAny(IEnumerable<string> names, int amount, out string denial) =>
            SpendTry(names, amount, true, out denial);

        /// <summary>只看现在能不能花，不扣额度。出门前先问一声，省得白跑一趟。</summary>
        internal static bool SpendPeekAny(IEnumerable<string> names, int amount, out string denial) =>
            SpendTry(names, amount, false, out denial);

        /// <summary>扣了额度但钱没花出去（买失败、少买了）：把没花的部分还回那条批准。grantId 为 null 或 back≤0 什么也不做。</summary>
        private static void SpendRefund(string grantId, int back)
        {
            if (grantId == null || back <= 0)
                return;
            lock (spendLock)
            {
                var root = SpendLoad();
                if (root == null)
                    return;
                foreach (var node in (JsonArray)root["grants"])
                {
                    if (node is JsonObject g && SpendStr(g["id"]) == grantId)
                    {
                        g["used"] = Math.Max(0, SpendInt(g["used"]) - back);
                        SpendSave(root);
                        return;
                    }
                }
            }
        }

        private static string SpendAppendRequest(string item, int amount, string why, out string error, out bool duplicate)
        {
            error = null;
            duplicate = false;
            lock (spendLock)
            {
                var root = SpendLoad();
                if (root == null)
                {
                    // 文件坏了：留一份备份，重新开始，不然永远没法申请
                    try
                    {
                        string backup = $"{SpendGatePath}.bad-{DateTime.Now:yyyyMMddHHmmss}";
                        System.IO.File.Move(SpendGatePath, backup, true);
                        SpendWarn($"花钱审批文件坏了，已备份到 {backup}，重新建了一个");
                    }
                    catch (Exception ex)
                    {
                        error = $"审批文件坏了而且没能备份：{ex.Message}";
                        return null;
                    }
                    root = SpendEmpty();
                    spendWarned = false;
                }
                var requests = (JsonArray)root["requests"];
                string denied = SpendDeniedRecently((JsonArray)root["denies"], item, amount);
                if (denied != null)
                {
                    error = denied;
                    return null;
                }
                // 去重：同样东西、同样金额的申请还挂着没批，直接复用那一条。
                // 以前这里无条件追加，AI 被门禁挡住就再申请一条，一天能堆出好几条一样的。
                foreach (var node in requests)
                {
                    if (node is not JsonObject r)
                        continue;
                    if (!SpendSameThing(SpendStr(r["item"]), item, SpendInt(r["amount"]), amount))
                        continue;
                    duplicate = true;
                    return SpendStr(r["id"]) ?? "";
                }
                string prefix = $"r-{DateTime.Now:yyyy-MM-dd}-";
                int seq = 0;
                foreach (var node in requests)
                {
                    string rid = node is JsonObject r ? SpendStr(r["id"]) : null;
                    if (rid != null && rid.StartsWith(prefix, StringComparison.Ordinal) && int.TryParse(rid.Substring(prefix.Length), out int k))
                        seq = Math.Max(seq, k);
                }
                string id = $"{prefix}{seq + 1}";
                requests.Add(new JsonObject
                {
                    ["id"] = id,
                    ["item"] = item,
                    ["amount"] = amount,
                    ["why"] = why,
                    ["day"] = SpendDay(),
                    ["created"] = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss")
                });
                if (!SpendSave(root))
                {
                    error = $"申请写不进 {SpendGatePath}";
                    return null;
                }
                return id;
            }
        }

        /// <summary>已经批准的额度里有没有能买这个东西的：有就返回一句提示，让 AI 别再重复申请。</summary>
        private static string SpendGrantHint(string item, int amount)
        {
            lock (spendLock)
            {
                var root = SpendLoad();
                if (root == null)
                    return null;
                foreach (var node in (JsonArray)root["grants"])
                {
                    if (node is not JsonObject g)
                        continue;
                    string grantItem = SpendStr(g["item"]);
                    if (!SpendSimilar(grantItem, item))
                        continue;
                    int left = SpendInt(g["amount"]) - SpendInt(g["used"]);
                    if (left < amount)
                        continue;
                    string day = SpendStr(g["day"]);
                    string id = SpendStr(g["id"]) ?? "?";
                    return $"已经批准过「{grantItem}」（编号 {id}，剩 {left}g，{day} 批的），不用再申请，直接买就行";
                }
                return null;
            }
        }

        /// <summary>校验工具升级申请：防止跳级（如普通镐直接申金镐）或写错官方价格。返回 null 表示不是工具升级或校验通过。</summary>
        private static string ValidateToolUpgradeSpendRequest(string item, int amount)
        {
            string lower = (item ?? "").ToLowerInvariant().Replace("金币", "");
            bool hasUpgradeHint = lower.Contains("升级") || lower.Contains("upgrade")
                || lower.Contains("铜") || lower.Contains("铁") || lower.Contains("钢") || lower.Contains("金") || lower.Contains("铱")
                || lower.Contains("copper") || lower.Contains("steel") || lower.Contains("iron") || lower.Contains("gold") || lower.Contains("iridium");
            if (!hasUpgradeHint)
                return null;

            int kind = -1; // 0=Pickaxe, 1=Axe, 2=Hoe, 3=WateringCan
            if (lower.Contains("镐") || lower.Contains("pickaxe"))
                kind = 0;
            else if (lower.Contains("斧") || lower.Contains("axe"))
                kind = 1;
            else if (lower.Contains("锄") || lower.Contains("hoe"))
                kind = 2;
            else if (lower.Contains("水壶") || lower.Contains("喷壶") || lower.Contains("watering"))
                kind = 3;
            if (kind < 0)
                return null;

            Func<Item, bool> isKind = kind switch
            {
                0 => i => i is Pickaxe,
                1 => i => i is Axe,
                2 => i => i is Hoe,
                _ => i => i is WateringCan,
            };
            string baseName = kind switch { 0 => "十字镐", 1 => "斧头", 2 => "锄头", _ => "水壶" };

            if (Player.toolBeingUpgraded.Value is Tool upgrading && isKind(upgrading))
                return ToolUpgradeStatus() + "，不用重复申请。";

            Tool current = Player.Items.Where(i => i != null && isKind(i)).OfType<Tool>()
                .OrderByDescending(t => t.UpgradeLevel).FirstOrDefault();
            if (current == null)
                return null;

            string[] tierNames = { "", "铜", "钢", "金", "铱" };
            int[] tierPrices = { 0, 2000, 5000, 10000, 25000 };
            string[] tierBars = { "", "铜锭", "铁锭", "金锭", "铱锭" };

            if (current.UpgradeLevel >= 4)
                return $"你身上的「{current.DisplayName}」已经是最高级（铱级），不需要再升级。";

            int reqTier = 0;
            if (lower.Contains("铱") || lower.Contains("iridium"))
                reqTier = 4;
            else if (lower.Contains("金") || lower.Contains("gold"))
                reqTier = 3;
            else if (lower.Contains("钢") || lower.Contains("铁") || lower.Contains("steel") || lower.Contains("iron"))
                reqTier = 2;
            else if (lower.Contains("铜") || lower.Contains("copper"))
                reqTier = 1;

            int nextLevel = current.UpgradeLevel + 1;
            string nextName = tierNames[nextLevel] + baseName;
            int nextPrice = tierPrices[nextLevel];
            string nextBar = tierBars[nextLevel];

            if (reqTier > 0)
            {
                if (reqTier <= current.UpgradeLevel)
                    return $"你身上已经有「{current.DisplayName}」，不需要再申请升级成{tierNames[reqTier]}{baseName}。";
                int threshold = ReadSpendThreshold();
                if (reqTier > nextLevel)
                    return $"工具必须逐级升级，不能跳级！你当前是「{current.DisplayName}」，下一级只能先升级为「{nextName}」（{nextPrice}g + 5个{nextBar}），之后才能升到{tierNames[reqTier]}{baseName}。"
                        + (nextPrice < threshold ? $"（{nextPrice}g 低于 {threshold}g 免批门槛，材料够直接 upgrade_tool 即可，无需申请）" : "");
                if (reqTier == nextLevel && amount != nextPrice)
                    return $"「{nextName}」的铁匠铺官方价格是 {nextPrice}g（不是 {amount}g）+ 5个{nextBar}。"
                        + (nextPrice < threshold ? $"低于 {threshold}g 免批门槛，材料够直接 upgrade_tool 即可，无需申请。" : $"请按实际价格 {nextPrice}g 申请。");
            }
            else if (amount != nextPrice)
            {
                int threshold = ReadSpendThreshold();
                return $"你当前是「{current.DisplayName}」，下一级「{nextName}」的铁匠铺官方价格是 {nextPrice}g（不是 {amount}g）+ 5个{nextBar}。"
                    + (nextPrice < threshold ? $"低于 {threshold}g 免批门槛，材料够直接 upgrade_tool 即可，无需申请。" : $"请写明升级「{nextName}」并按 {nextPrice}g 申请。");
            }
            return null;
        }

        /// <summary>spend_request：写一条花钱申请并在聊天里说一句。这里不花钱。</summary>
        public IEnumerable<object> SpendRequest(string item, int amount, string why)
        {
            item = (item ?? "").Replace('\r', ' ').Replace('\n', ' ').Trim();
            why = (why ?? "").Replace('\r', ' ').Replace('\n', ' ').Trim();
            if (item.Length == 0 || why.Length == 0)
            {
                yield return ActionResult.Fail("申请要写清楚买什么（item）和为什么（why）");
                yield break;
            }
            if (amount <= 0)
            {
                yield return ActionResult.Fail("金额（amount）要大于 0");
                yield break;
            }
            if (ValidateToolUpgradeSpendRequest(item, amount) is string toolErr)
            {
                yield return ActionResult.Fail(toolErr);
                yield break;
            }
            int spendThreshold = ReadSpendThreshold();
            if (amount < spendThreshold)
            {
                yield return ActionResult.Success($"低于 {spendThreshold}g 的支出无需审批，直接买就行");
                yield break;
            }
            if (item.Length > 60)
                item = item.Substring(0, 60);
            if (why.Length > 200)
                why = why.Substring(0, 200);

            string id = SpendGrantHint(item, amount);
            if (id != null)
            {
                yield return ActionResult.Success(id);
                yield break;
            }

            id = SpendAppendRequest(item, amount, why, out string error, out bool duplicate);
            if (id == null)
            {
                yield return ActionResult.Fail(error);
                yield break;
            }

            if (duplicate)
            {
                yield return ActionResult.Success($"之前已经申请过（编号 {id}：{item} {amount}g），还在等玩家批准，不要重复申请；批准后马上就能办。");
                yield break;
            }

            string line = $"【花钱申请】想买 {item}，{amount}g，理由：{why}。请在面板上批准，批准后我马上就去办。";
            try
            {
                if (StardewModdingAPI.Context.IsMultiplayer)
                    Game1.chatBox?.textBoxEnter(line);
                else
                    Game1.chatBox?.addInfoMessage(line);
            }
            catch (Exception ex)
            {
                SpendWarn("花钱申请的聊天消息没发出去：" + ex.Message);
            }
            yield return ActionResult.Success($"申请已记下，编号 {id}：{item} {amount}g。玩家在面板批准后马上就能办，批准前先别买");
        }

        /// <summary>供 get_state / 记忆秘书直读：返回当前已批准未用完的额度和待审批列表，无内容返回 null。</summary>
        internal static string SpendGateSummary()
        {
            lock (spendLock)
            {
                var root = SpendLoad();
                if (root == null)
                    return null;
                var grants = new List<string>();
                foreach (var node in (JsonArray)root["grants"])
                {
                    if (node is not JsonObject g)
                        continue;
                    int left = SpendInt(g["amount"]) - SpendInt(g["used"]);
                    if (left <= 0)
                        continue;
                    string item = SpendStr(g["item"]) ?? "?";
                    string id = SpendStr(g["id"]) ?? "?";
                    grants.Add($"{item}（剩余 {left}g，编号 {id}）");
                }
                var reqs = new List<string>();
                foreach (var node in (JsonArray)root["requests"])
                {
                    if (node is not JsonObject r)
                        continue;
                    string item = SpendStr(r["item"]) ?? "?";
                    int amt = SpendInt(r["amount"]);
                    string id = SpendStr(r["id"]) ?? "?";
                    reqs.Add($"{item} {amt}g（编号 {id}）");
                }
                if (grants.Count == 0 && reqs.Count == 0)
                    return null;
                var lines = new List<string>();
                if (grants.Count > 0)
                    lines.Add("【已批准待执行支出（直接去办，无需再问）】" + string.Join("；", grants));
                if (reqs.Count > 0)
                    lines.Add("【待玩家审批（勿重复申请，任何玩家均可批准）】" + string.Join("；", reqs));
                return string.Join("\n", lines);
            }
        }
    }
}
