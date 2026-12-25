using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using StardewModdingAPI;
using StardewValley;

namespace BlindWhaleFarmer
{
    /// <summary>
    /// 按游戏日记录 AI 真实执行成功的工作台账（仅统计以“成功”开头的工具结果），保留最近 14 个游戏日。
    /// </summary>
    internal static class DailyWorkLedger
    {
        private sealed class LedgerFile
        {
            [JsonPropertyName("days")]
            public List<DayRecord> Days { get; set; } = new();
        }

        private sealed class DayRecord
        {
            [JsonPropertyName("game_day")]
            public string GameDay { get; set; } = "";

            [JsonPropertyName("real_date")]
            public string RealDate { get; set; } = "";

            [JsonPropertyName("watered")]
            public int Watered { get; set; }

            [JsonPropertyName("harvested")]
            public int Harvested { get; set; }

            [JsonPropertyName("shipped")]
            public int Shipped { get; set; }

            [JsonPropertyName("fish")]
            public int Fish { get; set; }

            [JsonPropertyName("kills")]
            public int Kills { get; set; }

            [JsonPropertyName("floors")]
            public List<string> Floors { get; set; } = new();

            [JsonPropertyName("organized")]
            public int Organized { get; set; }

            [JsonPropertyName("spent")]
            public List<string> Spent { get; set; } = new();

            [JsonPropertyName("walnuts")]
            public int Walnuts { get; set; }

            [JsonPropertyName("sleep_at")]
            public string SleepAt { get; set; } = "";

            [JsonPropertyName("highlights")]
            public List<string> Highlights { get; set; } = new();
        }

        private const int MaxDays = 14;
        private const int MaxHighlights = 6;

        private static readonly object ledgerLock = new();
        private static readonly JsonSerializerOptions JsonOpts = new()
        {
            WriteIndented = true,
            Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping
        };

        private static string fallbackFilePath;
        private static LedgerFile cachedLedger;
        private static bool dirty;

        /// <summary>设置 /stardew-mem 不存在时的本地回退路径。</summary>
        public static void Configure(string fallbackPath)
        {
            lock (ledgerLock)
            {
                fallbackFilePath = string.IsNullOrWhiteSpace(fallbackPath) ? null : fallbackPath;
                cachedLedger = null;
                dirty = false;
            }
        }

        private static string ResolvePath()
        {
            if (Directory.Exists("/stardew-mem"))
                return "/stardew-mem/memory/work-ledger.json";
            if (!string.IsNullOrWhiteSpace(fallbackFilePath))
                return fallbackFilePath;
            return Path.Combine(AppContext.BaseDirectory, "work-ledger.json");
        }

        private static string CurrentGameDay()
        {
            if (Game1.player == null || Game1.year <= 0)
                return "未知日期";
            return $"{Game1.year}年{Util.Season}{Game1.dayOfMonth}日";
        }

        private static LedgerFile EnsureLoadedLocked()
        {
            if (cachedLedger != null)
                return cachedLedger;

            string path = ResolvePath();
            LedgerFile loaded = null;
            try
            {
                if (File.Exists(path))
                {
                    string json = File.ReadAllText(path);
                    if (!string.IsNullOrWhiteSpace(json))
                        loaded = JsonSerializer.Deserialize<LedgerFile>(json, JsonOpts);
                }
            }
            catch (Exception ex)
            {
                GameActions.LogMonitor?.Log($"读取每日工作台账失败（{path}）：{ex.Message}，将使用空台账", LogLevel.Warn);
            }

            loaded ??= new LedgerFile();
            loaded.Days ??= new List<DayRecord>();
            cachedLedger = loaded;
            return cachedLedger;
        }

        private static DayRecord EnsureTodayLocked()
        {
            var ledger = EnsureLoadedLocked();
            string gameDay = CurrentGameDay();
            string realDate = DateTime.Now.ToString("yyyy-MM-dd");

            var existing = ledger.Days.LastOrDefault(d => d.GameDay == gameDay);
            if (existing != null)
            {
                existing.RealDate = realDate;
                existing.Floors ??= new List<string>();
                existing.Spent ??= new List<string>();
                existing.Highlights ??= new List<string>();
                return existing;
            }

            var created = new DayRecord
            {
                GameDay = gameDay,
                RealDate = realDate
            };
            ledger.Days.Add(created);
            while (ledger.Days.Count > MaxDays)
                ledger.Days.RemoveAt(0);
            dirty = true;
            return created;
        }

        private static int MatchInt(string text, string pattern)
        {
            var m = Regex.Match(text, pattern);
            return m.Success && int.TryParse(m.Groups[1].Value, out int v) ? v : 0;
        }

        private static void AddHighlight(DayRecord day, string note)
        {
            if (string.IsNullOrWhiteSpace(note) || day.Highlights.Count >= MaxHighlights)
                return;
            note = note.Trim();
            if (!day.Highlights.Contains(note))
                day.Highlights.Add(note);
        }

        /// <summary>记录单次工具执行结果；仅统计以“成功”开头的真实结果，失败一律忽略。</summary>
        public static void RecordToolResult(string toolName, string result, string locName)
        {
            if (string.IsNullOrEmpty(toolName) || result == null || !result.StartsWith("成功"))
                return;

            lock (ledgerLock)
            {
                var day = EnsureTodayLocked();
                bool updated = true;

                switch (toolName)
                {
                    case "water_crops":
                        day.Watered += MatchInt(result, @"浇了\s*(\d+)\s*株");
                        break;

                    case "harvest_crops":
                        day.Harvested += MatchInt(result, @"收获了\s*(\d+)\s*株")
                                       + MatchInt(result, @"捡了\s*(\d+)\s*个");
                        break;

                    case "ship_items":
                        day.Shipped += MatchInt(result, @"已把\s*(\d+)\s*个");
                        break;

                    case "fish":
                    {
                        int caught = MatchInt(result, @"钓到\s*(\d+)\s*次");
                        day.Fish += caught;
                        if (result.Contains("传说") || result.Contains("宝箱"))
                            AddHighlight(day, $"钓鱼收获（{locName ?? "水边"}）：钓到 {caught} 次");
                        break;
                    }

                    case "fight":
                        day.Kills += MatchInt(result, @"打倒\s*(\d+)\s*只");
                        break;

                    case "explore_mine":
                    {
                        var floorMatch = Regex.Match(result, @"从(.+?)下到(.+?)（");
                        if (floorMatch.Success)
                        {
                            string span = $"{floorMatch.Groups[1].Value.Trim()}→{floorMatch.Groups[2].Value.Trim()}";
                            if (!day.Floors.Contains(span))
                                day.Floors.Add(span);
                            AddHighlight(day, $"下矿：{span}");
                        }
                        day.Kills += MatchInt(result, @"打倒\s*(\d+)\s*只");
                        var lootMatch = Regex.Match(result, @"开宝箱拿到：([^；。]+)");
                        if (lootMatch.Success)
                            AddHighlight(day, $"矿洞宝箱：{lootMatch.Groups[1].Value.Trim()}");
                        break;
                    }

                    case "explore_volcano":
                    {
                        var floorMatch = Regex.Match(result, @"从(.+?)到了(.+?)（");
                        if (floorMatch.Success)
                        {
                            string span = $"火山 {floorMatch.Groups[1].Value.Trim()}→{floorMatch.Groups[2].Value.Trim()}";
                            if (!day.Floors.Contains(span))
                                day.Floors.Add(span);
                            AddHighlight(day, span);
                        }
                        day.Kills += MatchInt(result, @"打倒\s*(\d+)\s*只");
                        var lootMatch = Regex.Match(result, @"开宝箱拿到：([^；。]+)");
                        if (lootMatch.Success)
                            AddHighlight(day, $"火山宝箱：{lootMatch.Groups[1].Value.Trim()}");
                        break;
                    }

                    case "organize_chests":
                    {
                        int count = 0;
                        foreach (Match m in Regex.Matches(result, @"[×x](\d+)"))
                        {
                            if (int.TryParse(m.Groups[1].Value, out int n))
                                count += n;
                        }
                        if (count == 0 && result.Contains("存起来了"))
                            count = 1;
                        day.Organized += count;
                        break;
                    }

                    case "buy":
                    case "upgrade_tool":
                    case "build":
                    {
                        string body = result.StartsWith("成功：") ? result.Substring(3) : result;
                        string shortBody = body.Length > 60 ? body.Substring(0, 60) + "…" : body;
                        var spendMatch = Regex.Match(result, @"(?:花了|花费)\s*([^）\s，。]+)");
                        string spentNote = spendMatch.Success
                            ? $"{toolName}: {spendMatch.Groups[1].Value}"
                            : $"{toolName}: {shortBody}";
                        day.Spent.Add(spentNote);
                        AddHighlight(day, shortBody);
                        break;
                    }

                    case "collect_walnuts":
                    {
                        int got = MatchInt(result, @"捡到\s*(\d+)\s*个金核桃");
                        day.Walnuts += got;
                        if (got > 0)
                            AddHighlight(day, $"在 {locName ?? "姜岛"} 找到 {got} 个金核桃");
                        break;
                    }

                    default:
                        updated = false;
                        break;
                }

                if (updated)
                    dirty = true;
            }
        }

        /// <summary>记录当日睡觉地点。</summary>
        public static void RecordSleepLocation(string houseName)
        {
            if (string.IsNullOrWhiteSpace(houseName))
                return;

            lock (ledgerLock)
            {
                var day = EnsureTodayLocked();
                day.SleepAt = houseName.Trim();
                dirty = true;
            }
        }

        /// <summary>原子写盘，保留最近 14 天；异常仅记警告日志，不阻塞游戏。</summary>
        public static void Flush(bool endOfDay = false)
        {
            lock (ledgerLock)
            {
                if (!dirty && !endOfDay)
                    return;

                var ledger = EnsureLoadedLocked();
                while (ledger.Days.Count > MaxDays)
                    ledger.Days.RemoveAt(0);

                string path = ResolvePath();
                try
                {
                    string dir = Path.GetDirectoryName(path);
                    if (!string.IsNullOrEmpty(dir))
                        Directory.CreateDirectory(dir);
                    string tmp = path + ".tmp";
                    File.WriteAllText(tmp, JsonSerializer.Serialize(ledger, JsonOpts));
                    File.Move(tmp, path, overwrite: true);
                    dirty = false;
                }
                catch (Exception ex)
                {
                    GameActions.LogMonitor?.Log($"写入每日工作台账失败（{path}）：{ex.Message}", LogLevel.Warn);
                }
            }
        }
    }
}
