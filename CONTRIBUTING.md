# 参与贡献

欢迎提交问题、文档修正和代码改进。报告问题时请附游戏、SMAPI 和模组版本、复现步骤、预期行为及脱敏日志。提交 PR 时请说明改动原因和验证结果，修复缺陷时尽量补上回归测试。

## 本地检查

在仓库根目录使用 Bash、Python 3.12 和 Node.js 22。建议在 Python 虚拟环境中执行：

```bash
python3 -m pip install PyYAML
bash tools/check.sh
```

脚本运行无需本地图鉴数据的单元测试，以及 JavaScript、Shell、Python 和 YAML 语法检查。测试需要监听本地端口。备齐[图鉴数据](docs/quick-start.md)后，可用 `python3 -m unittest discover -s dashboard/tests` 运行完整套件。

修改部署配置时，请用 Docker Compose v2 验证两种模式：

```bash
cd deploy
./init.sh
docker compose config -q
docker compose -f docker-compose.yml -f docker-compose.igpu.yml config -q
```

提交前检查 `git diff --cached`。请移除密钥、内网地址、个人路径、玩家名和存档，勿提交游戏 DLL、提取素材或 Wiki 数据。引入第三方代码时注明出处并保留许可，详见[第三方声明](THIRD_PARTY_LICENSES.md)。
