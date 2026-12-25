<p align="center">
  <img src="docs/assets/logo.png" alt="stardew-watch logo" width="112" />
</p>
<h1 align="center">stardew-watch</h1>
<p align="center">Run a 24/7 Stardew Valley co-op server with an AI host and a mobile-friendly web dashboard.</p>
<p align="center"><a href="README.md">简体中文</a> · <strong>English</strong></p>

<p align="center">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-28634e"></a>
  <img alt="Stardew Valley 1.6" src="https://img.shields.io/badge/Stardew_Valley-1.6-a45c24">
  <img alt="Docker Compose" src="https://img.shields.io/badge/Docker-Compose-246598?logo=docker&amp;logoColor=white">
  <img alt="Vibe Coding" src="https://img.shields.io/badge/Vibe-Coding-775599">
  <a href="https://github.com/AberChiong/stardew-watch/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/AberChiong/stardew-watch/ci.yml?label=CI"></a>
</p>

<p align="center">
  <a href="#before-you-start">Before You Start</a> · <a href="#highlights">Highlights</a> · <a href="#preview">Preview</a> · <a href="#quick-start">Quick Start</a> · <a href="#choosing-a-connection-method">Connectivity</a> · <a href="#recommended-client-mods">Client Mods</a> · <a href="#roadmap">Roadmap</a> · <a href="#credits">Credits</a>
</p>

## Before You Start

Hey farmer — the folks in Pelican Town heard you've been grinding in the big city and sent the bus to bring you home.

This project lets you run a lightweight **24/7 Stardew Valley dedicated server + AI co-op host + web dashboard** on minimal hardware. A few quick heads-ups first:

1. **Hardware**: You need an always-on **x86_64** machine (x86 NAS, N100 mini PC, spare PC, or cloud VPS — **no native ARM64 support**). Docker on Windows adds friction; if you're comfortable with WSL2, that works too.
2. **Easy mode**: If you use Vibe Coding tools, you can hand this repo straight to your AI agent to deploy and troubleshoot.
3. **Manual setup**: Requires basic Docker familiarity and a little patience.
4. **Disclaimer**: Roughly 90% of this codebase was built with Vibe Coding assistance. If you hit a bug, try having your agent investigate first — I also check Issues periodically.

## Highlights

- **24/7 uptime, pauses when empty**: When the last player logs off, ALOS freezes in-game time and throttles rendering to save power. Friends can drop in anytime without missing harvests.
- **Autonomous AI host & helper**: By default the AI plays on its own and plans its chores. Ask it in chat to look up guides or join you in the mines; large purchases require approval, and chest sorting is locked by default.
- **Dashboard v3.0 for desktop & mobile**: Friends can click **Guest** for password-free wiki lookups and farm blueprint drafting. Admin actions stay protected behind the admin password.

| Tab | What it does |
| --- | --- |
| Live | Online status, spending approvals, quick save/load (SL) |
| Memory | View and edit AI rules, facts, and to-dos kept across days |
| Planner | Crop profit calculator, live chest organizer & simulation, farm blueprints |
| Wiki | Collection progress, NPC gifts, skills & mastery, festival calendar |
| Ops | Chat history, logs, auto-backup downloads, SMAPI console |

## Preview

![Dashboard v3.0 demo](docs/assets/dashboard-demo.gif)

> Shows Live Overview, Memory & Rules, Crop Calculator & processing PK, Exploration checklists, Town map, Live Chest Organizer & sort simulation, Farm Blueprints, Encyclopedia, and Ops. An in-game AI companion GIF is coming soon.

## Architecture

![stardew-watch architecture](docs/assets/architecture.svg)

Game traffic uses `UDP 24642` and the dashboard uses `HTTP 8090`. The game server, AI host, and dashboard run inside a single container.

## Quick Start

Prepare an **x86_64** machine with Docker + Compose v2 installed, plus a legal copy of Stardew Valley 1.6. Need help installing Docker? See the [Deployment Guide](docs/quick-start.en.md).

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

- First launch compiles all 6 core mods, creates a farm save automatically, and builds **3 starting cabins** (measured at **~11% idle CPU** on a 2 vCPU software-rendered VM).
- Open `http://<server-ip>:8090` for the dashboard. In-game, go to **Co-op → Join LAN Game** and enter the server address.
- Intel iGPU acceleration, advanced options, and troubleshooting are in the [Deployment Guide](docs/quick-start.en.md).

## AI Token Usage & Cost

- **0 tokens when empty**: Once the last player leaves, the world freezes and the AI stops making LLM calls — no idle token burn.
- **Typical usage**: The AI takes one step every 10–20 seconds (~`10k–14k` input tokens per step, mostly cache-friendly fixed prompts & tool definitions, plus a few hundred output tokens). Active co-op uses roughly `1–2M` input tokens per hour (typically a few cents to ~$0.30/evening with DeepSeek cache-hit pricing; actual cost depends on your chosen model).
- **Budget guardrails**: View daily usage in the dashboard or run `dsai_tokens` in the SMAPI console to check cache hit rate. A built-in daily cap ledger (`token-budget.json`, default 2,000 requests / 50M tokens per day) pauses calls automatically once reached. Leave `LLM_API_KEY` blank to run it purely as a 24/7 server + dashboard.

## Using Your Own Save

Want a specific farm map, custom farm name, or an existing save? Create or prep it locally in Co-op mode, sleep once to save, then swap it in:

**1. Stop the server** (from `deploy/`)

```bash
docker compose stop stardew
```

**2. Copy your save**: Copy the entire save folder to `deploy/Saves/<SaveFolderName>/` (Windows: `%APPDATA%\StardewValley\Saves`; macOS/Linux: `~/.config/StardewValley/Saves/`).

**3. Update `.env`**: Set `SAVE_NAME=<SaveFolderName>` (set `STARTING_CABINS=0` if you don't want auto-built cabins).

```bash
nano .env
```

**4. Recreate the container**

```bash
docker compose up -d --force-recreate stardew
```

*Note: The AI takes over the host farmer slot, and copying host farmer data isn't supported yet — just create a new farmhand character when joining a swapped save.*

## Choosing a Connection Method

| Method | Host Setup | Best For |
| --- | --- | --- |
| **UU Cloud Co-op & similar tools** *(lowest friction for players)* | Windows Docker Desktop, or WSL2 with **mirrored networking** (so the host can run the UU client) | Windows hosts who want friends to join with **zero network setup**. If you're on Linux/NAS where the client can't run, pick one below. |
| **Mesh VPN** *(Tailscale / EasyTier / ZeroTier / Pgyer)* | Linux mini PC, Synology / fnOS / Unraid NAS, soft router (cross-platform) | **Top pick for home NAS / Linux**: no public IP needed, reliable NAT traversal, same virtual IP for game and dashboard. Friends just join the same mesh network. |
| **Port-forwarding / FRP** *(e.g., SakuraFrp)* | Home NAS / mini PC behind NAT + relay service (or self-hosted FRP) | Hosting at home without asking friends to install a VPN app. **SakuraFrp works smoothly — make sure your tunnel supports `UDP 24642`** (use a separate `8090` tunnel for the dashboard). |
| **Direct Public IP** | Cloud VPS or home broadband with a public IP | Zero extra apps for friends — just enter the IP/domain. Open `24642/udp` (and restrict `8090/tcp` to trusted IPs). |

> If a cross-border VPS loads the TCP `8090` dashboard but game joins time out, your ISP or local proxy is likely dropping `UDP 24642`. Try a local VPS or a Mesh VPN. See [connection details](docs/quick-start.en.md#5-choosing-a-connection-method).

## Recommended Client Mods

The first three are client-side recommendations only; `ConsoleCommands` and `SaveBackup` are already bundled on the server. See [Recommended Client Mods](docs/recommended-client-mods.md).

| Mod | Purpose | Source / Nexus ID |
| --- | --- | --- |
| InputMethodFix | Better CJK/IME input in-game | [Nexus #35313](https://www.nexusmods.com/stardewvalley/mods/35313) |
| UIInfoSuite2 | Shows daily luck, birthdays, and crop growth HUD | [Nexus #7098](https://www.nexusmods.com/stardewvalley/mods/7098) · [GitHub](https://github.com/Annosz/UIInfoSuite2) |
| sv-hp-bar | Displays monster HP bars in combat | [GitHub (`mk-gg/hp-bars`)](https://github.com/mk-gg/hp-bars) |
| ConsoleCommands | Local SMAPI debug console | [Bundled with SMAPI](https://smapi.io/) |
| SaveBackup | Automatic local save backups | [Bundled with SMAPI](https://smapi.io/) |

## Roadmap

- **Phase 1 (Current)**: 24/7 dedicated server + AI co-op host + Dashboard v3.0.
- **Phase 2 (Planned)**: Inspired by [game-sidekick](https://github.com/dy0000/game-sidekick) — a lightweight non-Docker mode where you host locally with multiple AI companions.
- **Phase 3 (Concept)**: Inspired by `Unlimited Players`, `PerPlayerFarm`, and `Multiple Player Farms` — large 8+ player Pelican Town community servers with a shared town, optional/marriage-based teams, and per-team farms with shared wallets.

## Credits

This is my first open-source project — see [CONTRIBUTING.md](CONTRIBUTING.md) if you'd like to help improve it. Original code is licensed under the [MIT License](LICENSE); no game files or extracted assets are distributed here. See [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) for full terms.

Thanks to [BlindWhaleFarmer](https://github.com/Darianliu23/dsh-stardew-blind-whale-farmer) (MIT), [ALOS](https://github.com/Lixeer/ValleyServer/tree/main/Mods/ALOS) (Apache-2.0), [ValleyServer](https://github.com/Lixeer/ValleyServer), and [SMAPI](https://github.com/Pathoschild/SMAPI), plus the authors of [InputMethodFix](https://www.nexusmods.com/stardewvalley/mods/35313), [UIInfoSuite2](https://www.nexusmods.com/stardewvalley/mods/7098) (core inspiration for the web dashboard), [sv-hp-bar](https://github.com/mk-gg/hp-bars), [ConsoleCommands](https://smapi.io/), and [SaveBackup](https://smapi.io/).

<details>
<summary>Developer build & mod update notes</summary>

Build the image manually from the repo root:

```bash
docker build -f deploy/Dockerfile --target runtime -t stardew-watch:latest .
```

For Intel iGPU, change `--target runtime` to `--target igpu` and tag as `stardew-watch:igpu`. Optional `--build-arg` overrides: `BASE_IMAGE`, `VALLEY_SERVER_REPO`, and `VALLEY_SERVER_REF` (default `main`).

Dashboard and secretary code are baked into the image — rebuild with `docker compose up -d --build` in `deploy/`. Existing mod folders are not overwritten on rebuild; back up and move out a mod folder before restarting to pull a newer build, then merge your config back.

</details>
