<p align="center">
  <img src="docs/assets/logo.png" alt="stardew-watch logo" width="112" />
</p>
<h1 align="center">stardew-watch</h1>
<p align="center">Run a 24/7 Stardew Valley co-op server with an AI host and a mobile-friendly web dashboard.</p>
<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a></p>

<p align="center">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-28634e"></a>
  <img alt="Stardew Valley 1.6" src="https://img.shields.io/badge/Stardew_Valley-1.6-a45c24">
  <img alt="Docker Compose" src="https://img.shields.io/badge/Docker-Compose-246598?logo=docker&amp;logoColor=white">
  <img alt="Vibe Coding" src="https://img.shields.io/badge/Vibe-Coding-775599">
  <a href="https://github.com/AberChiong/stardew-watch/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/AberChiong/stardew-watch/ci.yml?label=CI"></a>
</p>

<p align="center">
  <a href="#before-you-start">Before You Start</a> · <a href="#highlights">Highlights</a> · <a href="#preview">Preview</a> · <a href="#quick-start">Quick Start</a> · <a href="#measured-ai-token-usage">Token Usage</a> · <a href="#choosing-a-connection-method">Connectivity</a> · <a href="#recommended-client-mods">Client Mods</a> · <a href="#roadmap">Roadmap</a>
</p>

<br>

## Before You Start

Hey farmer — the folks in Pelican Town heard you've been grinding in the big city and sent the bus to bring you home.

This project lets you run a lightweight 24/7 Stardew Valley dedicated server with an AI co-op host and web dashboard. A few quick heads-ups first:

1. **Hardware**: An always-on x86_64 machine such as an x86 NAS, N100 mini PC, spare PC, or cloud VPS; no native ARM64 support. Docker on Windows adds friction, though WSL2 works if you know it.
2. **Easy mode**: If you use Vibe Coding tools, hand this repo straight to your AI agent to deploy and troubleshoot.
3. **Manual setup**: Requires basic Docker familiarity and a little patience.
4. **Disclaimer**: Roughly 90% of this codebase was built with Vibe Coding assistance. If you hit a bug, try having your agent investigate first — I also check Issues periodically.

<br>

## Highlights

- **24/7 uptime, pauses when empty**: When the last player logs off, ALOS freezes in-game time and throttles rendering to save power. Friends can drop in anytime without missing harvests.
- **Autonomous AI host & helper**: By default the AI plays on its own and plans chores. Ask it in chat to look up guides or join you in the mines; large purchases need approval, and chest sorting is locked by default.
- **Dashboard v3.0 for desktop & mobile**: Friends can click Guest for password-free wiki lookups and farm blueprint drafting. Admin actions stay behind the admin password.

| Tab | What it does |
| --- | --- |
| **Live** | Online status, spending approvals, quick save/load |
| **Memory** | View and edit AI rules, facts, and cross-day to-dos |
| **Planner** | Crop profit calculator, live chest organizer, farm blueprints |
| **Wiki** | Collection progress, NPC gifts, skills, festival calendar |
| **Ops** | Chat history, logs, backup downloads, SMAPI console |

<br>

## Preview

![Dashboard v3.0 demo](docs/assets/dashboard-demo.gif)

<p align="center"><sub>Live Overview, Memory & Rules, Crop Calculator & PK, Exploration Checklists, Town Map, Live Chest Organizer, Farm Blueprints, Encyclopedia, and Ops. An in-game AI companion GIF is coming soon.</sub></p>

<br>

## Architecture

![stardew-watch architecture](docs/assets/architecture.svg)

<p align="center"><sub>Game traffic uses UDP 24642 and the dashboard uses HTTP 8090. Game server, AI host, and dashboard share one container.</sub></p>

<br>

## Quick Start

Prepare an x86_64 machine with Docker and Compose v2 installed, plus a legal copy of Stardew Valley 1.6. Need help installing Docker? See the [Deployment Guide](docs/quick-start.en.md).

**1. Clone the repository**

```bash
git clone https://github.com/AberChiong/stardew-watch.git
```

**2. Initialize directories and config**

```bash
cd stardew-watch/deploy && ./init.sh
```

**3. Edit `.env`** (set `DASHBOARD_PASSWORD` and `VNC_PASSWORD`; add `LLM_API_KEY` to enable the AI host)

```bash
nano .env
```

**4. Build and start**

```bash
docker compose up -d --build
```

- First launch compiles all 6 core mods, creates a farm save automatically, and builds 3 starting cabins (~11% idle CPU on 2 vCPU).
- Open `http://<server-ip>:8090` for the dashboard. In-game, choose Co-op → Join LAN Game and enter the server address.
- Intel iGPU acceleration, advanced options, and troubleshooting are in the [Deployment Guide](docs/quick-start.en.md).

<br>

## Measured AI Token Usage

| Sample | Active Play | Input / Output | Cache Hit |
| --- | --- | --- | --- |
| **10-day run** | 23.4 h | 89.3M / 876K | 60.6% |
| **Single evening (343 steps)** | 1.9 h | 10.5M / 115K | 76.0% |
| **Server idle** | Any | 0 | — |

> [!TIP]
> Measured from a real 1-month co-op server (68.9 active hours, ~1.3M–1.5M uncached input tokens/hour). Includes a daily cap in `token-budget.json` (default 2,000 reqs / 50M) and `dsai_tokens` console stats; leave `LLM_API_KEY` blank for 0 token usage.

<br>

## Using Your Own Save

Want a specific farm map, custom name, or existing save? Prep it locally in Co-op mode, sleep once to save, then swap it in:

**1. Stop the server** (from `deploy/`)

```bash
docker compose stop stardew
```

**2. Copy your save**: Copy the entire save folder to `deploy/Saves/<SaveFolderName>/` (Windows: `%APPDATA%\StardewValley\Saves`; macOS/Linux: `~/.config/StardewValley/Saves/`).

**3. Update `.env`**: Set `SAVE_NAME=<SaveFolderName>` (set `STARTING_CABINS=0` to skip auto-built cabins).

```bash
nano .env
```

**4. Recreate the container**

```bash
docker compose up -d --force-recreate stardew
```

> [!NOTE]
> The AI takes over the host farmer slot, and copying host farmer data isn't supported yet — just create a new farmhand character when joining a swapped save.

<br>

## Choosing a Connection Method

| Method | Host Setup | Highlights |
| --- | --- | --- |
| **UU Cloud Co-op** | Windows Docker / mirrored WSL2 | Zero network setup for friends, lowest barrier |
| **Mesh VPN** | x86 NAS / Linux mini PC / soft router | Tailscale or EasyTier, no public IP needed |
| **FRP Relay** | Home NAS / mini PC behind NAT | SakuraFrp works well, needs UDP 24642 |
| **Direct Public IP** | Cloud VPS / public home broadband | Zero extra apps for friends, open UDP 24642 |

> [!TIP]
> If a cross-border VPS loads TCP 8090 but game joins time out, your ISP or proxy is likely dropping UDP 24642. Prefer a local VPS or Mesh VPN. See [connection details](docs/quick-start.en.md#5-choosing-a-connection-method).

<br>

## Recommended Client Mods

The first three are client-side only; ConsoleCommands and SaveBackup are already bundled on the server. See [Recommended Client Mods](docs/recommended-client-mods.md).

| Mod | Purpose | Source / Nexus ID |
| --- | --- | --- |
| **InputMethodFix** | Better CJK/IME input in-game | [Nexus #35313](https://www.nexusmods.com/stardewvalley/mods/35313) |
| **UIInfoSuite2** | Daily luck, birthdays & crop growth HUD | [Nexus #7098](https://www.nexusmods.com/stardewvalley/mods/7098) · [GitHub](https://github.com/Annosz/UIInfoSuite2) |
| **sv-hp-bar** | Monster HP bars in combat | [GitHub (mk-gg/hp-bars)](https://github.com/mk-gg/hp-bars) |
| **ConsoleCommands** | Local SMAPI debug console | [Bundled with SMAPI](https://smapi.io/) |
| **SaveBackup** | Automatic local save backups | [Bundled with SMAPI](https://smapi.io/) |

<br>

## Roadmap

- **Phase 1 · Current**: 24/7 dedicated server + AI co-op host + Dashboard v3.0.
- **Phase 2 · Planned**: Inspired by [game-sidekick](https://github.com/dy0000/game-sidekick) — a lightweight non-Docker mode where you host locally with multiple AI companions.
- **Phase 3 · Concept**: Inspired by Unlimited Players, PerPlayerFarm, and Multiple Player Farms — large 8+ player Pelican Town community servers with a shared town, optional/marriage-based teams, and per-team farms with shared wallets.

<br>

## Credits

This is my first open-source project — see [CONTRIBUTING.md](CONTRIBUTING.md) if you'd like to help improve it. Original code is licensed under the [MIT License](LICENSE); no game files or extracted assets are distributed here. See [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) for full terms.

Thanks to [BlindWhaleFarmer](https://github.com/Darianliu23/dsh-stardew-blind-whale-farmer) (MIT), [ALOS](https://github.com/Lixeer/ValleyServer/tree/main/Mods/ALOS) (Apache-2.0), [ValleyServer](https://github.com/Lixeer/ValleyServer), and [SMAPI](https://github.com/Pathoschild/SMAPI), plus the authors of [InputMethodFix](https://www.nexusmods.com/stardewvalley/mods/35313), [UIInfoSuite2](https://www.nexusmods.com/stardewvalley/mods/7098) (core inspiration for the web dashboard), [sv-hp-bar](https://github.com/mk-gg/hp-bars), [ConsoleCommands](https://smapi.io/), and [SaveBackup](https://smapi.io/).

<br>

<details>
<summary>Developer build & mod update notes</summary>

Build the image manually from the repo root:

```bash
docker build -f deploy/Dockerfile --target runtime -t stardew-watch:latest .
```

For Intel iGPU, change `--target runtime` to `--target igpu` and tag as `stardew-watch:igpu`. Optional `--build-arg` overrides: `BASE_IMAGE`, `VALLEY_SERVER_REPO`, and `VALLEY_SERVER_REF` (default `main`).

Dashboard and secretary code are baked into the image — rebuild with `docker compose up -d --build` in `deploy/`. Existing mod folders are not overwritten on rebuild; back up and move out a mod folder before restarting to pull a newer build, then merge your config back.

</details>
