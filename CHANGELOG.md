# Changelog

## v1.0.0 — 2026-12-25

首个开源公开版本（MIT 许可）。

### Highlights

- **All-in-One 多阶段 Docker 部署**：零版权风险本地编译镜像（提供 `runtime` CPU 默认版与 `igpu` Intel 核显加速版双目标），自动从源码构建 `ALOS 1.0.13`、`BlindWhaleFarmer`、`ServerCMD`、`ChatCommand`，并随镜像打包内置 `ConsoleCommands`、`SaveBackup`、`dashboard`、`secretary` 与启动脚本。
- **开箱即用联机与省电（`AUTO_HOST=1` + `ALOS 1.0.13`）**：支持自动创建新农场或载入指定存档；`ALOS 1.0.13` 新增 `minCabins`（对应 `.env` 中的 `STARTING_CABINS=3`）与 `alos.ensure_cabins` 命令，自动补齐起始联机小屋；无人在线自动冻结时间并降帧省电（2 vCPU 纯 CPU 实测空闲仅占 **~11%–12% CPU / ~517 MiB 内存**）。
- **Dashboard v3.0 管理面板**：暖米白纸感 + 四季动态主题色 + 浅/深色切换，支持管理员 / 免密游客双权限。包含实况总览与花钱审批、跨天记忆与规矩、种植计算器与加工 PK、探索速查与互动地图、实时仓库与整理模拟、农场草图沙盒、图鉴与技能精通、聊天记录/日志/备份下载/SMAPI 控制台，并配套原创项目 Logo 与 favicon。
- **双语文档与开源规范**：提供中英文 `README` 与部署指南（含 4 种联机方式对比与跨境 UDP 排查）、客户端模组推荐列表、第三方许可与致谢、`CONTRIBUTING.md` 及 GitHub Actions CI。
