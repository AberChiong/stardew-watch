
﻿using Microsoft.Xna.Framework;
using StardewModdingAPI;

namespace ALOS.Framework
{
    class ModConfig
    {
        public SButton serverHotKey { get; set; } = SButton.F9;

        /// <summary>联机小屋最低数量，0 表示关闭自动补齐，最多 7 间。</summary>
        public int minCabins { get; set; } = 0;

        public int profitmargin { get; set; } = 100;
        public int upgradeHouse { get; set; } = 0;
        public string petname { get; set; } = "QianWen";
        public bool farmcavechoicemushrooms { get; set; } = true;
        public bool communitycenterrun { get; set; } = true;
        public int timeOfDayToSleep { get; set; } = 2200;
        public bool allowSleepBeforeTimeOfDayToSleep { get; set; } = false;

        public bool lockPlayerChests { get; set; } = true;
        public bool clientsCanPause { get; set; } = false;
        public bool copyInviteCodeToClipboard { get; set; } = true;


        public bool festivalsOn { get; set; } = true;
        public int eggHuntCountDownConfig { get; set; } = 60;
        public int flowerDanceCountDownConfig { get; set; } = 60;
        public int luauSoupCountDownConfig { get; set; } = 60;
        public int jellyDanceCountDownConfig { get; set; } = 60;
        public int grangeDisplayCountDownConfig { get; set; } = 60;
        public int iceFishingCountDownConfig { get; set; } = 60;

        public int endofdayTimeOut { get; set; } = 300;
        public int fairTimeOut { get; set; } = 1200;
        public int spiritsEveTimeOut { get; set; } = 900;
        public int winterStarTimeOut { get; set; } = 900;

        public int eggFestivalTimeOut { get; set; } = 120;
        public int flowerDanceTimeOut { get; set; } = 120;
        public int luauTimeOut { get; set; } = 120;
        public int danceOfJelliesTimeOut { get; set; } = 120;
        public int festivalOfIceTimeOut { get; set; } = 120;

        /**
         * Warp coordinates for various events during the game.
         */
        public Point warpCoordForFarm { get; set; } = new Point(64, 15);
        /**
         * Normally coordinates for the bed are hardcoded based on Farmhouse type.
         * This allows you to override the coordinates for the bed.
         */
        public Point warpCoordForBed { get; set; } = new Point(0, 0);

        /// <summary>无人在线且世界冻结时启用省电模式（跳帧渲染 + 降低空转心跳）。</summary>
        public bool idlePowerSave { get; set; } = true;
        /// <summary>满足空闲条件后延迟多少秒进入省电模式，避免切场/刚下线时抖动。</summary>
        public int idlePowerSaveDelaySeconds { get; set; } = 15;
        /// <summary>空闲省电模式下的单帧目标耗时（毫秒，默认 100ms = 10Hz）。</summary>
        public int idleTickMs { get; set; } = 100;
        /// <summary>空闲省电模式下每多少 tick 渲染 1 帧（默认 20 = 约每 2 秒 1 帧，0 表示完全不渲染）。</summary>
        public int idleDrawEveryTicks { get; set; } = 20;

        /// <summary>自动睡觉目的地："nearest"（按当前所在区域就近选择姜岛或本岛）/ "valley" / "island"。</summary>
        public string sleepLocationMode { get; set; } = "nearest";
    }
}
