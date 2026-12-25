<p align="center">
  <img src="docs/assets/logo.png" alt="stardew-watch logo" width="112" />
</p>
<h1 align="center">stardew-watch</h1>
<p align="center">为星露谷联机农场搭一台常开小私服，让 AI 房主陪你干活，随时用手机看农场。</p>
<p align="center"><strong>简体中文</strong> · <a href="README.en.md">English</a></p>

<p align="center">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-28634e"></a>
  <img alt="Stardew Valley 1.6" src="https://img.shields.io/badge/Stardew_Valley-1.6-a45c24">
  <img alt="Docker Compose" src="https://img.shields.io/badge/Docker-Compose-246598?logo=docker&amp;logoColor=white">
  <img alt="Vibe Coding" src="https://img.shields.io/badge/Vibe-Coding-775599">
  <a href="https://github.com/AberChiong/stardew-watch/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/AberChiong/stardew-watch/ci.yml?label=CI"></a>
</p>

<p align="center">
  <a href="#用前先看">用前先看</a> · <a href="#功能亮点">功能亮点</a> · <a href="#实机预览">实机预览</a> · <a href="#快速启动">快速启动</a> · <a href="#联机方式怎么选">联机方式</a> · <a href="#客户端模组推荐">客户端模组</a> · <a href="#路线图">路线图</a> · <a href="#开源与致谢">致谢</a>
</p>

## 用前先看

嗨老乡，鹈鹕镇的小伙伴们知道你在大城市里受苦了，都坐着公交车来接你回家。

本项目帮你用极低资源跑起一台 **7×24 星露谷联机私服 + AI 房主 + 网页面板**。动手前先确认：

1. **硬件**：一台 **x86_64** 常开机器（x86 NAS、N100 小主机、闲置旧电脑或云服务器；**不支持 ARM64 原生运行**）。Windows 下折腾 Docker 成本较高，熟悉 WSL2 可尝试。
2. **省心玩法**：如果你熟悉 Vibe Coding，直接把仓库丢给你的 AI Agent 照着部署和排错就行。
3. **手动部署**：需要一点 Docker 基础和耐心。
4. **免责说明**：约 90% 代码由 Vibe Coding 辅助完成，遇到 Bug 可先让 Agent 帮忙定位，作者也会不定期看 Issue。

## 功能亮点

- **7×24 常开，没人自动暂停**：最后一位玩家下线后，ALOS 冻结时间并降帧省电，错峰上线也不怕错过收获季。
- **AI 房主陪玩又干活**：默认条件下会自己玩，会规划自己的工作；聊天下指令就能查攻略、跟队下矿；大额花费需审批，整理箱子默认上锁。
- **Dashboard v3.0 手机直连**：朋友点「游客进入」即可免密查图鉴、画农场草图；管理操作仅限管理员。

| 面板 | 功能 |
| --- | --- |
| 实况 | 在线状态、花钱审批、快速 SL 存档切换 |
| 记忆 | 查看和编辑 AI 跨天保留的规矩、事实与待办 |
| 规划 | 种植收益计算、实时仓库与整理模拟、农场草图 |
| 图鉴 | 收集进度、村民喜好、技能精通、节日日历 |
| 运维 | 聊天记录、日志、自动备份下载、SMAPI 控制台 |

## 实机预览

![Dashboard v3.0 面板演示](docs/assets/dashboard-demo.gif)

> 依次展示实况总览、记忆与规矩、种植计算器与加工 PK、探索速查、主大陆地图、实时仓库与整理模拟、农场草图、星露谷图鉴与服务运维。游戏内 AI 伙伴实机 GIF 即将补充。

## 架构

![stardew-watch 架构图](docs/assets/architecture.svg)

游戏走 `UDP 24642`，面板走 `HTTP 8090`；游戏本体、AI 房主与面板打包在同一个容器里。

## 快速启动

先在 **x86_64** 机器装好 Docker（含 Compose v2），并自备正版 Stardew Valley 1.6。没装 Docker 请先看[部署指南](docs/quick-start.md)。

**1. 拉取代码**

```bash
git clone https://github.com/AberChiong/stardew-watch.git
```

**2. 初始化配置**

```bash
cd stardew-watch/deploy && ./init.sh
```

**3. 编辑 `.env`**（必填 `DASHBOARD_PASSWORD`、`VNC_PASSWORD`，开 AI 再填 `LLM_API_KEY`）

```bash
nano .env
```

**4. 一键构建并开服**

```bash
docker compose up -d --build
```

- 首次启动会自动编好 6 个核心 Mod、新建农场并补齐 **3 间联机小屋**（2 vCPU 纯 CPU 实测空闲仅占 **~11% CPU**）。
- 打开 `http://<服务器IP>:8090` 进面板；游戏里点 **合作模式 → 加入局域网游戏** 填地址即可开玩。
- Intel 核显加速、进阶配置与排错见[部署指南](docs/quick-start.md)。

## AI Token 消耗实测

| 实测样本 | 活跃时长 | 总输入 Token | 缓存命中率 | 总输出 Token | 折合每小时 |
| --- | --- | --- | --- | --- | --- |
| 连续 10 天联机（9 天活跃） | 23.4 小时 | 8,929 万 | 60.6% | 87.6 万 | 输入 382 万（未命中 151 万） / 输出 3.8 万 |
| 单晚联机（343 次决策） | 1.9 小时 | 1,045 万 | 76.0% | 11.5 万 | 输入 546 万（未命中 131 万） / 输出 6.0 万 |
| 无人在线挂机 | 任意 | 0 | — | 0 | 0（自动冻结，不发起请求） |

> 以上取自作者自用服近 1 个月真实记录（累计活跃 68.9 小时）。内置每日上限 `token-budget.json`（默认 2,000 次 / 5,000 万 Token），面板可实时看用量，控制台 `dsai_tokens` 可查缓存命中率；留空 `LLM_API_KEY` 也可纯开服（0 消耗）。

## 替换成你自己的存档

想自选地图、起农场名或搬老存档，先在本机合作模式建好档睡一晚保存，按 4 步换进去：

**1. 停服**（在 `deploy/` 目录）

```bash
docker compose stop stardew
```

**2. 拷存档**：把整个存档目录复制到 `deploy/Saves/<存档目录名>/`（Windows：`%APPDATA%\StardewValley\Saves`；macOS/Linux：`~/.config/StardewValley/Saves/`）。

**3. 改 `.env`**：填入 `SAVE_NAME=<存档目录名>`（不想自动补小屋可顺手设 `STARTING_CABINS=0`）

```bash
nano .env
```

**4. 重建生效**

```bash
docker compose up -d --force-recreate stardew
```

*注意：AI 会抢占房主的存档，目前项目未支持`拷贝房主数据`功能，新档替换存档后重新创建联机角色即可。*

## 联机方式怎么选

| 方式 | 载体 | 适配场景 |
| --- | --- | --- |
| **UU 云联机等联机工具**（玩家门槛最低） | Windows Docker Desktop，或开启**镜像网络模式**的 WSL2（宿主机可直接跑 UU 客户端） | 房主用 Windows 主机挂服、希望朋友**零网络配置**直接进房；Linux/NAS 跑不了客户端则选下面方案 |
| **异地组网**（Tailscale / EasyTier / ZeroTier / 蒲公英） | Linux 小主机、飞牛/群晖/Unraid 等 NAS、软路由（全平台通用） | **家用 NAS / Linux 机器最推荐**：免公网 IP、穿墙稳，游戏与面板共用虚拟 IP；朋友装个客户端进同组网即可 |
| **内网穿透（推荐樱花穿透 SakuraFrp 等）** | 家里无公网 IP 的 NAS / 小主机 + 穿透服务（或自建 FRP） | 不想让朋友装组网软件、又想在家里挂服；**实测樱花穿透很顺手，记得选支持 `UDP 24642` 转发的节点**（面板另开 `8090` 隧道） |
| **公网 IP 直连** | 国内云服务器（VPS），或带公网 IP 的家宽路由器 | 朋友不用装任何工具，填 IP/域名就能进；放行 `24642/udp`（面板 `8090/tcp` 建议限制来源） |

> 海外 VPS 面板能开但游戏超时，通常是跨国 `UDP 24642` 被运营商/代理拦截，优先换国内机或改走异地组网。详情见[联机说明](docs/quick-start.md#5-联机方式怎么选)。

## 客户端模组推荐

前三项仅装在玩家客户端，服务器已自带 `ConsoleCommands` 和 `SaveBackup`。安装方式见[客户端模组指南](docs/recommended-client-mods.md)。

| 模组 | 用途 | 获取 / N网编号 |
| --- | --- | --- |
| InputMethodFix | 改善游戏内中文输入体验 | [Nexus #35313](https://www.nexusmods.com/stardewvalley/mods/35313) |
| UIInfoSuite2 | 提示每日运气、生日与作物生长情况 | [Nexus #7098](https://www.nexusmods.com/stardewvalley/mods/7098) · [GitHub](https://github.com/Annosz/UIInfoSuite2) |
| sv-hp-bar | 战斗时显示怪物血量 | [GitHub (`mk-gg/hp-bars`)](https://github.com/mk-gg/hp-bars) |
| ConsoleCommands | 本机 SMAPI 控制台调试 | [SMAPI 内置](https://smapi.io/) |
| SaveBackup | 自动备份本地存档 | [SMAPI 内置](https://smapi.io/) |

## 路线图

- **Phase 1（当前）**：7×24 专用服 + AI 房主 + Dashboard v3.0。
- **Phase 2（探索）**：参考 [game-sidekick](https://github.com/dy0000/game-sidekick)，做免 Docker 轻量版、单机拉多个 AI 伙伴陪玩。
- **Phase 3（构想）**：借鉴 `Unlimited Players`、`PerPlayerFarm`、`Multiple Player Farms`，做 >8 人鹈鹕镇社区服（共享小镇、自由/结婚组队、每队独立农场与共享钱包）。

## 开源与致谢

这是作者的第一个开源项目，欢迎看[贡献指南](CONTRIBUTING.md)一起完善。本项目原创部分采用 [MIT 许可](LICENSE)，不分发游戏本体或提取素材，详见[第三方许可与致谢](THIRD_PARTY_LICENSES.md)。

感谢 [BlindWhaleFarmer](https://github.com/Darianliu23/dsh-stardew-blind-whale-farmer)（MIT）、[ALOS](https://github.com/Lixeer/ValleyServer/tree/main/Mods/ALOS)（Apache-2.0）、[ValleyServer](https://github.com/Lixeer/ValleyServer) 和 [SMAPI](https://github.com/Pathoschild/SMAPI)；也感谢 [InputMethodFix](https://www.nexusmods.com/stardewvalley/mods/35313)、[UIInfoSuite2](https://www.nexusmods.com/stardewvalley/mods/7098)（网页面板核心灵感）、[sv-hp-bar](https://github.com/mk-gg/hp-bars)、[ConsoleCommands](https://smapi.io/) 与 [SaveBackup](https://smapi.io/) 的作者们。

<details>
<summary>开发者构建与模组更新说明</summary>

从仓库根目录手动构建镜像：

```bash
docker build -f deploy/Dockerfile --target runtime -t stardew-watch:latest .
```

核显版把 `--target runtime` 改为 `--target igpu`，标签改为 `stardew-watch:igpu`。支持 `--build-arg` 覆盖 `BASE_IMAGE`、`VALLEY_SERVER_REPO`、`VALLEY_SERVER_REF`（默认 `main`）。

面板和秘书代码随镜像打包，改完在 `deploy/` 重跑 `docker compose up -d --build` 即可。更新模组时先停服、备份移出旧目录，重启后再合并自己的配置（已有模组目录不会被镜像覆盖）。

</details>
