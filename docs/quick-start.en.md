# Deployment Guide (Tested on Debian 13 x86_64)

> [简体中文](quick-start.md) · **English**

The base image `lixeer/valley-server:v26.5` is **`linux/amd64` (x86_64) only** — ARM64 hosts are not natively supported. An x86 NAS, N100 mini PC, spare PC, or cloud VPS with at least **2 vCPU** is recommended.

- **CPU benchmark** (2 vCPU / 8 GB, software rendering): ~180% CPU in-world before power-save, dropping to **~11%–12% CPU / ~517 MiB RAM** once ALOS idle power-save kicks in (`24642/udp` stays active).
- **Intel iGPU** runs much smoother — use the iGPU command in step 3.
- Restrict access to `8090` (dashboard) and `5800` / `5900` (VNC). **Do not expose them publicly without protection.**

## 1. Install Docker (skip if already installed)

Install Docker:

```bash
curl -fsSL https://get.docker.com | sudo sh
```

Add your user to the `docker` group (then **reconnect SSH** or log out and back in):

```bash
sudo usermod -aG docker $USER
```

Verify both Docker Engine and Compose v2 respond:

```bash
docker version
```

```bash
docker compose version
```

## 2. Initialize & Configure `.env`

Clone the repository:

```bash
git clone https://github.com/AberChiong/stardew-watch.git
```

Initialize the deploy directory (safe to re-run; only creates missing files/folders):

```bash
cd stardew-watch/deploy && ./init.sh
```

Edit environment variables:

```bash
nano .env
```

Key variables:

| Variable | Description |
| --- | --- |
| `DASHBOARD_PASSWORD` | **Required** — dashboard won't start if blank |
| `VNC_PASSWORD` | **Required** — change the default password |
| `LLM_API_KEY` | Needed to enable the AI host |
| `LLM_MODEL` / `OPENAI_BASE_URL` | Defaults to `deepseek-v4-flash`; or set `LLM_API_URL` to a full endpoint |
| `AUTO_HOST` / `STARTING_CABINS` | Defaults to `1` / `3` (auto-creates/loads a save and builds 3 cabins; set `0` to disable) |

> If you change the model or base URL after first launch, update the generated `deploy/Mods/BlindWhaleFarmer/config.json` to match.

## 3. Build & Start

Default CPU software rendering:

```bash
docker compose up -d --build
```

Linux hosts with an Intel iGPU (`/dev/dri/renderD128` present):

```bash
docker compose -f docker-compose.yml -f docker-compose.igpu.yml up -d --build
```

### Verify First Boot

Check container status:

```bash
docker compose ps
```

Check recent logs (confirm all 6 mods loaded and `[autohost]` ran):

```bash
docker compose logs --tail=80 stardew
```

Check the dashboard responds (`302` when logged out, `200` when logged in):

```bash
curl -sI http://localhost:8090/
```

> Seeing 4 `WARN cannot load data/*.json` lines on first boot is **normal** when optional local wiki JSON files haven't been added yet — hosting and monitoring are unaffected.

## 4. Using Your Own Save

Want a specific map, custom farm name, or an existing save? Prep it locally in Co-op mode and sleep once to save, then:

**1. Stop the server**

```bash
docker compose stop stardew
```

**2. Copy your save folder** into `deploy/Saves/<SaveFolderName>/` (must contain `SaveGameInfo` and the matching save file).
- Windows: `%APPDATA%\StardewValley\Saves`
- macOS / Linux: `~/.config/StardewValley/Saves/`

**3. Edit `.env`**: Set `SAVE_NAME=<SaveFolderName>` (keep the numeric suffix) and optionally set `STARTING_CABINS=0`.

```bash
nano .env
```

**4. Recreate the container** (`docker compose restart stardew` suffices if overwriting the same folder name)

```bash
docker compose up -d --force-recreate stardew
```

<details>
<summary>Cabin count notes (ALOS 1.0.13)</summary>

`STARTING_CABINS` only applies when `deploy/Mods/ALOS/config.json` is first generated. To adjust it later, edit `minCabins` (0–7) directly in that file.

You can also use the SMAPI console:
- `alos.ensure_cabins` — check current cabin count
- `alos.ensure_cabins 3` — build up to 3 cabins immediately (does not alter config; may clear debris/non-fruit-tree terrain if space is tight)

</details>

## 5. Choosing a Connection Method

In-game, choose **Co-op → Join LAN Game** and enter the address below. The dashboard runs at `http://<server-ip>:8090`. For manual hosting, open `http://<server-ip>:5800/vnc.html`.

| Method | Host Setup | Best For |
| --- | --- | --- |
| **UU Cloud Co-op & similar tools** *(lowest friction for players)* | Windows Docker Desktop, or WSL2 with **mirrored networking** (so the host can run the UU client) | Windows hosts who want friends to join with **zero network setup**. If you're on Linux/NAS where the client can't run, pick one below. |
| **Mesh VPN** *(Tailscale / EasyTier / ZeroTier / Pgyer)* | Linux mini PC, Synology / fnOS / Unraid NAS, soft router (cross-platform) | **Top pick for home NAS / Linux**: no public IP needed, reliable NAT traversal, same virtual IP for game and dashboard. Friends just join the same mesh network. |
| **Port-forwarding / FRP** *(e.g., SakuraFrp)* | Home NAS / mini PC behind NAT + relay service (or self-hosted FRP) | Hosting at home without asking friends to install a VPN app. **SakuraFrp works smoothly — make sure your tunnel supports `UDP 24642`** (use a separate `8090` tunnel for the dashboard). |
| **Direct Public IP** | Cloud VPS or home broadband with a public IP | Zero extra apps for friends — just enter the IP/domain. Open `24642/udp` (and restrict `8090/tcp` to trusted IPs). |

> **Cross-border UDP tip**: If a VPS dashboard (TCP `8090`) works but game joins time out, `UDP 24642` is likely being dropped by your ISP or local proxy. Bypass the proxy for that IP, or switch to a local VPS / Mesh VPN.

## 6. Advanced & Troubleshooting

<details>
<summary>Persist Intel iGPU mode in Compose</summary>

Add this line to `.env` on Linux:

```env
COMPOSE_FILE=docker-compose.yml:docker-compose.igpu.yml
```

Subsequent `docker compose up -d --build` commands will automatically include the iGPU overlay.

</details>

<details>
<summary>Host watchdog & automatic backups</summary>

Requires Docker, Python 3, and `setsid` on the host (set `COMPOSE_FILE` above first if using iGPU):

```bash
DEPLOY_DIR="$PWD" sh ../supervisor/supervisor-guard.sh
```

Watch the log:

```bash
tail -f supervisor.log
```

Backups are written to `deploy/data/backups/`. For legacy configs, set `BACKUP_DIR=./data/backups` and `MEM_DIR=./data/stardew-mem`.

</details>

<details>
<summary>Optional local wiki data build</summary>

To populate the full in-dashboard encyclopedia, prepare `calendar.json`, `crops.json`, and `fish.json` in `dashboard/data/`, plus extracted `json/`, `tex/`, and `textures.json` from your own game copy (e.g., under `deploy/data/sdv-out/`; back up `calendar.json` first):

```bash
python3 ../dashboard/tools/build_wiki_data.py ./data/sdv-out
```

```bash
docker compose up -d --build
```

</details>

<details>
<summary>Troubleshooting</summary>

- **Dashboard unreachable**: Check `deploy/data/stardew-mem/dashboard.log`; re-run `docker compose up -d` after changing `.env`.
- **`startup_preferences` mount error**: You ran Compose before `./init.sh`, so Docker created an empty directory. Remove that directory and run `./init.sh`.
- **Save fails to load**: Verify there's no extra nested folder inside `deploy/Saves/`, check write permissions, and inspect `deploy/ErrorLogs/SMAPI-latest.txt`.
- **Players can't connect**: Confirm `[autohost]` loaded into the farm, then check firewall / router / FRP rules for **`UDP 24642`**.

</details>

<details>
<summary>Developer build & mod update notes</summary>

Manual image build from the repo root:

```bash
docker build -f deploy/Dockerfile --target runtime -t stardew-watch:latest .
```

For Intel iGPU, change `--target runtime` to `--target igpu` and tag as `stardew-watch:igpu`. Optional `--build-arg` overrides: `BASE_IMAGE`, `VALLEY_SERVER_REPO`, and `VALLEY_SERVER_REF` (default `main`).

Dashboard and secretary code are baked into the image — rebuild with `docker compose up -d --build`. To update a mod, stop the server, back up and move out the old mod folder, restart, and merge your config back.

</details>
