using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.Xna.Framework;
using StardewValley;
using StardewValley.Objects;

namespace BlindWhaleFarmer
{
    internal sealed class ChestRuleEntry
    {
        public string ChestId { get; set; } = "";
        public string Location { get; set; } = "Farm";
        public int X { get; set; }
        public int Y { get; set; }
        public string Label { get; set; } = "";
        public int[] Color { get; set; }
        public bool IsDefaultColor { get; set; } = true;
        public bool Locked { get; set; }
        public HashSet<string> Items { get; set; } = new(StringComparer.OrdinalIgnoreCase);
        public HashSet<string> Buckets { get; set; } = new(StringComparer.OrdinalIgnoreCase);
    }

    internal sealed class ChestRulesConfig
    {
        public int Version { get; set; } = 1;
        public bool StrictMode { get; set; } = true;
        public string MultiChestMode { get; set; } = "overflow";
        public bool AllowAiOrganize { get; set; }
        public List<ChestRuleEntry> Chests { get; set; } = new();
    }

    internal static class ChestRulesStore
    {
        internal const string ChestIdModDataKey = "stardew-watch/chestId";
        internal static string ChestRulesPath = "/stardew-mem/chest-rules.json";

        private static readonly object CacheLock = new();
        private static DateTime lastMtimeUtc = DateTime.MinValue;
        private static ChestRulesConfig cached = new();

        public static ChestRulesConfig Load()
        {
            lock (CacheLock)
            {
                try
                {
                    if (!File.Exists(ChestRulesPath))
                        return new ChestRulesConfig();
                    var mtime = File.GetLastWriteTimeUtc(ChestRulesPath);
                    if (mtime == lastMtimeUtc && cached != null)
                        return cached;
                    var raw = File.ReadAllText(ChestRulesPath);
                    var node = JsonNode.Parse(raw) as JsonObject;
                    if (node == null)
                        return new ChestRulesConfig();

                    var cfg = new ChestRulesConfig
                    {
                        Version = node["version"]?.GetValue<int>() ?? 1,
                        StrictMode = node["strictMode"]?.GetValue<bool>() ?? true,
                        MultiChestMode = (node["multiChestMode"]?.ToString() ?? "overflow").Trim().Equals("split", StringComparison.OrdinalIgnoreCase) ? "split" : "overflow",
                        AllowAiOrganize = node["allowAiOrganize"]?.GetValue<bool>() ?? false,
                    };
                    if (node["chests"] is JsonArray arr)
                    {
                        foreach (var el in arr.OfType<JsonObject>())
                        {
                            var entry = new ChestRuleEntry
                            {
                                ChestId = (el["chestId"]?.ToString() ?? "").Trim(),
                                Location = (el["location"]?.ToString() ?? "Farm").Trim(),
                                X = el["x"]?.GetValue<int>() ?? 0,
                                Y = el["y"]?.GetValue<int>() ?? 0,
                                Label = (el["label"]?.ToString() ?? "").Trim(),
                                IsDefaultColor = el["isDefaultColor"]?.GetValue<bool>() ?? true,
                                Locked = el["locked"]?.GetValue<bool>() ?? false,
                            };
                            if (el["color"] is JsonArray col && col.Count >= 3)
                            {
                                entry.Color = new[]
                                {
                                    Math.Clamp(col[0]?.GetValue<int>() ?? 0, 0, 255),
                                    Math.Clamp(col[1]?.GetValue<int>() ?? 0, 0, 255),
                                    Math.Clamp(col[2]?.GetValue<int>() ?? 0, 0, 255),
                                };
                            }
                            if (el["items"] is JsonArray itemsArr)
                            {
                                foreach (var it in itemsArr)
                                {
                                    var s = it?.ToString()?.Trim();
                                    if (!string.IsNullOrEmpty(s))
                                        entry.Items.Add(s);
                                }
                            }
                            if (el["buckets"] is JsonArray bArr)
                            {
                                foreach (var b in bArr)
                                {
                                    var s = b?.ToString()?.Trim();
                                    if (!string.IsNullOrEmpty(s))
                                        entry.Buckets.Add(s);
                                }
                            }
                            cfg.Chests.Add(entry);
                        }
                    }
                    lastMtimeUtc = mtime;
                    cached = cfg;
                    return cfg;
                }
                catch
                {
                    return new ChestRulesConfig();
                }
            }
        }

        public static (Point tile, Chest chest)? ReconcileChest(
            ChestRuleEntry rule,
            IEnumerable<(Point tile, Chest chest)> pool)
        {
            if (rule == null)
                return null;
            var list = pool as IList<(Point tile, Chest chest)> ?? pool.ToList();
            if (!string.IsNullOrEmpty(rule.ChestId))
            {
                foreach (var c in list)
                {
                    if (c.chest.modData.TryGetValue(ChestIdModDataKey, out var id) && id == rule.ChestId)
                        return c;
                }
            }
            foreach (var c in list)
            {
                if (c.tile.X == rule.X && c.tile.Y == rule.Y)
                    return c;
            }
            return null;
        }

        public static int ItemQuality(Item i) => i is StardewValley.Object so ? so.Quality : 0;

        /// <summary>
        /// 解析带可选星级后缀的规则 token，例如 "(O)454@q4" 或 "crops_fruit@q0,1"。
        /// qualities 为 null 表示全星级通吃（未指定或已包含 0,1,2,4 全部 4 个星级）。
        /// </summary>
        public static (string baseKey, HashSet<int> qualities) ParseRuleToken(string token)
        {
            if (string.IsNullOrWhiteSpace(token))
                return ("", null);
            string t = token.Trim();
            int at = t.IndexOf("@q", StringComparison.OrdinalIgnoreCase);
            if (at < 0)
                return (t, null);
            string baseKey = t.Substring(0, at).Trim();
            string qPart = t.Substring(at + 2).Trim();
            if (string.IsNullOrEmpty(qPart))
                return (baseKey, null);
            var qs = new HashSet<int>();
            foreach (var part in qPart.Split(','))
            {
                if (int.TryParse(part.Trim(), out int q) && q is 0 or 1 or 2 or 4)
                    qs.Add(q);
            }
            if (qs.Count == 0 || (qs.Contains(0) && qs.Contains(1) && qs.Contains(2) && qs.Contains(4)))
                return (baseKey, null);
            return (baseKey, qs);
        }
    }
}
