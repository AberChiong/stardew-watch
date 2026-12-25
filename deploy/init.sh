#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077

mkdir -p Mods Saves ErrorLogs data/stardew-mem data/backups
for file in .env startup_preferences; do
    if [[ ! -e "$file" && ! -L "$file" ]]; then
        cp "$file.example" "$file"
    fi
done

cat <<'NEXT'
初始化完成。
1. 编辑 .env，设置 DASHBOARD_PASSWORD 并更换 VNC_PASSWORD。
2. 在 deploy 目录运行 docker compose up -d --build。
3. 等待自动开档，访问 http://localhost:8090 查看面板。
NEXT
