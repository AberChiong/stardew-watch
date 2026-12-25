# vendor/ — 修改过的第三方 Mod 源码

这里收录本项目修改过的开源 Mod 源码；未修改的依赖在 `deploy/Dockerfile` 构建阶段自动从上游源码拉取或从基础镜像复制。编译产物（`.dll`）不进 Git。

**红线：游戏本体（`Stardew Valley.dll`、`Content/` 等 ConcernedApe 版权物）永远不要提交进本仓库**，包括 `refs/` 目录。所有构建均在 `deploy/Dockerfile` 的多阶段容器内完成。

## BlindWhaleFarmer/（MIT）

- 上游：https://github.com/Darianliu23/dsh-stardew-blind-whale-farmer
- 说明：只收录 Mod 源码（`BlindWhaleFarmer/` + `Directory.Build.props` + `LICENSE` + `README.md`）。
- 构建：由 `deploy/Dockerfile` 的 `modbuilder` 阶段自动使用 `dotnet/sdk:8.0` 编译并打包至 `/opt/default-mods/BlindWhaleFarmer/`。

## ALOS/（Apache-2.0，来自 Lixeer/ValleyServer）

- 上游：https://github.com/Lixeer/ValleyServer（Apache-2.0）
- 主要改动（至 `1.0.13`）：
  - 修复玩家发送无空格中文消息时的 `IndexOutOfRangeException`；
  - 新增无人空闲省电模式（`idlePowerSave`）；
  - 新增 `minCabins` 自动补齐联机小屋及 `alos.ensure_cabins` 控制台命令；
  - 支持 `sleepLocationMode` 自动睡觉目的地选择。
- 构建：由 `deploy/Dockerfile` 的 `modbuilder` 阶段自动编译并打包至 `/opt/default-mods/ALOS/`。

## 未收录的构建期依赖

| 组件 | 来源 | 获取方式 |
| --- | --- | --- |
| ServerCMD / ChatCommand | [Lixeer/ValleyServer](https://github.com/Lixeer/ValleyServer)（Apache-2.0） | `deploy/Dockerfile` 构建时稀疏克隆源码并编译 |
| ConsoleCommands / SaveBackup | [SMAPI](https://github.com/Pathoschild/SMAPI) 官方 | 构建时从基础镜像 `lixeer/valley-server:v26.5` 复制 |
| SMAPI | [smapi.io](https://smapi.io/) | 基础镜像内置 |
| Stardew Valley 本体 | ConcernedApe | 基础镜像内置，版权物，不入库 |
