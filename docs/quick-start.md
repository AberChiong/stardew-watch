# 部署指南（Debian 13 x86_64 实测）

> **简体中文** · [English](quick-start.en.md)

默认镜像 `lixeer/valley-server:v26.5` 仅提供 **`linux/amd64`（x86_64）** 架构，不支持 ARM64 原生运行。推荐 x86 NAS、N100 小主机、闲置旧电脑或云服务器（至少 **2 vCPU**）。

- **纯 CPU 实测**（2 vCPU / 8 GB）：进世界 ~180% CPU，ALOS 无人省电稳定后降至 **~11%–12% CPU / ~517 MiB 内存**（`24642/udp` 正常监听）。
- **Intel 核显**更流畅，第 3 步改用核显启动命令即可。
- 请限制 `8090`（面板）、`5800` / `5900`（VNC）的访问来源，**不要裸奔暴露到公网**。

## 1. 安装 Docker（已有可跳过）

安装 Docker：

```bash
curl -fsSL https://get.docker.com | sudo sh
```

把当前用户加入 `docker` 组（执行后**断开 SSH 重连**或重新登录）：

```bash
sudo usermod -aG docker $USER
```

检查版本，能看到 Docker 服务端和 Compose v2 版本就对了：

```bash
docker version
```

```bash
docker compose version
```

## 2. 初始化与配置 `.env`

拉取仓库：

```bash
git clone https://github.com/AberChiong/stardew-watch.git
```

初始化部署目录（只创建目录和缺失文件，可重复执行）：

```bash
cd stardew-watch/deploy && ./init.sh
```

编辑环境变量：

```bash
nano .env
```

常用变量速查：

| 变量 | 说明 |
| --- | --- |
| `DASHBOARD_PASSWORD` | **必填**，留空面板不会启动 |
| `VNC_PASSWORD` | **必填**，务必改掉默认值 |
| `LLM_API_KEY` | 开启 AI 房主时填写 |
| `LLM_MODEL` / `OPENAI_BASE_URL` | 默认 `deepseek-v4-flash`；也可改用 `LLM_API_URL` 填完整接口地址 |
| `AUTO_HOST` / `STARTING_CABINS` | 默认 `1` / `3`（自动建档/读档，并补齐 3 间联机小屋；设 `0` 关闭） |

> 如果以后要换模型或接口地址，记得同步修改已生成的 `deploy/Mods/BlindWhaleFarmer/config.json`。

## 3. 构建并启动

默认 CPU 软件渲染：

```bash
docker compose up -d --build
```

带 Intel 核显的 Linux 主机（确认存在 `/dev/dri/renderD128`）改用：

```bash
docker compose -f docker-compose.yml -f docker-compose.igpu.yml up -d --build
```

### 检查是否开服成功

看容器状态：

```bash
docker compose ps
```

看最近日志（确认加载了 6 个 Mod 以及 `[autohost]`）：

```bash
docker compose logs --tail=80 stardew
```

测面板是否活了（未登录返回 `302`、已登录返回 `200`）：

```bash
curl -sI http://localhost:8090/
```

> 首次启动出现 4 条 `WARN cannot load data/*.json` **完全正常**，只是没放本地图鉴数据，不影响开服和监控。

## 4. 替换成自己的存档

想自选地图、起农场名或搬老存档，先在本机合作模式建好档睡一晚保存，然后：

**1. 停服**

```bash
docker compose stop stardew
```

**2. 拷存档**：把整个农场目录复制到 `deploy/Saves/<存档目录名>/`（确认里面有 `SaveGameInfo` 和同名存档文件）。
- Windows：`%APPDATA%\StardewValley\Saves`
- macOS / Linux：`~/.config/StardewValley/Saves/`

**3. 改 `.env`**：填入 `SAVE_NAME=<存档目录名>`（保留数字后缀）；不想自动加小屋就把 `STARTING_CABINS=0`。

```bash
nano .env
```

**4. 重建生效**（只覆盖同名存档时用 `docker compose restart stardew` 也行）

```bash
docker compose up -d --force-recreate stardew
```

<details>
<summary>小屋数量进阶说明（ALOS 1.0.13）</summary>

`STARTING_CABINS` 仅在首次生成 `deploy/Mods/ALOS/config.json` 时生效。之后要改，请直接编辑该文件里的 `minCabins`（0–7）。

也可以在 SMAPI 控制台直接操作：
- `alos.ensure_cabins`：查看当前小屋数
- `alos.ensure_cabins 3`：立即补到 3 间（不会改写配置；空地不够时会尝试清理杂物和非果树地形）

</details>

## 5. 联机方式怎么选

进游戏点 **合作模式 → 加入局域网游戏**，填对应地址即可。面板地址是 `http://<服务器IP>:8090`；如需手动开服，浏览器开 `http://<服务器IP>:5800/vnc.html`。

| 方式 | 载体 | 适配场景 |
| --- | --- | --- |
| **UU 云联机等联机工具**（玩家门槛最低） | Windows Docker Desktop，或开启**镜像网络模式**的 WSL2（宿主机可直接跑 UU 客户端） | 房主用 Windows 主机挂服、希望朋友**零网络配置**直接进房；Linux/NAS 跑不了客户端则选下面方案 |
| **异地组网**（Tailscale / EasyTier / ZeroTier / 蒲公英） | Linux 小主机、飞牛/群晖/Unraid 等 NAS、软路由（全平台通用） | **家用 NAS / Linux 机器最推荐**：免公网 IP、穿墙稳，游戏与面板共用虚拟 IP；朋友装个客户端进同组网即可 |
| **内网穿透（推荐樱花穿透 SakuraFrp 等）** | 家里无公网 IP 的 NAS / 小主机 + 穿透服务（或自建 FRP） | 不想让朋友装组网软件、又想在家里挂服；**实测樱花穿透很顺手，记得选支持 `UDP 24642` 转发的节点**（面板另开 `8090` 隧道） |
| **公网 IP 直连** | 国内云服务器（VPS），或带公网 IP 的家宽路由器 | 朋友不用装任何工具，填 IP/域名就能进；放行 `24642/udp`（面板 `8090/tcp` 建议限制来源） |

> **跨境 UDP 提醒**：海外 VPS 面板（TCP `8090`）能打开但游戏连不上，通常是跨国 `UDP 24642` 被运营商 QoS 或本地代理拦截。让代理规则直连该 IP，仍不稳定就换国内机或改走异地组网。

## 6. 进阶功能与排错（按需展开）

<details>
<summary>Intel 核显持久化配置</summary>

在 Linux 主机的 `.env` 里加一行：

```env
COMPOSE_FILE=docker-compose.yml:docker-compose.igpu.yml
```

之后直接跑 `docker compose up -d --build` 都会自动带上核显配置。

</details>

<details>
<summary>自动值守与定时备份</summary>

宿主机需有 Docker、Python 3 和 `setsid`（核显部署先配置上面的 `COMPOSE_FILE`）：

```bash
DEPLOY_DIR="$PWD" sh ../supervisor/supervisor-guard.sh
```

查看值守日志：

```bash
tail -f supervisor.log
```

备份默认写入 `deploy/data/backups/`。若沿用旧配置，把 `BACKUP_DIR` 设为 `./data/backups`、`MEM_DIR` 设为 `./data/stardew-mem`。

</details>

<details>
<summary>本地 Wiki 图鉴构建</summary>

如需面板内的完整中文图鉴，请自行准备 `dashboard/data/` 下的 `calendar.json`、`crops.json`、`fish.json`，以及从自有正版游戏提取的 `json/`、`tex/`、`textures.json`（假设放在 `deploy/data/sdv-out/`，先备份日历文件）：

```bash
python3 ../dashboard/tools/build_wiki_data.py ./data/sdv-out
```

```bash
docker compose up -d --build
```

</details>

<details>
<summary>常见问题排查</summary>

- **面板打不开**：查看 `deploy/data/stardew-mem/dashboard.log`；改完密码记得重跑 `docker compose up -d`。
- **启动报 `startup_preferences` 文件类型错误**：说明首次运行前没执行 `./init.sh`，Docker 把它误建成了空目录；移走这个空目录后重新 `./init.sh`。
- **存档加载失败**：检查 `deploy/Saves/` 里有没有多套一层文件夹、权限是否可写，以及 `deploy/ErrorLogs/SMAPI-latest.txt`。
- **游戏连不上**：先确认 `[autohost]` 已进入农场，再逐段排查防火墙 / 路由器 / 穿透节点是否放行了 **`UDP 24642`**。

</details>

<details>
<summary>开发者构建与模组更新说明</summary>

从仓库根目录手动构建：

```bash
docker build -f deploy/Dockerfile --target runtime -t stardew-watch:latest .
```

核显版把 `--target runtime` 改为 `--target igpu`，标签改为 `stardew-watch:igpu`。支持 `--build-arg` 覆盖 `BASE_IMAGE`、`VALLEY_SERVER_REPO`、`VALLEY_SERVER_REF`（默认 `main`）。

面板和秘书代码随镜像发布，改完在 `deploy/` 重跑 `docker compose up -d --build`。更新模组时先停服并备份移出旧目录，启动后再合并自己的配置。

</details>
