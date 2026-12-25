using System;
using System.IO;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;
using StardewModdingAPI;

namespace BlindWhaleFarmer
{
    /// <summary>
    /// 按现实日期统计每日 LLM 请求数与 Token 消耗，防止超额调用。
    /// 账本不随游戏读档回滚，跨现实日自动重置。
    /// </summary>
    internal static class TokenBudget
    {
        private sealed class BudgetLedger
        {
            public string Date { get; set; } = "";
            public int Requests { get; set; }
            public long PromptTokens { get; set; }
            public long CacheHitTokens { get; set; }
            public long CompletionTokens { get; set; }
            public long TotalTokens { get; set; }
        }

        private static readonly object budgetLock = new();
        private static readonly JsonSerializerOptions JsonOpts = new()
        {
            WriteIndented = true,
            Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping
        };

        private static string fallbackFilePath;
        private static BudgetLedger cachedLedger;

        /// <summary>设置 /stardew-mem 不存在时的本地回退路径。</summary>
        public static void Configure(string fallbackPath)
        {
            lock (budgetLock)
            {
                fallbackFilePath = string.IsNullOrWhiteSpace(fallbackPath) ? null : fallbackPath;
                cachedLedger = null;
            }
        }

        private static string TodayString() => DateTime.Now.ToString("yyyy-MM-dd");

        private static string ResolvePath()
        {
            if (Directory.Exists("/stardew-mem"))
                return "/stardew-mem/token-budget.json";
            if (!string.IsNullOrWhiteSpace(fallbackFilePath))
                return fallbackFilePath;
            return Path.Combine(AppContext.BaseDirectory, "token-budget.json");
        }

        private static BudgetLedger EnsureTodayLocked()
        {
            string today = TodayString();
            if (cachedLedger != null && cachedLedger.Date == today)
                return cachedLedger;

            string path = ResolvePath();
            BudgetLedger loaded = null;
            try
            {
                if (File.Exists(path))
                {
                    string json = File.ReadAllText(path);
                    if (!string.IsNullOrWhiteSpace(json))
                        loaded = JsonSerializer.Deserialize<BudgetLedger>(json, JsonOpts);
                }
            }
            catch (Exception ex)
            {
                GameActions.LogMonitor?.Log($"读取 Token 预算账本失败（{path}）：{ex.Message}，将重置今日账本", LogLevel.Warn);
            }

            if (loaded == null || loaded.Date != today)
            {
                loaded = new BudgetLedger { Date = today };
                SaveLocked(loaded, path);
            }

            cachedLedger = loaded;
            return cachedLedger;
        }

        private static void SaveLocked(BudgetLedger ledger, string path)
        {
            try
            {
                string dir = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir))
                    Directory.CreateDirectory(dir);
                string tmp = path + ".tmp";
                File.WriteAllText(tmp, JsonSerializer.Serialize(ledger, JsonOpts));
                File.Move(tmp, path, overwrite: true);
            }
            catch (Exception ex)
            {
                GameActions.LogMonitor?.Log($"写入 Token 预算账本失败（{path}）：{ex.Message}", LogLevel.Warn);
            }
        }

        /// <summary>检查当前是否仍允许发起一次 LLM 请求；超限时返回 false 及中文原因。</summary>
        public static bool CanCall(ModConfig config, out string reason)
        {
            lock (budgetLock)
            {
                var ledger = EnsureTodayLocked();
                if (config != null)
                {
                    if (config.DailyMaxRequests > 0 && ledger.Requests >= config.DailyMaxRequests)
                    {
                        reason = $"今日请求次数已达上限（{ledger.Requests}/{config.DailyMaxRequests} 次），已暂停调用。";
                        return false;
                    }
                    if (config.DailyMaxTokens > 0 && ledger.TotalTokens >= config.DailyMaxTokens)
                    {
                        reason = $"今日 Token 用量已达上限（{ledger.TotalTokens}/{config.DailyMaxTokens}），已暂停调用。";
                        return false;
                    }
                }
                reason = null;
                return true;
            }
        }

        /// <summary>累加一次请求的 Token 消耗并原子写盘。</summary>
        public static void Record(int promptTokens, int cacheHitTokens, int completionTokens)
        {
            long p = Math.Max(0, promptTokens);
            long c = Math.Max(0, cacheHitTokens);
            long comp = Math.Max(0, completionTokens);

            lock (budgetLock)
            {
                var ledger = EnsureTodayLocked();
                ledger.Requests += 1;
                ledger.PromptTokens += p;
                ledger.CacheHitTokens += c;
                ledger.CompletionTokens += comp;
                ledger.TotalTokens += p + comp;
                SaveLocked(ledger, ResolvePath());
            }
        }

        /// <summary>返回人类可读的一行今日用量摘要。</summary>
        public static string Display(ModConfig config)
        {
            lock (budgetLock)
            {
                var ledger = EnsureTodayLocked();
                string maxReq = config != null && config.DailyMaxRequests > 0 ? config.DailyMaxRequests.ToString() : "不限";
                string maxTok = config != null && config.DailyMaxTokens > 0 ? config.DailyMaxTokens.ToString() : "不限";
                double hitRate = ledger.PromptTokens > 0
                    ? Math.Round(ledger.CacheHitTokens * 100.0 / ledger.PromptTokens, 1)
                    : 0.0;
                return $"今日请求 {ledger.Requests}/{maxReq} 次，Token {ledger.TotalTokens}/{maxTok}（缓存命中 {hitRate:0.#}%）";
            }
        }

        /// <summary>返回结构化的今日预算状态 JSON。</summary>
        public static JsonObject StatusJson(ModConfig config)
        {
            lock (budgetLock)
            {
                var ledger = EnsureTodayLocked();
                double hitRate = ledger.PromptTokens > 0
                    ? Math.Round(ledger.CacheHitTokens * 100.0 / ledger.PromptTokens, 1)
                    : 0.0;
                return new JsonObject
                {
                    ["date"] = ledger.Date,
                    ["requests"] = ledger.Requests,
                    ["dailyMaxRequests"] = config?.DailyMaxRequests ?? 0,
                    ["promptTokens"] = ledger.PromptTokens,
                    ["cacheHitTokens"] = ledger.CacheHitTokens,
                    ["completionTokens"] = ledger.CompletionTokens,
                    ["totalTokens"] = ledger.TotalTokens,
                    ["dailyMaxTokens"] = (long)(config?.DailyMaxTokens ?? 0),
                    ["cacheHitRate"] = hitRate
                };
            }
        }
    }
}
