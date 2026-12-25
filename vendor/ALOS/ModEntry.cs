using System;
using System.Collections.Generic;
using System.Linq;
using ALOS.Framework;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewModdingAPI.Utilities;
using StardewValley;
using StardewValley.Buildings;
using StardewValley.Characters;
using StardewValley.Locations;
using StardewValley.Menus;
using StardewValley.Network;
using StardewValley.Objects;
using StardewValley.TerrainFeatures;
using SObject = StardewValley.Object;

namespace ALOS
{
    public class ModEntry : Mod
    {
        /// <summary>The mod configuration from the player.</summary>
        private ModConfig Config;

        private int gameTicks; //stores 1s game ticks for pause code
        private int skipTicks; //stores 1s game ticks for skip code
        private int gameClockTicks; //stores in game clock change
        private int numPlayers; //stores number of players

        /// <summary>Whether the main player is currently being automated.</summary>
        private bool IsAutomating;
        public int bedX;
        public int bedY;
        public bool clientPaused;
        private string lastInviteCode;

        //debug tools
        private bool debug;
        private bool shippingMenuActive;

        /// <summary>职业选择界面已经挂了多少帧（≈60/秒）。AI 有 20 秒来选，超时才兜底。</summary>
        private int professionChooserTicks;

        // 1.0.10：空闲省电模式（无人且世界冻结时降低心跳 + 跳过软渲染）
        private bool isIdlePowerSave;
        private bool idlePowerSaveManualOff;
        private DateTime? idleConditionSinceUtc;
        private int idleDrawCounter;
        private TimeSpan normalTargetElapsedTime = TimeSpan.FromTicks(166667);
        private bool hasSavedNormalElapsed;

        private readonly Dictionary<string, int> PreviousFriendships = new Dictionary<string, int>();  //stores friendship values

        public int connectionsCount = 1;

        private enum FestivalTimeoutStart
        {
            OnEntry,
            AfterMainEvent,
        }

        private sealed class FestivalSpec
        {
            public string Name;
            public Func<bool> IsToday;
            public int ResetCutoff;
            public bool RestoreHudOnReset;
            public bool HasMainEvent;
            public Func<int> CountdownSeconds;
            public string AnnounceText;
            public Action OnAnnounce;
            public FestivalTimeoutStart TimeoutStart;
            public Func<double> TimeoutSeconds;
        }

        private List<FestivalSpec> festivalSpecs;
        private FestivalSpec activeFestival;
        private DateTime? festivalRunStartUtc;
        private bool festivalAnnounced;
        private bool festivalMainEventStarted;
        private bool festivalMainEventStartedToday;
        private DateTime? festivalTimeoutStartUtc;
        private bool festivalTimeoutWarned;
        private bool warpingToFestival;
        private DateTime? warpingToFestivalSinceUtc;
        private bool startedFestivalEnd;
        private bool festivalFinishedToday;
        private bool festivalMorningAnnouncedToday;
        private bool eventCommandUsed;
        private string lastHandledFestivalCommand;
        private Multiplayer cachedMultiplayer;
        //variables for current time and date
        int currentTime = Game1.timeOfDay;
        SDate currentDate = SDate.Now();
        SDate eggFestival = new SDate(13, "spring");
        SDate dayAfterEggFestival = new SDate(14, "spring");
        SDate flowerDance = new SDate(24, "spring");
        SDate luau = new SDate(11, "summer");
        SDate danceOfJellies = new SDate(28, "summer");
        SDate stardewValleyFair = new SDate(16, "fall");
        SDate spiritsEve = new SDate(27, "fall");
        SDate festivalOfIce = new SDate(8, "winter");
        SDate feastOfWinterStar = new SDate(25, "winter");
        SDate granpasGhost = new SDate(1, "spring", 3);
        ///////////////////////////////////////////////////////

        //variables for timeout reset code

        private int timeOutTicksForReset;
        private int shippingMenuTimeoutTicks;
        private SDate currentDateForReset = SDate.Now();
        private SDate danceOfJelliesForReset = new SDate(28, "summer");
        private SDate spiritsEveForReset = new SDate(27, "fall");
        //////////////////////////

        public override void Entry(IModHelper helper)
        {

            this.Config = this.Helper.ReadConfig<ModConfig>();
            this.Helper.WriteConfig(this.Config);
            this.festivalSpecs = this.BuildFestivalSpecs();

            helper.ConsoleCommands.Add("alos.server", "Toggles headless 'auto mode' on/off", this.ToggleAutoMode);
            helper.ConsoleCommands.Add("alos.debug_server", "Turns debug mode on/off, lets server run when no players are connected", this.DebugToggle);
            helper.ConsoleCommands.Add("alos.go_to_sleep", "Toggles festivals on/off", this.HandleGoToBed);
		    helper.ConsoleCommands.Add("alos.pause", "Toggles festivals on/off", this.HandlePauseSingle);
            helper.ConsoleCommands.Add("alos.powersave", "Controls idle power-save mode (on|off|status)", this.HandlePowerSaveCommand);
            helper.ConsoleCommands.Add("alos.ensure_cabins", "查看或补齐联机小屋：alos.ensure_cabins [0-7]", this.HandleEnsureCabins);
            helper.ConsoleCommands.Add("alos.sleep_mode", "Controls auto-sleep location mode (valley|island|nearest|status)", this.HandleSleepModeCommand);


            helper.Events.GameLoop.SaveLoaded += this.OnSaveLoaded;
            helper.Events.GameLoop.DayStarted += this.OnDayStarted;
            helper.Events.GameLoop.Saving += this.OnSaving; // Shipping Menu handler
            helper.Events.Display.MenuChanged += this.OnMenuChanged; // Menu handler
            helper.Events.GameLoop.OneSecondUpdateTicked += this.OnOneSecondUpdateTicked; //game tick event handler
            helper.Events.GameLoop.TimeChanged += this.OnTimeChanged; // Time of day change handler
            helper.Events.GameLoop.UpdateTicked += this.OnUpdateTicked; //handles various events that should occur as soon as they are available
            helper.Events.Input.ButtonPressed += this.OnButtonPressed;
            helper.Events.Display.Rendered += this.OnRendered;
            helper.Events.Specialized.UnvalidatedUpdateTicked += OnUnvalidatedUpdateTick; //used bc only thing that gets throug save window
        }

        private void HandlePauseSingle(string arg1, string[] arg2)
        {
            this.clientPaused = !this.clientPaused;
		    Game1.netWorldState.Value.IsPaused = !this.clientPaused;
        }

        private void HandleGoToBed(string arg1, string[] arg2)
        {
            if (Context.IsWorldReady)
            {
                this.GoToBed();
            }
            
        }



        private void RefreshDates()
        {
            currentTime = Game1.timeOfDay;
            currentDate = SDate.Now();
            currentDateForReset = currentDate;
            eggFestival = new SDate(13, "spring");
            dayAfterEggFestival = new SDate(14, "spring");
            flowerDance = new SDate(24, "spring");
            luau = new SDate(11, "summer");
            danceOfJellies = new SDate(28, "summer");
            stardewValleyFair = new SDate(16, "fall");
            spiritsEve = new SDate(27, "fall");
            festivalOfIce = new SDate(8, "winter");
            feastOfWinterStar = new SDate(25, "winter");
            granpasGhost = new SDate(1, "spring", 3);
            danceOfJelliesForReset = danceOfJellies;
            spiritsEveForReset = spiritsEve;
        }

        private List<FestivalSpec> BuildFestivalSpecs()
        {
            return new List<FestivalSpec>
            {
                new FestivalSpec
                {
                    Name = "Egg Festival",
                    IsToday = () => currentDate == eggFestival,
                    ResetCutoff = 1410,
                    HasMainEvent = true,
                    CountdownSeconds = () => this.Config.eggHuntCountDownConfig,
                    AnnounceText = "The Egg Hunt will begin in {0:0.#} minutes.",
                    TimeoutStart = FestivalTimeoutStart.AfterMainEvent,
                    TimeoutSeconds = () => this.Config.eggFestivalTimeOut + 180,
                },
                new FestivalSpec
                {
                    Name = "Flower Dance",
                    IsToday = () => currentDate == flowerDance,
                    ResetCutoff = 1410,
                    HasMainEvent = true,
                    CountdownSeconds = () => this.Config.flowerDanceCountDownConfig,
                    AnnounceText = "The Flower Dance will begin in {0:0.#} minutes.",
                    TimeoutStart = FestivalTimeoutStart.AfterMainEvent,
                    TimeoutSeconds = () => this.Config.flowerDanceTimeOut + 90,
                },
                new FestivalSpec
                {
                    Name = "Luau",
                    IsToday = () => currentDate == luau,
                    ResetCutoff = 1410,
                    HasMainEvent = true,
                    CountdownSeconds = () => this.Config.luauSoupCountDownConfig,
                    AnnounceText = "The Soup Tasting will begin in {0:0.#} minutes.",
                    OnAnnounce = this.AddIridiumStarfruitToSoup,
                    TimeoutStart = FestivalTimeoutStart.AfterMainEvent,
                    TimeoutSeconds = () => this.Config.luauTimeOut + 80,
                },
                new FestivalSpec
                {
                    Name = "Dance of the Moonlight Jellies",
                    IsToday = () => currentDate == danceOfJellies,
                    ResetCutoff = 2400,
                    HasMainEvent = true,
                    CountdownSeconds = () => this.Config.jellyDanceCountDownConfig,
                    AnnounceText = "The Dance of the Moonlight Jellies will begin in {0:0.#} minutes.",
                    TimeoutStart = FestivalTimeoutStart.AfterMainEvent,
                    TimeoutSeconds = () => this.Config.danceOfJelliesTimeOut + 180,
                },
                new FestivalSpec
                {
                    Name = "Stardew Valley Fair",
                    IsToday = () => currentDate == stardewValleyFair,
                    ResetCutoff = 1510,
                    RestoreHudOnReset = true,
                    HasMainEvent = true,
                    CountdownSeconds = () => this.Config.grangeDisplayCountDownConfig,
                    AnnounceText = "The Grange Judging will begin in {0:0.#} minutes.",
                    TimeoutStart = FestivalTimeoutStart.OnEntry,
                    TimeoutSeconds = () => this.Config.fairTimeOut,
                },
                new FestivalSpec
                {
                    Name = "Spirit's Eve",
                    IsToday = () => currentDate == spiritsEve,
                    ResetCutoff = 2400,
                    RestoreHudOnReset = true,
                    HasMainEvent = false,
                    TimeoutStart = FestivalTimeoutStart.OnEntry,
                    TimeoutSeconds = () => this.Config.spiritsEveTimeOut,
                },
                new FestivalSpec
                {
                    Name = "Festival of Ice",
                    IsToday = () => currentDate == festivalOfIce,
                    ResetCutoff = 1410,
                    HasMainEvent = true,
                    CountdownSeconds = () => this.Config.iceFishingCountDownConfig,
                    AnnounceText = "The Ice Fishing Contest will begin in {0:0.#} minutes.",
                    TimeoutStart = FestivalTimeoutStart.AfterMainEvent,
                    TimeoutSeconds = () => this.Config.festivalOfIceTimeOut + 180,
                },
                new FestivalSpec
                {
                    Name = "Feast of the Winter Star",
                    IsToday = () => currentDate == feastOfWinterStar,
                    ResetCutoff = 1410,
                    HasMainEvent = false,
                    TimeoutStart = FestivalTimeoutStart.OnEntry,
                    TimeoutSeconds = () => this.Config.winterStarTimeOut,
                },
            };
        }

        private void ResetFestivalRunState()
        {
            this.activeFestival = null;
            this.festivalRunStartUtc = null;
            this.festivalAnnounced = false;
            this.festivalMainEventStarted = false;
            this.festivalTimeoutStartUtc = null;
            this.festivalTimeoutWarned = false;
            this.warpingToFestival = false;
            this.warpingToFestivalSinceUtc = null;
            this.startedFestivalEnd = false;
            this.eventCommandUsed = false;
        }

        private void ResetFestivalDayState()
        {
            this.ResetFestivalRunState();
            this.festivalMainEventStartedToday = false;
            this.festivalFinishedToday = false;
            this.festivalMorningAnnouncedToday = false;
            this.lastHandledFestivalCommand = null;
        }

        private bool IsNightFestivalToday() => currentDate == danceOfJellies || currentDate == spiritsEve;

        private bool IsFestivalToday() => this.festivalSpecs != null && this.festivalSpecs.Any(s => s.IsToday());

        private int CountOnlineOthers()
        {
            if (Game1.player == null)
                return 0;
            if (this.cachedMultiplayer == null)
            {
                this.cachedMultiplayer = this.Helper.Reflection.GetField<Multiplayer>(typeof(Game1), "multiplayer", required: false)?.GetValue();
            }
            long selfId = Game1.player.UniqueMultiplayerID;
            return Game1.getOnlineFarmers().Count(f =>
                f != null
                && f.UniqueMultiplayerID != selfId
                && !(this.cachedMultiplayer?.isDisconnecting(f) == true));
        }

        private static bool CheckOthersReady(string readyCheck)
        {
            int numberReady = Game1.netReady.GetNumberReady(readyCheck);
            if (numberReady <= 0)
                return false;
            if (!Game1.netReady.IsReady(readyCheck))
                return numberReady >= Game1.netReady.GetNumberRequired(readyCheck) - 1;
            return false;
        }

        private void AddIridiumStarfruitToSoup()
        {
            if (Game1.CurrentEvent == null)
                return;
            try
            {
                var item = new SObject("268", 1, false, -1, 3);
                this.Helper.Reflection.GetMethod(Game1.CurrentEvent, "addItemToLuauSoup").Invoke(item, Game1.player);
            }
            catch (Exception ex)
            {
                this.Monitor.Log("[ALOS] Adding starfruit to Luau soup failed: " + ex.Message, LogLevel.Warn);
            }
        }

        private NPC GetFestivalHost(Event ev)
        {
            if (ev == null)
                return null;
            NPC host = null;
            try
            {
                host = this.Helper.Reflection.GetField<NPC>(ev, "festivalHost", required: false)?.GetValue();
            }
            catch
            {
            }
            return host ?? ev.getActorByName("Lewis");
        }

        private void BeginActiveFestival()
        {
            // Clear transient run latches, but NEVER clear festivalMainEventStartedToday here:
            // Event.changeLocation("Beach") can briefly clear CurrentEvent mid-cutscene.
            this.festivalTimeoutStartUtc = null;
            this.festivalTimeoutWarned = false;
            this.warpingToFestival = false;
            this.warpingToFestivalSinceUtc = null;
            this.startedFestivalEnd = false;
            this.festivalRunStartUtc = null;
            this.festivalAnnounced = false;
            this.festivalMainEventStarted = false;
            this.eventCommandUsed = false;
            this.activeFestival = this.festivalSpecs?.FirstOrDefault(s => s.IsToday());
            if (this.activeFestival != null)
            {
                this.Monitor.Log($"[ALOS] Active festival started: {this.activeFestival.Name} on {currentDate} (mainEventStartedToday={this.festivalMainEventStartedToday}).", LogLevel.Info);
            }
        }

        private void UpdateFestivalStatus()
        {
            if (this.activeFestival == null)
                return;
            if (Game1.CurrentEvent?.isFestival == true)
                return;

            if (currentTime >= this.activeFestival.ResetCutoff)
            {
                bool restoreHud = this.activeFestival.RestoreHudOnReset;
                string name = this.activeFestival.Name;
                this.ResetFestivalRunState();
                this.festivalFinishedToday = true;
                if (restoreHud)
                    Game1.displayHUD = true;
                else
                    Game1.displayHUD = true;
                if (Game1.IsMasterGame && (Game1.server == null || !Game1.options.enableServer))
                {
                    Game1.options.setServerMode("online");
                }
                this.Monitor.Log($"[ALOS] Festival window complete ({name}) on {currentDate} at {currentTime}.", LogLevel.Info);
            }
        }

        private void HandleFestivalStart()
        {
            if (!this.Config.festivalsOn || this.festivalFinishedToday || this.startedFestivalEnd)
                return;

            if (this.warpingToFestival && this.warpingToFestivalSinceUtc.HasValue
                && (DateTime.UtcNow - this.warpingToFestivalSinceUtc.Value).TotalSeconds > 15)
            {
                this.warpingToFestival = false;
                this.warpingToFestivalSinceUtc = null;
                this.Monitor.Log("[ALOS] Reset stale warpingToFestival flag after 15s.", LogLevel.Warn);
            }

            if ((this.CountOnlineOthers() == 0 && !this.debug) || Game1.CurrentEvent?.isFestival == true || this.warpingToFestival)
                return;

            if (Game1.whereIsTodaysFest != null && CheckOthersReady("festivalStart"))
            {
                string venue = Game1.whereIsTodaysFest;
                this.Monitor.Log($"[ALOS] Other players ready for festival ({venue}); warping host to festival.", LogLevel.Info);
                this.warpingToFestival = true;
                this.warpingToFestivalSinceUtc = DateTime.UtcNow;

                if (Game1.activeClickableMenu is ReadyCheckDialog)
                {
                    Game1.exitActiveMenu();
                }

                Game1.netReady.SetLocalReady("festivalStart", true);

                var locationRequest = Game1.getLocationRequest(venue);
                locationRequest.OnWarp += delegate
                {
                    this.warpingToFestival = false;
                    this.warpingToFestivalSinceUtc = null;
                    this.BeginActiveFestival();
                };

                int x = -1;
                int y = -1;
                Utility.getDefaultWarpLocation(venue, ref x, ref y);
                Game1.warpFarmer(locationRequest, x, y, 2);
            }
        }

        private void HandleFestivalEvents()
        {
            if (!this.Config.festivalsOn || Game1.CurrentEvent?.isFestival != true)
                return;

            if (this.activeFestival == null)
            {
                this.BeginActiveFestival();
            }
            if (this.activeFestival == null)
                return;

            var spec = this.activeFestival;
            if (!spec.HasMainEvent)
            {
                this.RunFestivalTimeout(spec, warnTwoMinutes: true);
                return;
            }

            if (this.eventCommandUsed)
            {
                this.festivalRunStartUtc = DateTime.UtcNow.AddSeconds(-Math.Max(0, spec.CountdownSeconds()));
                if (!this.festivalAnnounced)
                {
                    spec.OnAnnounce?.Invoke();
                    this.festivalAnnounced = true;
                }
                this.eventCommandUsed = false;
            }

            if (!this.festivalRunStartUtc.HasValue)
            {
                this.festivalRunStartUtc = DateTime.UtcNow;
            }

            double elapsed = (DateTime.UtcNow - this.festivalRunStartUtc.Value).TotalSeconds;
            double countdownSeconds = Math.Max(0, spec.CountdownSeconds());

            if (spec.TimeoutStart == FestivalTimeoutStart.OnEntry)
            {
                this.RunFestivalTimeout(spec, warnTwoMinutes: true);
            }

            if (!this.festivalAnnounced)
            {
                float countdownMinutes = spec.CountdownSeconds() / 60f;
                if (!string.IsNullOrEmpty(spec.AnnounceText))
                    this.SendChatMessage(string.Format(spec.AnnounceText, countdownMinutes));
                this.SendChatMessage("Type !event to start now");
                spec.OnAnnounce?.Invoke();
                this.festivalAnnounced = true;
            }

            if (elapsed >= countdownSeconds)
            {
                if (!this.festivalMainEventStarted && !this.festivalMainEventStartedToday)
                {
                    Event ev = Game1.CurrentEvent;
                    if (ev != null && ev.isFestival && !ev.eventSwitched && ev.playerControlSequence)
                    {
                        NPC host = this.GetFestivalHost(ev);
                        this.festivalMainEventStarted = true;
                        this.festivalMainEventStartedToday = true;
                        if (host != null)
                        {
                            this.Monitor.Log($"[ALOS] Starting festival main event ({spec.Name}) on {currentDate} via '{host.Name}'.", LogLevel.Info);
                            ev.answerDialogueQuestion(host, "yes");
                        }
                        else
                        {
                            this.Monitor.Log($"[ALOS] Festival host NPC not found for {spec.Name} on {currentDate}; latching main event start to avoid retry loop.", LogLevel.Warn);
                        }
                    }
                    else if (ev != null && ev.eventSwitched)
                    {
                        this.festivalMainEventStarted = true;
                        this.festivalMainEventStartedToday = true;
                    }
                }

                if (spec.TimeoutStart == FestivalTimeoutStart.AfterMainEvent)
                {
                    this.RunFestivalTimeout(spec, warnTwoMinutes: false);
                }
            }
        }

        private void RunFestivalTimeout(FestivalSpec spec, bool warnTwoMinutes)
        {
            double timeoutSeconds = spec.TimeoutSeconds();
            if (timeoutSeconds <= 0)
                return;

            if (!this.festivalTimeoutStartUtc.HasValue)
            {
                this.festivalTimeoutStartUtc = DateTime.UtcNow;
            }

            double resetElapsed = (DateTime.UtcNow - this.festivalTimeoutStartUtc.Value).TotalSeconds;
            if (warnTwoMinutes && timeoutSeconds > 120 && !this.festivalTimeoutWarned && resetElapsed >= timeoutSeconds - 120)
            {
                this.SendChatMessage("2 minutes to the exit or everyone will be sent home.");
                this.festivalTimeoutWarned = true;
            }

            if (resetElapsed >= timeoutSeconds && !this.startedFestivalEnd)
            {
                this.EndFestival($"Festival timeout reached ({timeoutSeconds:0}s) for {spec.Name} on {currentDate}; ending festival.", force: true);
            }
        }

        private void HandleFestivalLeave()
        {
            if (Game1.CurrentEvent?.isFestival != true || this.startedFestivalEnd)
                return;

            if (Game1.activeClickableMenu != null)
                return;

            if (this.CountOnlineOthers() == 0 && !this.debug)
            {
                this.EndFestival("No players remaining at festival, ending gracefully.", force: false);
            }
            else if (CheckOthersReady("festivalEnd"))
            {
                this.EndFestival("Other players ready to leave festival, triggering end dialogue.", force: false);
            }
        }

        private void EndFestival(string reason, bool force)
        {
            this.Monitor.Log("[ALOS] " + reason, LogLevel.Info);
            if (force)
            {
                Game1.CurrentEvent?.forceEndFestival(Game1.player);
            }
            else
            {
                Game1.CurrentEvent?.TryStartEndFestivalDialogue(Game1.player);
            }
            this.startedFestivalEnd = true;
        }

        /// <summary>Raised after the player loads a save slot and the world is initialised.</summary>
        /// <param name="sender">The event sender.</param>
        /// <param name="e">The event data.</param>
        private void OnSaveLoaded(object sender, SaveLoadedEventArgs e)
        {
            RefreshDates();
            ResetFestivalDayState();
            timeOutTicksForReset = 0;
            shippingMenuTimeoutTicks = 0;
            shippingMenuActive = false;

            // turns on server after the game loads
            if (Game1.IsServer)
            {
                //store levels, set in game levels to max
                var data = this.Helper.Data.ReadJsonFile<ModData>($"data/{Constants.SaveFolderName}.json") ?? new ModData();
                data.FarmingLevel = Game1.player.FarmingLevel;
                data.MiningLevel = Game1.player.MiningLevel;
                data.ForagingLevel = Game1.player.ForagingLevel;
                data.FishingLevel = Game1.player.FishingLevel;
                data.CombatLevel = Game1.player.CombatLevel;
                this.Helper.Data.WriteJsonFile($"data/{Constants.SaveFolderName}.json", data);
                Game1.player.farmingLevel.Value = 10;
                Game1.player.miningLevel.Value = 10;
                Game1.player.foragingLevel.Value = 10;
                Game1.player.fishingLevel.Value = 10;
                Game1.player.combatLevel.Value = 10;
                ////////////////////////////////////////
                IsAutomating = true;
                Game1.chatBox.addInfoMessage("The host is in automatic mode!");
                this.Monitor.Log("Auto Mode On!", LogLevel.Info);
            }

            if (this.Config.minCabins > 0)
                this.EnsureMinCabins(this.Config.minCabins);
        }

        private static int CountCabins(Farm farm) =>
            farm.buildings.Count(b => b.GetIndoors() is Cabin || b.isCabin);

        private void HandleEnsureCabins(string command, string[] args)
        {
            if (!Context.IsWorldReady)
            {
                this.Monitor.Log("请先载入农场。", LogLevel.Warn);
                return;
            }

            if (args.Length == 0)
                this.Monitor.Log($"[ALOS] 当前联机小屋：{CountCabins(Game1.getFarm())} 间", LogLevel.Info);
            else if (args.Length != 1 || !int.TryParse(args[0], out int target))
                this.Monitor.Log("用法：alos.ensure_cabins [0-7]", LogLevel.Warn);
            else if (!Context.IsMainPlayer)
                this.Monitor.Log("只有房主可以补齐小屋。", LogLevel.Warn);
            else
                this.EnsureMinCabins(target);
        }

        private void EnsureMinCabins(int target)
        {
            if (!Context.IsMainPlayer)
                return;

            target = Math.Clamp(target, 0, 7);
            Farm farm = Game1.getFarm();
            int existing = CountCabins(farm);
            if (existing >= target)
            {
                this.Monitor.Log($"[ALOS] 已有 {existing} 间联机小屋（目标 {target}），无需补齐。", LogLevel.Trace);
                return;
            }

            var entry = farm.GetMainFarmHouseEntry();
            int cabinW = 5, cabinH = 3;
            if (Game1.buildingData != null && Game1.buildingData.TryGetValue("Cabin", out var cabinData))
            {
                cabinW = cabinData.Size.X;
                cabinH = cabinData.Size.Y;
            }
            int mapW = farm.Map?.Layers?.FirstOrDefault()?.LayerWidth ?? 80;
            int mapH = farm.Map?.Layers?.FirstOrDefault()?.LayerHeight ?? 65;
            int minY = Math.Max(12, entry.Y + 4);
            int minX = 10;
            int width = Math.Max(0, (mapW - cabinW - 6) - minX + 1);
            int height = Math.Max(0, (mapH - cabinH - 8) - minY + 1);
            var sites = (from x in Enumerable.Range(minX, width)
                         from y in Enumerable.Range(minY, height)
                         orderby Math.Abs(x + cabinW / 2 - entry.X) + Math.Abs(y - (entry.Y + 5))
                         select new Point(x, y)).ToArray();

            string firstFailReason = null;
            int current = existing;
            for (int pass = 0; pass < 2 && current < target; pass++)
            {
                foreach (Point site in sites)
                {
                    if (!TryBuildCabin(farm, site, cabinW, cabinH, clearDebris: pass == 1, out string failReason))
                    {
                        if (firstFailReason == null && failReason != null)
                            firstFailReason = $"pass={pass} site=({site.X},{site.Y}): {failReason}";
                        continue;
                    }
                    current++;
                    if (current >= target)
                        break;
                }
            }

            if (current < target && firstFailReason != null)
                this.Monitor.Log($"[ALOS] 自动补齐联机小屋未达标（firstFail={firstFailReason}）", LogLevel.Warn);

            this.Monitor.Log($"[ALOS] 已自动补齐联机小屋：{existing} -> {current} 间（目标 {target}，可用联机槽位 {Game1.getAllFarmhands().Count()}）",
                current >= target ? LogLevel.Info : LogLevel.Warn);
        }

        private static bool TryBuildCabin(Farm farm, Point site, int cabinW, int cabinH, bool clearDebris, out string failReason)
        {
            failReason = null;
            // 四周留一格，尤其不能挡住已有建筑的门。
            var buffer = new Rectangle(site.X - 1, site.Y - 1, cabinW + 2, cabinH + 2);
            if (farm.buildings.Any(b => buffer.Intersects(new Rectangle(
                b.tileX.Value, b.tileY.Value, b.tilesWide.Value, b.tilesHigh.Value))))
                return false;

            // 避开大圆木/树桩/巨石等 resourceClumps 与灌木丛 largeTerrainFeatures。
            var footprintWithDoorPx = new Rectangle(site.X * 64, site.Y * 64, cabinW * 64, (cabinH + 1) * 64);
            if (farm.resourceClumps.Any(rc => rc.getBoundingBox().Intersects(footprintWithDoorPx)))
                return false;
            if (farm.largeTerrainFeatures.Any(ltf => ltf.getBoundingBox().Intersects(footprintWithDoorPx)))
                return false;

            var objects = new Dictionary<Vector2, SObject>();
            var terrain = new Dictionary<Vector2, TerrainFeature>();
            // 严格预检整个地基 (cabinW x cabinH) 和门前一排：必须可通行、非水、地图属性允许建造。
            for (int x = site.X; x < site.X + cabinW; x++)
            {
                for (int y = site.Y; y < site.Y + cabinH + 1; y++)
                {
                    var tile = new Vector2(x, y);
                    if (!farm.isTileOnMap(x, y) || farm.isWaterTile(x, y))
                        return false;
                    if (!farm.isTilePassable(new xTile.Dimensions.Location(x, y), Game1.viewport))
                        return false;
                    if (y < site.Y + cabinH)
                    {
                        string bldProp = farm.doesTileHaveProperty(x, y, "Buildable", "Back");
                        string digProp = farm.doesTileHaveProperty(x, y, "Diggable", "Back");
                        if (string.Equals(bldProp, "F", StringComparison.OrdinalIgnoreCase)
                            || string.Equals(bldProp, "false", StringComparison.OrdinalIgnoreCase))
                            return false;
                        if (string.IsNullOrEmpty(bldProp) && string.IsNullOrEmpty(digProp))
                            return false;
                    }
                    if (farm.objects.TryGetValue(tile, out var obj))
                    {
                        if (!clearDebris || !(obj.IsWeeds() || obj.IsBreakableStone() || obj.IsTwig()))
                            return false;
                        objects.Add(tile, obj);
                    }
                    if (farm.terrainFeatures.TryGetValue(tile, out var feature))
                    {
                        if (!clearDebris || feature is FruitTree || feature is HoeDirt)
                            return false;
                        terrain.Add(tile, feature);
                    }
                }
            }

            if (clearDebris && objects.Count == 0 && terrain.Count == 0)
                return false;

            bool built = false;
            try
            {
                foreach (var tile in objects.Keys)
                    farm.objects.Remove(tile);
                foreach (var tile in terrain.Keys)
                    farm.terrainFeatures.Remove(tile);

                // SDV 1.6：上方已严格校验无建筑/无巨石/无灌木/无水/可通行/可建造属性，调用原生 buildStructure 并跳过其受农场状态影响的安全检查。
                built = farm.buildStructure("Cabin", new Vector2(site.X, site.Y), Game1.player,
                    out Building constructed, magicalConstruction: false, skipSafetyChecks: true);
                if (built)
                {
                    constructed.daysOfConstructionLeft.Value = 0;
                    constructed.FinishConstruction(onGameStart: true);
                }
                else
                {
                    failReason = $"buildStructure(skipSafetyChecks=true) returned false (buildings={farm.buildings.Count})";
                }
                return built;
            }
            catch (Exception ex)
            {
                failReason = ex.GetType().Name + ": " + ex.Message;
                return false;
            }
            finally
            {
                if (!built)
                {
                    foreach (var pair in objects)
                        farm.objects[pair.Key] = pair.Value;
                    foreach (var pair in terrain)
                        farm.terrainFeatures[pair.Key] = pair.Value;
                }
            }
        }

        /// <summary>Raised after the game begins a new day.</summary>
        private void OnDayStarted(object sender, DayStartedEventArgs e)
        {
            RefreshDates();
            ResetFestivalDayState();
            timeOutTicksForReset = 0;
            shippingMenuTimeoutTicks = 0;
            shippingMenuActive = false;
            if (IsAutomating && Game1.IsMasterGame && (Game1.server == null || !Game1.options.enableServer))
            {
                Game1.options.setServerMode("online");
            }
        }

        //debug for running with no one online
        private void DebugToggle(string command, string[] args)
        {
            if (Context.IsWorldReady)
            {
                this.debug = !debug;
                this.Monitor.Log($"Server Debug {(debug ? "On" : "Off")}", LogLevel.Info);
            }
        }

        //draw textbox rules
        public static void DrawTextBox(int x, int y, SpriteFont font, string message, int align = 0, float colorIntensity = 1f)
        {
            SpriteBatch spriteBatch = Game1.spriteBatch;
            int width = (int)font.MeasureString(message).X + 32;
            int num = (int)font.MeasureString(message).Y + 21;
            switch (align)
            {
                case 0:
                    IClickableMenu.drawTextureBox(spriteBatch, Game1.menuTexture, new Rectangle(0, 256, 60, 60), x, y, width, num + 4, Color.White * colorIntensity);
                    Utility.drawTextWithShadow(spriteBatch, message, font, new Vector2(x + 16, y + 16), Game1.textColor);
                    break;
                case 1:
                    IClickableMenu.drawTextureBox(spriteBatch, Game1.menuTexture, new Rectangle(0, 256, 60, 60), x - width / 2, y, width, num + 4, Color.White * colorIntensity);
                    Utility.drawTextWithShadow(spriteBatch, message, font, new Vector2(x + 16 - width / 2, y + 16), Game1.textColor);
                    break;
                case 2:
                    IClickableMenu.drawTextureBox(spriteBatch, Game1.menuTexture, new Rectangle(0, 256, 60, 60), x - width, y, width, num + 4, Color.White * colorIntensity);
                    Utility.drawTextWithShadow(spriteBatch, message, font, new Vector2(x + 16 - width, y + 16), Game1.textColor);
                    break;
            }
        }

        /// <summary>Raised after the game draws to the sprite patch in a draw tick, just before the final sprite batch is rendered to the screen.</summary>
        /// <param name="sender">The event sender.</param>
        /// <param name="e">The event data.</param>
        private void OnRendered(object sender, RenderedEventArgs e)
        {
            //draw a textbox in the top left corner saying Server On
            if (Game1.options.enableServer && IsAutomating)
            {
                int connections = Game1.server.connectionsCount;
                DrawTextBox(5, 100, Game1.dialogueFont, "Auto Mode On");
                DrawTextBox(5, 180, Game1.dialogueFont, $"Press {this.Config.serverHotKey} On/Off");
                float profitMargin = this.Config.profitmargin;
                DrawTextBox(5, 260, Game1.dialogueFont, $"Profit Margin: {profitMargin}%");
                DrawTextBox(5, 340, Game1.dialogueFont, $"{connections} Players Online");
                if (this.lastInviteCode != null)
                    DrawTextBox(5, 420, Game1.dialogueFont, $"Invite Code: {this.lastInviteCode}");
                if (this.isIdlePowerSave)
                    DrawTextBox(5, 500, Game1.dialogueFont, "Idle PowerSave");
            }
        }

        // When the shipping menu is shown, let's skip it
        //TODO: This code never gets hit
        private void OnMenuChanged(object sender, MenuChangedEventArgs e)
        {
            if (IsAutomating)
            {
                if (e.NewMenu is ShippingMenu)
                {
                    shippingMenuActive = true;
                    this.Monitor.Log("Skipping shipping menu");
                    this.Helper.Reflection.GetMethod(Game1.activeClickableMenu, "okClicked").Invoke();
                }
            }
        }

        /// <summary>Raised before the game begins writes data to the save file (except the initial save creation).</summary>
        /// <param name="sender">The event sender.</param>
        /// <param name="e">The event data.</param>
        private void OnSaving(object sender, SavingEventArgs e)
        {
            // shipping menu "OK" click through code
            if (IsAutomating)
            {
                this.Monitor.Log("This is the Shipping Menu");
                shippingMenuActive = true;
                if (Game1.activeClickableMenu is ShippingMenu)
                    this.Helper.Reflection.GetMethod(Game1.activeClickableMenu, "okClicked").Invoke();
            }
        }

        // toggles auto mode on/off with console command "server"
        private void ToggleAutoMode(string command, string[] args)
        {
            if (Context.IsWorldReady)
            {
                if (!IsAutomating)
                {
                    Helper.ReadConfig<ModConfig>();
                    IsAutomating = true;


                    this.Monitor.Log("Auto mode on!", LogLevel.Info);
                    Game1.chatBox.addInfoMessage("The host is in automatic mode!");

                    Game1.displayHUD = true;
                    Game1.addHUDMessage(new HUDMessage("Auto Mode On!"));

                    Game1.options.pauseWhenOutOfFocus = false;

                    // store levels, set in game levels to max
                    var data = this.Helper.Data.ReadJsonFile<ModData>($"data/{Constants.SaveFolderName}.json") ?? new ModData();
                    data.FarmingLevel = Game1.player.FarmingLevel;
                    data.MiningLevel = Game1.player.MiningLevel;
                    data.ForagingLevel = Game1.player.ForagingLevel;
                    data.FishingLevel = Game1.player.FishingLevel;
                    data.CombatLevel = Game1.player.CombatLevel;
                    this.Helper.Data.WriteJsonFile($"data/{Constants.SaveFolderName}.json", data);
                    Game1.player.farmingLevel.Value = 10;
                    Game1.player.miningLevel.Value = 10;
                    Game1.player.foragingLevel.Value = 10;
                    Game1.player.fishingLevel.Value = 10;
                    Game1.player.combatLevel.Value = 10;
                    ///////////////////////////////////////////

                }
                else
                {
                    IsAutomating = false;
                    this.Monitor.Log("Auto mode off!", LogLevel.Info);

                    Game1.chatBox.addInfoMessage("The host has returned!");

                    Game1.displayHUD = true;
                    Game1.addHUDMessage(new HUDMessage("Auto Mode Off!"));

                    //set player levels to stored levels
                    var data = this.Helper.Data.ReadJsonFile<ModData>($"data/{Constants.SaveFolderName}.json") ?? new ModData();
                    Game1.player.farmingLevel.Value = data.FarmingLevel;
                    Game1.player.miningLevel.Value = data.MiningLevel;
                    Game1.player.foragingLevel.Value = data.ForagingLevel;
                    Game1.player.fishingLevel.Value = data.FishingLevel;
                    Game1.player.combatLevel.Value = data.CombatLevel;
                    //////////////////////////////////////
                }
            }
        }

        /// <summary>Raised after the player presses a button on the keyboard, controller, or mouse.</summary>
        /// <param name="sender">The event sender.</param>
        /// <param name="e">The event data.</param>
        private void OnButtonPressed(object sender, ButtonPressedEventArgs e)
        {
            //toggles server on/off with configurable hotkey
            if (Context.IsWorldReady)
            {
                if (e.Button == this.Config.serverHotKey)
                {
                    if (!IsAutomating)
                    {
                        Helper.ReadConfig<ModConfig>();
                        IsAutomating = true;
                        this.Monitor.Log("Auto mode on!", LogLevel.Info);
                        Game1.chatBox.addInfoMessage("The host is in automatic mode!");

                        Game1.displayHUD = true;
                        Game1.addHUDMessage(new HUDMessage("Auto Mode On!"));

                        Game1.options.pauseWhenOutOfFocus = false;
                        // store levels, set in game levels to max
                        var data = this.Helper.Data.ReadJsonFile<ModData>($"data/{Constants.SaveFolderName}.json") ?? new ModData();
                        data.FarmingLevel = Game1.player.FarmingLevel;
                        data.MiningLevel = Game1.player.MiningLevel;
                        data.ForagingLevel = Game1.player.ForagingLevel;
                        data.FishingLevel = Game1.player.FishingLevel;
                        data.CombatLevel = Game1.player.CombatLevel;
                        this.Helper.Data.WriteJsonFile($"data/{Constants.SaveFolderName}.json", data);
                        Game1.player.farmingLevel.Value = 10;
                        Game1.player.miningLevel.Value = 10;
                        Game1.player.foragingLevel.Value = 10;
                        Game1.player.fishingLevel.Value = 10;
                        Game1.player.combatLevel.Value = 10;
                        ///////////////////////////////////////////
                    }
                    else
                    {
                        IsAutomating = false;
                        this.Monitor.Log("Auto mode off!", LogLevel.Info);

                        Game1.chatBox.addInfoMessage("The host has returned!");

                        Game1.displayHUD = true;
                        Game1.addHUDMessage(new HUDMessage("Auto Mode Off!"));
                        //set player levels to stored levels
                        var data = this.Helper.Data.ReadJsonFile<ModData>($"data/{Constants.SaveFolderName}.json") ?? new ModData();
                        Game1.player.farmingLevel.Value = data.FarmingLevel;
                        Game1.player.miningLevel.Value = data.MiningLevel;
                        Game1.player.foragingLevel.Value = data.ForagingLevel;
                        Game1.player.fishingLevel.Value = data.FishingLevel;
                        Game1.player.combatLevel.Value = data.CombatLevel;
                        //////////////////////////////////////

                    }
                    //warp farmer on button press
                    if (Game1.player.currentLocation is FarmHouse)
                    {
                        Game1.warpFarmer("Farm", this.Config.warpCoordForFarm.X, this.Config.warpCoordForFarm.Y, false);
                    }
                    else
                    {
                        GetBedCoordinates();
                        Game1.warpFarmer("Farmhouse", bedX, bedY, false);
                    }
                }
            }
        }


        /// <summary>Raised once per second after the game state is updated.</summary>
        /// <param name="sender">The event sender.</param>
        /// <param name="e">The event data.</param>
        private void OnOneSecondUpdateTicked(object sender, OneSecondUpdateTickedEventArgs e)
        {
            // pause if no players present
            if (this.IsAutomating)
            {
                this.PauseIfNobodyPresent();
            }
            else
            {
                Game1.netWorldState.Value.IsPaused = false;
            }

            // toggle pause if requested
            if (this.IsAutomating && this.Config.clientsCanPause)
            {
                List<ChatMessage> messages = this.Helper.Reflection.GetField<List<ChatMessage>>(Game1.chatBox, "messages").GetValue();
                if (messages.Count > 0)
                {
                    var messagetoconvert = messages[messages.Count - 1].message;
                    string actualmessage = ChatMessage.makeMessagePlaintext(messagetoconvert, true);
                    string[] chatFragments = actualmessage.Split(' ');
                    string lastFragment = chatFragments.Length > 1 ? chatFragments[1] : actualmessage;

                    if (lastFragment != null && lastFragment == "!pause")
                    {
                        Game1.netWorldState.Value.IsPaused = true;
                        clientPaused = true;
                        this.SendChatMessage("Game Paused");
                    }
                    if (lastFragment != null && lastFragment == "!unpause")
                    {
                        Game1.netWorldState.Value.IsPaused = false;
                        clientPaused = false;
                        this.SendChatMessage("Game UnPaused");
                    }
                }
            }

            // update invite code
            if (Game1.options.enableServer && Game1.server != null)
            {
                string inviteCode = Game1.server.getInviteCode();
                if (inviteCode != this.lastInviteCode)
                {
                    // copy to clipboard
                    if (this.Config.copyInviteCodeToClipboard)
                        DesktopClipboard.SetText($"Invite Code: {Game1.server.getInviteCode()}");

                    // write to file
                    try
                    {
                        File.WriteAllText(Path.Combine(this.Helper.DirectoryPath, "InviteCode.txt"), inviteCode);
                    }
                    catch (Exception b)
                    {
                        Console.WriteLine("Exception: " + b.Message);
                    }

                    // remember code
                    this.lastInviteCode = inviteCode;
                }
            }

            // write number of players online to .txt
            if (Game1.options.enableServer && Game1.server != null)
            {
                if (connectionsCount != Game1.server.connectionsCount)
                {
                    connectionsCount = Game1.server.connectionsCount;

                    try
                    {
                        File.WriteAllText(Path.Combine(this.Helper.DirectoryPath, "ConnectionsCount.txt"), connectionsCount.ToString());
                    }
                    catch (Exception b)
                    {
                        Console.WriteLine("Exception: " + b.Message);
                    }
                }
            }

            //left click menu spammer and event skipper to get through random events happening
            //also moves player around, this seems to free host from random bugs sometimes
            if (IsAutomating)
            {
                bool inFestivalNow = Game1.CurrentEvent is { isFestival: true };
                if (Game1.activeClickableMenu is DialogueBox db && !(inFestivalNow && db.isQuestion))
                {
                    db.receiveLeftClick(10, 10);
                }
                if (Game1.CurrentEvent != null && Game1.CurrentEvent.skippable && !Game1.CurrentEvent.isFestival && !Game1.CurrentEvent.isWedding)
                {
                    skipTicks += 1; // If we spam skipEvent() it gets stuck.

                    if (skipTicks >= 3)
                    {
                        Game1.CurrentEvent.skipEvent();
                        skipTicks = 0;
                    }
                }
                else
                {
                    skipTicks = 0;
                }
            }

            // disable friendship decay
            if (IsAutomating)
            {
                if (this.PreviousFriendships.Any())
                {
                    foreach (string key in Game1.player.friendshipData.Keys)
                    {
                        Friendship friendship = Game1.player.friendshipData[key];
                        if (this.PreviousFriendships.TryGetValue(key, out int oldPoints) && oldPoints > friendship.Points)
                            friendship.Points = oldPoints;
                    }
                }

                this.PreviousFriendships.Clear();
                foreach (var pair in Game1.player.friendshipData.FieldDict)
                    this.PreviousFriendships[pair.Key] = pair.Value.Value.Points;
            }

            // Skip level up menu
            // 注意：选职业（profession chooser）的界面不能直接跳掉——跳掉等于这个职业永远没选，
            // 存档里 professions 会缺项，另一侧 AI（choose_profession）也会报“现在没有职业选择界面”。
            // 这里给 AI 20 秒去选；超时没人选才兜底选右边，避免玩家自己玩时卡在这一屏。
            if (IsAutomating && Game1.activeClickableMenu is LevelUpMenu lvlUp)
            {
                if (lvlUp.isProfessionChooser)
                {
                    professionChooserTicks += 1;
                    if (professionChooserTicks >= 1200)
                    {
                        professionChooserTicks = 0;
                        try
                        {
                            var choices = this.Helper.Reflection.GetField<List<int>>(lvlUp, "professionsToChoose").GetValue();
                            int pick = choices != null && choices.Count >= 2 ? choices[1]
                                     : choices != null && choices.Count == 1 ? choices[0] : -1;
                            if (pick >= 0)
                            {
                                Game1.player.professions.Add(pick);
                                lvlUp.getImmediateProfessionPerk(pick);
                                this.Monitor.Log($"[ALOS] 20 秒没人选职业，兜底选了「{LevelUpMenu.getProfessionTitleFromNumber(pick)}」", LogLevel.Warn);
                            }
                            lvlUp.isActive = false;
                            lvlUp.informationUp = false;
                            lvlUp.isProfessionChooser = false;
                            lvlUp.RemoveLevelFromLevelList();
                        }
                        catch (Exception ex)
                        {
                            this.Monitor.Log("[ALOS] 兜底选职业失败：" + ex.Message, LogLevel.Error);
                        }
                    }

                    return;
                }

                professionChooserTicks = 0;
                // Taken from LevelUpMenu.cs:504
                this.Monitor.Log("Skipping level up menu");
                lvlUp.isActive = false;
                lvlUp.informationUp = false;
                lvlUp.isProfessionChooser = false;
                lvlUp.RemoveLevelFromLevelList();
            }
        }

        //Pause game if no clients Code
        private void PauseIfNobodyPresent()
        {
            gameTicks += 1;

            if (gameTicks >= 3)
            {
                this.numPlayers = this.CountOnlineOthers();

                if (numPlayers >= 1 || debug)
                {
                    if (clientPaused)
                    {
                        Game1.netWorldState.Value.IsPaused = true;
                    }
                    else
                    {
                        Game1.netWorldState.Value.IsPaused = false;
                    }

                }
                else if (numPlayers <= 0 && Game1.CurrentEvent?.isFestival != true && !this.warpingToFestival && Game1.timeOfDay >= 610 && Game1.timeOfDay <= 2500)
                {
                    Game1.netWorldState.Value.IsPaused = true;
                }

                gameTicks = 0;
            }


            //handles client commands for sleep, go to festival, start festival event.
            if (Context.IsWorldReady && IsAutomating)
            {
                List<ChatMessage> messages = this.Helper.Reflection.GetField<List<ChatMessage>>(Game1.chatBox, "messages").GetValue();
                if (messages.Count > 0)
                {
                    var messagetoconvert = messages[messages.Count - 1].message;
                    string actualmessage = ChatMessage.makeMessagePlaintext(messagetoconvert, true);
                    string[] chatFragments = actualmessage.Split(' ');
                    string lastFragment = chatFragments.Length > 1 ? chatFragments[1] : actualmessage;

                    if (lastFragment != null && (lastFragment == "!sleep" || lastFragment == "!festival" || lastFragment == "!event" || lastFragment == "!leave" || lastFragment == "!unstick"))
                    {
                        if (actualmessage == this.lastHandledFestivalCommand)
                            return;
                        this.lastHandledFestivalCommand = actualmessage;

                        if (lastFragment == "!sleep")
                        {
                            if (currentTime >= this.Config.timeOfDayToSleep || this.Config.allowSleepBeforeTimeOfDayToSleep)
                            {
                                GoToBed();
                                this.SendChatMessage("Trying to go to bed.");
                            }
                            else
                            {
                                this.SendChatMessage("It's too early.");
                                this.SendChatMessage($"Try after {this.Config.timeOfDayToSleep}.");
                            }
                        }
                        if (lastFragment == "!festival")
                        {
                            if (!this.Config.festivalsOn)
                            {
                                this.SendChatMessage("Festivals are disabled.");
                            }
                            else if (this.festivalFinishedToday)
                            {
                                this.SendChatMessage("Festival already finished today.");
                            }
                            else
                            {
                                this.SendChatMessage("Walk to the festival entrance and I will join automatically!");
                            }
                        }
                        if (lastFragment == "!event")
                        {
                            if (Game1.CurrentEvent != null && Game1.CurrentEvent.isFestival)
                            {
                                if (this.activeFestival == null)
                                    this.BeginActiveFestival();
                                if (this.activeFestival == null || !this.activeFestival.HasMainEvent)
                                {
                                    this.SendChatMessage("This festival doesn't have a host-started event.");
                                }
                                else if (this.festivalMainEventStartedToday)
                                {
                                    this.SendChatMessage("Main event already started today.");
                                }
                                else
                                {
                                    this.eventCommandUsed = true;
                                }
                            }
                            else
                            {
                                this.SendChatMessage("I'm not at a Festival.");
                            }
                        }
                        if (lastFragment == "!leave")
                        {
                            if (Game1.CurrentEvent != null && Game1.CurrentEvent.isFestival)
                            {
                                this.SendChatMessage("Trying to leave Festival");
                                if (!this.startedFestivalEnd)
                                    this.EndFestival("Chat !leave received, ending festival gracefully.", force: false);
                            }
                            else
                            {
                                this.SendChatMessage("I'm not at a Festival.");
                            }
                        }
                        if (lastFragment == "!unstick")
                        {
                            if (Game1.player.currentLocation is FarmHouse)
                            {
                                this.SendChatMessage("Warping to Farm.");
                                Game1.warpFarmer("Farm", this.Config.warpCoordForFarm.X, this.Config.warpCoordForFarm.Y, false);
                            }
                            else
                            {
                                this.SendChatMessage("Warping inside house.");
                                GetBedCoordinates();
                                Game1.warpFarmer("Farmhouse", bedX, bedY, false);
                            }
                        }

                    }
                }
            }
        }

        private void HandlePowerSaveCommand(string command, string[] args)
        {
            string sub = args != null && args.Length > 0 ? args[0].Trim().ToLowerInvariant() : "status";
            if (sub == "off")
            {
                this.idlePowerSaveManualOff = true;
                this.idleConditionSinceUtc = null;
                if (this.isIdlePowerSave)
                    this.ExitIdlePowerSave("手动关闭");
                this.Monitor.Log("[ALOS] 空闲省电已手动关闭（alos.powersave off）", LogLevel.Info);
                return;
            }
            if (sub == "on")
            {
                this.idlePowerSaveManualOff = false;
                this.idleConditionSinceUtc = null;
                this.Monitor.Log("[ALOS] 空闲省电已启用（alos.powersave on）", LogLevel.Info);
                return;
            }

            var runner = GameRunner.instance;
            double elapsedMs = runner != null ? runner.TargetElapsedTime.TotalMilliseconds : -1;
            int conns = Game1.server != null ? Game1.server.connectionsCount : -1;
            int others = Game1.otherFarmers != null ? Game1.otherFarmers.Count : -1;
            bool paused = Game1.netWorldState?.Value?.IsPaused ?? false;
            this.Monitor.Log(
                $"[ALOS] powersave status: active={this.isIdlePowerSave}, config={this.Config.idlePowerSave}, manualOff={this.idlePowerSaveManualOff}, tickMs={elapsedMs:0.##}, connections={conns}, otherFarmers={others}, isPaused={paused}",
                LogLevel.Info);
        }

        private void HandleSleepModeCommand(string command, string[] args)
        {
            string sub = args != null && args.Length > 0 ? args[0].Trim().ToLowerInvariant() : "status";
            if (sub == "valley" || sub == "island" || sub == "nearest")
            {
                this.Config.sleepLocationMode = sub;
                this.Helper.WriteConfig(this.Config);
                this.Monitor.Log($"[ALOS] sleepLocationMode set to '{sub}'.", LogLevel.Info);
                return;
            }

            string current = (this.Config.sleepLocationMode ?? "nearest").Trim().ToLowerInvariant();
            if (sub != "status")
                this.Monitor.Log($"[ALOS] Unknown sleep_mode '{sub}'. Valid options: valley | island | nearest | status.", LogLevel.Warn);

            this.Monitor.Log($"[ALOS] sleep_mode status: current={current}", LogLevel.Info);
        }

        private void ExitIdlePowerSave(string reason)
        {
            this.isIdlePowerSave = false;
            this.idleDrawCounter = 0;
            var runner = GameRunner.instance;
            if (runner != null)
            {
                runner.TargetElapsedTime = this.normalTargetElapsedTime;
                runner.ResetElapsedTime();
            }
            this.Monitor.Log($"[ALOS] 退出空闲省电模式（{reason}），已恢复正常帧率", LogLevel.Info);
        }

        private void UpdateIdlePowerSave()
        {
            var runner = GameRunner.instance;
            if (runner == null)
                return;

            bool shouldIdle =
                this.Config.idlePowerSave
                && !this.idlePowerSaveManualOff
                && this.IsAutomating
                && !this.debug
                && Context.IsWorldReady
                && Game1.options.enableServer
                && Game1.server != null
                && Game1.server.connectionsCount == 0
                && Game1.otherFarmers.Count == 0
                && Game1.netWorldState?.Value?.IsPaused == true
                && Game1.activeClickableMenu == null
                && Game1.CurrentEvent == null
                && !Game1.eventUp
                && !Game1.fadeToBlack;

            if (!shouldIdle)
            {
                this.idleConditionSinceUtc = null;
                if (this.isIdlePowerSave)
                {
                    string reason =
                        !this.Config.idlePowerSave || this.idlePowerSaveManualOff ? "配置关闭"
                        : !this.IsAutomating ? "AutoMode关闭"
                        : (Game1.server != null && Game1.server.connectionsCount > 0) || Game1.otherFarmers.Count > 0 ? "有玩家连接"
                        : Game1.netWorldState?.Value?.IsPaused != true ? "世界解冻"
                        : Game1.activeClickableMenu != null ? "界面打开"
                        : "状态变化";
                    this.ExitIdlePowerSave(reason);
                }

                if (Context.IsWorldReady && Game1.otherFarmers.Count > 0 && !this.clientPaused && Game1.netWorldState?.Value != null)
                {
                    Game1.netWorldState.Value.IsPaused = false;
                }
                return;
            }

            if (this.idleConditionSinceUtc == null)
            {
                this.idleConditionSinceUtc = DateTime.UtcNow;
            }

            if ((DateTime.UtcNow - this.idleConditionSinceUtc.Value).TotalSeconds < Math.Max(0, this.Config.idlePowerSaveDelaySeconds))
            {
                return;
            }

            int tickMs = Math.Clamp(this.Config.idleTickMs, 17, 500);
            TimeSpan idleElapsed = TimeSpan.FromMilliseconds(tickMs);

            if (!this.isIdlePowerSave)
            {
                if (!this.hasSavedNormalElapsed && runner.TargetElapsedTime.TotalMilliseconds > 1 && runner.TargetElapsedTime.TotalMilliseconds < 25)
                {
                    this.normalTargetElapsedTime = runner.TargetElapsedTime;
                    this.hasSavedNormalElapsed = true;
                }
                this.isIdlePowerSave = true;
                this.idleDrawCounter = 0;
                runner.TargetElapsedTime = idleElapsed;
                runner.ResetElapsedTime();
                this.Monitor.Log($"[ALOS] 进入空闲省电模式（心跳 {tickMs}ms，每 {this.Config.idleDrawEveryTicks} 帧渲染 1 帧）", LogLevel.Info);
            }
            else if (runner.TargetElapsedTime != idleElapsed)
            {
                runner.TargetElapsedTime = idleElapsed;
            }

            this.idleDrawCounter++;
            int every = this.Config.idleDrawEveryTicks;
            if (every <= 0 || (this.idleDrawCounter % every) != 0)
            {
                runner.SuppressDraw();
            }
        }

        /// <summary>Raised after the game state is updated (≈60 times per second).</summary>
        /// <param name="sender">The event sender.</param>
        /// <param name="e">The event data.</param>
        private void OnUpdateTicked(object sender, UpdateTickedEventArgs e)
        {
            this.UpdateIdlePowerSave();

            // lock player chests
            if (this.Config.lockPlayerChests)
            {
                foreach (Farmer farmer in Game1.getOnlineFarmers())
                {
                    if (farmer.IsMainPlayer)
                        continue;

                    if (farmer.currentLocation is FarmHouse house && farmer != house.owner)
                    {
                        // lock offline player inventory
                        if (house is Cabin cabin)
                        {
                            NetMutex inventoryMutex = this.Helper.Reflection.GetField<NetMutex>(cabin, "inventoryMutex").GetValue();
                            inventoryMutex.RequestLock();
                        }

                        // lock fridge & chests
                        house.fridge.Value.mutex.RequestLock();
                        foreach (Chest chest in house.objects.Values.OfType<Chest>())
                            chest.mutex.RequestLock();
                    }
                }
            }

            // automate choices
            if (this.IsAutomating)
            {
                //petchoice
                if (!Game1.player.hasPet())
                {
                    this.Helper.Reflection.GetMethod(new Event(), "namePet").Invoke(this.Config.petname.Substring(0));
                }
                if (Game1.player.hasPet() && Game1.getCharacterFromName(Game1.player.getPetName()) is Pet pet)
                {
                    pet.Name = this.Config.petname.Substring(0);
                    pet.displayName = this.Config.petname.Substring(0);
                }

                //cave choice unlock
                if (!Game1.player.eventsSeen.Contains("65"))
                {
                    Game1.player.eventsSeen.Add("65");


                    if (this.Config.farmcavechoicemushrooms)
                    {
                        Game1.MasterPlayer.caveChoice.Value = 2;
                        (Game1.getLocationFromName("FarmCave") as FarmCave).setUpMushroomHouse();
                    }
                    else
                    {
                        Game1.MasterPlayer.caveChoice.Value = 1;
                    }
                }

                // community center unlock
                if (!Game1.player.eventsSeen.Contains("611439"))
                {

                    Game1.player.eventsSeen.Add("611439");
                    Game1.MasterPlayer.mailReceived.Add("ccDoorUnlock");
                }

                if (this.Config.upgradeHouse != 0 && Game1.player.HouseUpgradeLevel != this.Config.upgradeHouse)
                {
                    Game1.player.HouseUpgradeLevel = this.Config.upgradeHouse;
                }

                // just turns off auto mod if the game gets exited back to title screen
                IsAutomating &= !(Game1.activeClickableMenu is TitleMenu);

                if (Context.IsWorldReady && IsAutomating)
                {
                    this.HandleFestivalStart();
                    this.HandleFestivalLeave();
                    this.HandleFestivalEvents();
                }
            }
        }


        /// <summary>Raised after the in-game clock time changes.</summary>
        /// <param name="sender">The event sender.</param>
        /// <param name="e">The event data.</param>
        public void OnTimeChanged(object sender, TimeChangedEventArgs e)
        {
            // auto-sleep and Holiday code
            RefreshDates();
            if (IsAutomating)
            {
                this.UpdateFestivalStatus();
                gameClockTicks += 1;

                if (gameClockTicks >= 3)
                {
                    int onlineOthers = this.CountOnlineOthers();
                    if (this.Config.festivalsOn && this.IsFestivalToday() && !this.festivalMorningAnnouncedToday && currentTime >= 600 && currentTime <= 630 && (onlineOthers >= 1 || debug))
                    {
                        var todaySpec = this.festivalSpecs.FirstOrDefault(s => s.IsToday());
                        if (todaySpec != null)
                        {
                            this.SendChatMessage($"{todaySpec.Name} Today!");
                            string endStr = todaySpec.ResetCutoff >= 2400 ? "12:00 A.M." : todaySpec.ResetCutoff >= 1500 ? "3:00 P.M." : "2:00 P.M.";
                            this.SendChatMessage($"I will not be in bed until after {endStr}");
                            this.festivalMorningAnnouncedToday = true;
                        }
                    }

                    if (Game1.CurrentEvent?.isFestival != true && !this.warpingToFestival && (onlineOthers >= 1 || debug))
                    {
                        if (this.Config.festivalsOn && this.IsNightFestivalToday())
                        {
                            if (currentTime >= 2400)
                                GoToBed();
                        }
                        else if (currentTime >= this.Config.timeOfDayToSleep)
                        {
                            GoToBed();
                        }
                    }

                    gameClockTicks = 0;
                }
            }

            //handles various events that the host normally has to click through
            if (IsAutomating)
            {
                if (currentDate != granpasGhost && currentDate != eggFestival && currentDate != flowerDance && currentDate != luau && currentDate != danceOfJellies && currentDate != stardewValleyFair && currentDate != spiritsEve && currentDate != festivalOfIce && currentDate != feastOfWinterStar)
                {
                    if (currentTime == 620)
                    {
                        //check mail 10 a day
                        for (int i = 0; i < 10; i++)
                        {
                            this.Helper.Reflection.GetMethod(Game1.currentLocation, "mailbox").Invoke();
                        }
                    }
                    if (currentTime == 630)
                    {
                        //rustkey-sewers unlock
                        if (!Game1.player.hasRustyKey)
                        {
                            int items = Game1.netWorldState.Value.MuseumPieces.Length;
                            //Console.WriteLine($"Pieces {items}");
                            if (items >= 60)
                            {
                                Game1.player.eventsSeen.Add("295672");
                                Game1.player.eventsSeen.Add("66");
                                Game1.player.hasRustyKey = true;
                            }
                        }

                        //community center complete
                        if (this.Config.communitycenterrun)
                        {
                            if (!Game1.player.eventsSeen.Contains("191393") && Game1.player.mailReceived.Contains("ccCraftsRoom") && Game1.player.mailReceived.Contains("ccVault") && Game1.player.mailReceived.Contains("ccFishTank") && Game1.player.mailReceived.Contains("ccBoilerRoom") && Game1.player.mailReceived.Contains("ccPantry") && Game1.player.mailReceived.Contains("ccBulletin"))
                            {
                                CommunityCenter locationFromName = Game1.getLocationFromName("CommunityCenter") as CommunityCenter;
                                for (int index = 0; index < locationFromName.areasComplete.Count; ++index)
                                    locationFromName.areasComplete[index] = true;
                                Game1.player.eventsSeen.Add("191393");

                            }
                        }

                        //Joja run
                        if (!this.Config.communitycenterrun)
                        {
                            if (Game1.player.Money >= 10000 && !Game1.player.mailReceived.Contains("JojaMember"))
                            {
                                Game1.player.Money -= 5000;
                                Game1.player.mailReceived.Add("JojaMember");
                                this.SendChatMessage("Buying Joja Membership");

                            }

                            if (Game1.player.Money >= 30000 && !Game1.player.mailReceived.Contains("jojaBoilerRoom"))
                            {
                                Game1.player.Money -= 15000;
                                Game1.player.mailReceived.Add("ccBoilerRoom");
                                Game1.player.mailReceived.Add("jojaBoilerRoom");
                                this.SendChatMessage("Buying Joja Minecarts");

                            }

                            if (Game1.player.Money >= 40000 && !Game1.player.mailReceived.Contains("jojaFishTank"))
                            {
                                Game1.player.Money -= 20000;
                                Game1.player.mailReceived.Add("ccFishTank");
                                Game1.player.mailReceived.Add("jojaFishTank");
                                this.SendChatMessage("Buying Joja Panning");

                            }

                            if (Game1.player.Money >= 50000 && !Game1.player.mailReceived.Contains("jojaCraftsRoom"))
                            {
                                Game1.player.Money -= 25000;
                                Game1.player.mailReceived.Add("ccCraftsRoom");
                                Game1.player.mailReceived.Add("jojaCraftsRoom");
                                this.SendChatMessage("Buying Joja Bridge");

                            }

                            if (Game1.player.Money >= 70000 && !Game1.player.mailReceived.Contains("jojaPantry"))
                            {
                                Game1.player.Money -= 35000;
                                Game1.player.mailReceived.Add("ccPantry");
                                Game1.player.mailReceived.Add("jojaPantry");
                                this.SendChatMessage("Buying Joja Greenhouse");

                            }

                            if (Game1.player.Money >= 80000 && !Game1.player.mailReceived.Contains("jojaVault"))
                            {
                                Game1.player.Money -= 40000;
                                Game1.player.mailReceived.Add("ccVault");
                                Game1.player.mailReceived.Add("jojaVault");
                                this.SendChatMessage("Buying Joja Bus");
                                Game1.player.eventsSeen.Add("502261");
                            }
                        }

                    }

                    //go outside
                    if (currentTime == 640)
                    {
                        Game1.warpFarmer("Farm", this.Config.warpCoordForFarm.X, this.Config.warpCoordForFarm.Y, false);
                    }

                    //get fishing rod (standard spam clicker will get through cutscene)
                    if (currentTime == 900 && !Game1.player.eventsSeen.Contains("739330"))
                    {
                        Game1.player.increaseBackpackSize(1);
                        Game1.warpFarmer("Beach", 1, 20, 1);
                    }
                }
            }
        }

        private void GetBedCoordinates()
        {
            // Check if the user overrides the bed coordinates via the config
            if (this.Config.warpCoordForBed.X != 0 && this.Config.warpCoordForBed.Y != 0)
            {
                bedX = this.Config.warpCoordForBed.X;
                bedY = this.Config.warpCoordForBed.Y;
                return;
            }

            int houseUpgradeLevel = Game1.player.HouseUpgradeLevel;
            if (houseUpgradeLevel == 0)
            {
                bedX = 9;
                bedY = 9;
            }
            else if (houseUpgradeLevel == 1)
            {
                bedX = 21;
                bedY = 4;
            }
            else
            {
                bedX = 27;
                bedY = 13;
            }
        }

        private bool TryGetIslandBed(out Point spot)
        {
            if (Game1.getLocationFromName("IslandFarmHouse") is IslandFarmHouse ifh)
            {
                BedFurniture bed = null;
                foreach (var f in ifh.furniture)
                {
                    if (f is BedFurniture bf)
                    {
                        bed = bf;
                        break;
                    }
                }
                if ((Game1.getLocationFromName("IslandWest") is IslandWest iw && iw.farmhouseRestored.Value) || bed != null)
                {
                    spot = bed != null ? bed.GetBedSpot() : new Point(14, 15);
                    if (spot == Point.Zero || (spot.X <= 0 && spot.Y <= 0))
                        spot = new Point(14, 15);
                    return true;
                }
            }

            spot = Point.Zero;
            return false;
        }

        private void GoToBed()
        {
            if (Game1.CurrentEvent != null && Game1.CurrentEvent.isFestival)
                return;

            if (Game1.activeClickableMenu is ReadyCheckDialog rcd && rcd.checkName == "sleep")
                return;

            if (Game1.player.isInBed.Value)
                return;

            string mode = (this.Config.sleepLocationMode ?? "nearest").Trim().ToLowerInvariant();
            if ((mode == "island" || (mode == "nearest" && Game1.player.currentLocation?.InIslandContext() == true))
                && TryGetIslandBed(out var islandBed))
            {
                Game1.warpFarmer("IslandFarmHouse", islandBed.X, islandBed.Y, false);
                this.Monitor.Log($"[ALOS] Going to bed in IslandFarmHouse ({islandBed.X},{islandBed.Y}).", LogLevel.Info);
                this.Helper.Reflection.GetMethod(Game1.currentLocation, "startSleep").Invoke();
                Game1.displayHUD = true;
                return;
            }

            GetBedCoordinates();

            Game1.warpFarmer("Farmhouse", bedX, bedY, false);

            this.Helper.Reflection.GetMethod(Game1.currentLocation, "startSleep").Invoke();
            Game1.displayHUD = true;
        }

        /// <summary>Raised after the game state is updated (≈60 times per second), regardless of normal SMAPI validation. This event is not thread-safe and may be invoked while game logic is running asynchronously. Changes to game state in this method may crash the game or corrupt an in-progress save. Do not use this event unless you're fully aware of the context in which your code will be run. Mods using this event will trigger a stability warning in the SMAPI console.</summary>
        /// <param name="sender">The event sender.</param>
        /// <param name="e">The event data.</param>
        private void OnUnvalidatedUpdateTick(object sender, UnvalidatedUpdateTickedEventArgs e)
        {
            if (!Context.IsWorldReady || !IsAutomating)
                return;

            bool inFestival = Game1.CurrentEvent != null && Game1.CurrentEvent.isFestival;
            bool isNightFestival = currentDateForReset == danceOfJelliesForReset || currentDateForReset == spiritsEveForReset;

            // Resets server connection after certain amount of time at end of day (only when players are connected and not inside a festival).
            if (this.Config.endofdayTimeOut != 0 && !inFestival && (numPlayers >= 1 || debug))
            {
                if (!isNightFestival && (Game1.timeOfDay >= this.Config.timeOfDayToSleep || Game1.timeOfDay == 600))
                {
                    timeOutTicksForReset += 1;
                    var countdowntoreset = (2600 - this.Config.timeOfDayToSleep) * .01 * 6 * 7 * 60;
                    if (timeOutTicksForReset >= (countdowntoreset + (this.Config.endofdayTimeOut * 60)))
                    {
                        if (Game1.options.enableServer)
                        {
                            this.Monitor.Log($"[ALOS] End-of-day timeout reached at {Game1.timeOfDay}; cycling server offline.", LogLevel.Warn);
                            Game1.options.setServerMode("offline");
                        }
                    }
                }
                else if (isNightFestival && (Game1.timeOfDay >= 2400 || Game1.timeOfDay == 600))
                {
                    timeOutTicksForReset += 1;
                    if (timeOutTicksForReset >= (5040 + (this.Config.endofdayTimeOut * 60)))
                    {
                        if (Game1.options.enableServer)
                        {
                            this.Monitor.Log($"[ALOS] Night-festival end-of-day timeout reached at {Game1.timeOfDay}; cycling server offline.", LogLevel.Warn);
                            Game1.options.setServerMode("offline");
                        }
                    }
                }
            }

            if (shippingMenuActive && this.Config.endofdayTimeOut != 0)
            {
                shippingMenuTimeoutTicks += 1;
                if (shippingMenuTimeoutTicks >= this.Config.endofdayTimeOut * 60)
                {
                    if (Game1.options.enableServer)
                    {
                        this.Monitor.Log("[ALOS] Shipping menu timeout reached; cycling server offline.", LogLevel.Warn);
                        Game1.options.setServerMode("offline");
                    }
                }
            }

            if (Game1.timeOfDay == 610)
            {
                shippingMenuActive = false;
                Game1.player.difficultyModifier = this.Config.profitmargin * .01f;

                if (Game1.IsMasterGame && (Game1.server == null || !Game1.options.enableServer))
                {
                    Game1.options.setServerMode("online");
                }
                timeOutTicksForReset = 0;
                shippingMenuTimeoutTicks = 0;
            }

            if (Game1.timeOfDay == 2600)
            {
                Game1.paused = false;
            }
        }

        /// <summary>Send a chat message.</summary>
        /// <param name="message">The message text.</param>
        private void SendChatMessage(string message)
        {
            Game1.chatBox.activate();
            Game1.chatBox.setText(message);
            Game1.chatBox.chatBox.RecieveCommandInput('\r');
        }

        /// <summary>Leave the current festival cleanly using Stardew Valley's native TryStartEndFestivalDialogue.</summary>
        private void LeaveFestival()
        {
            if (Game1.CurrentEvent == null || !Game1.CurrentEvent.isFestival || this.startedFestivalEnd)
                return;

            this.EndFestival("Leaving festival gracefully.", force: false);
        }
    }
}
