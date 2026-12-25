# Intel N100 核显硬渲染方案（VirtualGL + Xvfb）

> 适用场景：跑在 iStoreOS / Linux 软路由（Intel N100 等带 `/dev/dri/renderD128` 的核显主机）上的星露谷专用服务器容器。
> 本方案与 `ALOS 1.0.10+`（现 `1.0.12`）空闲省电模式完全兼容、可叠加生效。

## 1. 原理

原版镜像 `lixeer/valley-server:v26.5` 使用 `Xvfb` 虚拟屏，游戏画面默认走 Mesa `llvmpipe` CPU 软渲染：
- **加装 VirtualGL 3.1.5**（`deploy/Dockerfile.igpu`）并将宿主 `/dev/dri` 透传进容器；
- **启动脚本自动探测**（`deploy/startapp-lab.sh`）：当 `USE_IGPU != 0`、`/dev/dri/renderD128` 存在且 `vglrun` 可用时，自动用 `vglrun -d egl ./StardewModdingAPI` 把 OpenGL 渲染离线交给 N100 核显（`Mesa Intel(R) Graphics (ADL-N)`），再通过 PBO 回读贴回 `Xvfb`，原有 `x11vnc` / `noVNC (5800)` 零改动继续可用；否则自动回退 CPU 软渲染。

> 注意：`vglrun` 必须传 `-d egl`（或 `-d /dev/dri/card0`），直接传 `-d /dev/dri/renderD128` 会报 `Invalid EGL device`。

## 2. 实测数据对比（net / Intel N100，800×600）

| 模式 | 容器 CPU 占用 | N100 核显频率 | 说明 |
|---|---|---|---|
| CPU 软渲染（不限核） | ~292% – 303% | 0 MHz | 吃满近 3 核，高温 |
| CPU 软渲染（限 1.5 核） | ~144% – 157% | 0 MHz | 顶格吃满 |
| **核显硬渲染（满帧 60 FPS）** | **~35% – 52%**（约 0.4 核） | **300 MHz** | 降幅约 6–7 倍 |
| **核显 + ALOS 1.0.10 空闲省电** | **~8.9% – 9.5%**（约 0.09 核） | **0 MHz（休眠）** | 无人时核显也彻底休眠 |

## 3. 正式服部署与切换步骤（已在 net 正式服上线）

1. 在 `net` 上确认当前无人在线（`players=0`）并备份存档：
   ```sh
   docker exec stardew_server python3 /opt/secretary/state_probe.py
   /root/scripts/backup-stardew-saves.sh
   ```
2. 确认镜像 `stardew-valley:igpu` 已存在（如需重编）：
   ```sh
   docker build -f deploy/Dockerfile.igpu -t stardew-valley:igpu deploy
   ```
3. 更新正式服 `docker-compose.yml`（对照 `deploy/docker-compose.example.yml`）：
   - `image: stardew-valley:igpu`
   - 新增 `devices: ["/dev/dri:/dev/dri"]`
   - `environment` 新增 `USE_IGPU=1`
   - 同步新的 `deploy/startapp-lab.sh`
4. 重建容器并验收：
   ```sh
   docker compose up -d --force-recreate
   ```

## 4. 秒级回滚方法

- **方法 A（环境变量关闭）**：在 `docker-compose.yml` 把 `USE_IGPU=1` 改成 `USE_IGPU=0`，执行 `docker compose up -d` 立即退回 CPU 软渲染。
- **方法 B（换回原镜像）**：把 `image:` 改回 `lixeer/valley-server:v26.5` 并去掉 `devices`，执行 `docker compose up -d` 即可完全还原。
