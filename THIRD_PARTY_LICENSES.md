# 第三方许可与致谢

根目录的 [MIT 许可](LICENSE) 适用于本项目原创部分。感谢以下上游项目及贡献者。

| 项目 | 本项目的使用方式与许可 |
| --- | --- |
| [BlindWhaleFarmer（大肥鱼种白饭）](https://github.com/Darianliu23/dsh-stardew-blind-whale-farmer) | AI 房主与游戏交互工具。修改后的源码保留 [MIT 许可](vendor/BlindWhaleFarmer/LICENSE)。 |
| [ALOS](https://github.com/Lixeer/ValleyServer/tree/main/Mods/ALOS) | 无人值守与自动化。修改后的源码保留 [Apache-2.0 许可](vendor/ALOS/LICENSE)。 |
| [ValleyServer](https://github.com/Lixeer/ValleyServer) / [lixeer/valley-server](https://hub.docker.com/r/lixeer/valley-server) | 感谢提供容器运行环境。上游项目代码采用 Apache-2.0，Compose 引用外部镜像。镜像内各组件及游戏内容受各自条款约束。 |
| [SMAPI](https://github.com/Pathoschild/SMAPI) | 模组加载与控制台支持，遵循上游 [LGPL-3.0](https://github.com/Pathoschild/SMAPI/blob/develop/LICENSE.txt)。 |

感谢 [InputMethodFix](https://www.nexusmods.com/stardewvalley/mods/35313)（Nexus #35313）的中文输入支持、[sv-hp-bar](https://github.com/mk-gg/hp-bars) 的战斗提示，以及 SMAPI 团队维护的 [ConsoleCommands](https://smapi.io/) 和 [SaveBackup](https://smapi.io/)。特别感谢 [UIInfoSuite2](https://www.nexusmods.com/stardewvalley/mods/7098)（Nexus #7098 · [GitHub](https://github.com/Annosz/UIInfoSuite2)）的游戏内 HUD，它是网页面板信息设计的核心灵感来源。以上五项仅作[客户端推荐](docs/recommended-client-mods.md)，仓库未随附，许可归各自上游。

## 版权边界

Stardew Valley 的游戏文件、游戏 DLL、美术、地图、音频及提取素材归 ConcernedApe 或相应权利人所有，本仓库不分发这些内容。请使用合法取得的游戏副本进行本地构建。

[星露谷物语 Wiki](https://stardewvalleywiki.com/) 的 CC BY-NC-SA 数据未随仓库分发。使用相关内容时请遵守来源页面标明的署名、非商业使用和相同方式共享要求。本项目 MIT 许可不覆盖这些数据。

## Vibe Coding 声明

本项目大部分代码通过 AI 辅助的 Vibe Coding 方式完成。生成的代码可能存在错误，尤其在自动操作农场和恢复存档时，请先用存档副本验证。
