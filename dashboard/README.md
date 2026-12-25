# Stardew 农场管理仪表盘 v3.0

Python 3.12 标准库实现的单页管理后台（5 大板块：**实况 / 记忆 / 图鉴 / 规划 / 运维**），运行在游戏容器内。

> 注：`dashboard/data/`（`wiki.json` / `calendar.json` 等）与 `dashboard/static/img/`（提取的物品图集与地图素材）由 `dashboard/tools/build_wiki_data.py` 本地生成，**不入 Git 仓库**。

## 运行

```
DASHBOARD_PASSWORD=你的密码 python3 dashboard/server.py
```

监听 `0.0.0.0:8090`。没有设置 `DASHBOARD_PASSWORD` 时服务拒绝启动并打印错误。

## 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DASHBOARD_PASSWORD` | 无（必填） | 登录密码 |
| `MCP_URL` | `http://127.0.0.1:18080/mcp` | 游戏 MCP 地址，`/settings` 取同一主机端口 |
| `MEM_DIR` | `/stardew-mem` | 秘书写入的记忆、聊天记录目录 |
| `BACKUP_DIR` | `/stardew-mem/backups` | 存档备份目录 |
| `SMAPI_LOG` | `/root/.config/StardewValley/ErrorLogs/SMAPI-latest.txt` | SMAPI 日志 |
| `MOD_LOG_DIR` | `/content/Stardew Valley/Mods/BlindWhaleFarmer/logs` | Mod transcript 目录 |
| `FIFO` | `/tmp/smapi-console` | 游戏控制台 FIFO |
| `DASHBOARD_HOST` / `DASHBOARD_PORT` | `0.0.0.0` / `8090` | 监听地址（可选） |

## 认证

`POST /api/login` 校验密码后设置 `HttpOnly`、`SameSite=Strict` 的会话 cookie。令牌是随机值，保存在内存中，重启后失效。每个 IP 每分钟最多 5 次登录尝试。未登录访问 `/` 会显示登录页。

## 接口

除 `/api/login` 外都需要登录。错误统一返回 `{"ok":false,"error":"..."}`。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/login` | `{"password":"..."}` |
| POST | `/api/logout` | 退出 |
| GET | `/api/health` | 版本、运行时长 |
| GET | `/api/state` | 游戏状态，缓存 25 秒。MCP 失败时返回 HTTP 200 加 `ok:false` 和原始错误文本。`?force=1` 跳过缓存 |
| POST | `/api/ai` | `{"on":true\|false}`，通过 FIFO 发送 `dsai_start` / `dsai_stop` |
| GET / POST | `/api/chat` | GET `?date=YYYY-MM-DD` 读聊天记录；POST `{"text":"..."}` 通过 MCP `say` 发言 |
| POST | `/api/console` | `{"cmd":"..."}` 写入 FIFO 并回显 SMAPI 回复 |
| POST | `/api/reload` | 重载存档（序列：`set_multiplayermode 2` + `load_save`） |
| GET / POST | `/api/sl` | 快速 SL 槽位读取、保存（含保底档）、读档、删除 |
| GET / POST | `/api/settings` | 读/写住宿模式、跟屁虫、花钱门槛与今日 Token 账本 |
| GET | `/api/calendar?season=春` | 节日攻略、生日、当季作物与鱼 |
| GET | `/api/wiki` / `/api/wiki/progress` | 全量中文图鉴与存档角色收集进度 |
| GET / POST | `/api/memory` / `/api/memory/edit` | 记忆读取、界面直编与热注入 |
| POST | `/api/memory/summarize` / `weekly` | 触发记忆总结 / 每周大整理 |
| GET / POST | `/api/farm-map` / `/api/chest-rules` / `/api/organize-chests` | 农场地图快照、实时仓库 13 大类规则与整理预览/执行 |
| GET / POST | `/api/farm-drafts` / `/api/farm-drafts/delete` | 农场草图沙盒 CRUD（最多 20 份） |
| GET | `/api/thoughts?limit=30` | 最新 transcript 解析的 AI 动态流 |
| GET | `/api/logs?name=smapi\|supervisor\|secretary\|dashboard` | 四路运行日志尾部 |
| GET | `/api/backups` | 备份列表（只读） |

## 手工恢复备份

仪表盘提供「快速 SL」槽位热切存档；完整 `.tgz` 历史备份恢复仍需手工操作：

1. 在宿主机停止游戏服务（或先用控制台 `save`，再停容器）。
2. 找到 `BACKUP_DIR` 里要用的 `stardew-saves-YYYYMMDD-HHMMSS.tgz`。
3. 先把当前存档目录另存一份，再按备份内的相对路径解压覆盖。
4. 重新启动服务，用 `ServerCMD.load_save <存档名>` 载入。

## 文件

- `server.py`：HTTP 服务、认证、路由（`VERSION = "3.0"`）
- `parse.py`：纯函数解析，单元测试覆盖
- `sources.py`：MCP 客户端、FIFO 写入、存档/规则/草图读写
- `static/`：前端（`app.js` / `wiki.js` / `planner.js` / `farm_canvas.js` / `farm_draft.js` / `style.css` / `index.html`）
- `tools/`：`build_wiki_data.py`（提取游戏数据与图集）
- `data/`：静态日历、作物、鱼与图鉴数据（不入库）

## 测试

```
python3 -m unittest discover -s dashboard/tests -v
```
