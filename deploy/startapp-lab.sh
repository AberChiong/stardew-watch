#!/bin/bash
set -e
export DEEPSEEK_API_KEY="${DEEPSEEK_API_KEY:-${LLM_API_KEY:-}}"
cd "/content/Stardew Valley"
STATE=/root/.config/StardewValley
PREFS=$STATE/startup_preferences
LOGDIR=$STATE/ErrorLogs
SAVES=$STATE/Saves
mkdir -p Mods "$SAVES" "$LOGDIR" "$STATE/.smapi/mod-data/darian.blindwhalefarmer"

for source in /opt/default-mods/*; do
  dest="Mods/${source##*/}"
  if [[ ! -e "$dest" && ! -L "$dest" ]]; then
    cp -R "$source" "$dest"
  fi
done
# CommandWebUI 会抢占控制台。重复安装时保留之前移出的副本。
if [[ -e Mods/CommandWebUI || -L Mods/CommandWebUI ]]; then
  mkdir -p Mods.disabled
  mv -T --backup=numbered Mods/CommandWebUI Mods.disabled/CommandWebUI
fi

python3 - <<'CONFIG'
import json
import os
from pathlib import Path

def initialize(mod, config):
    try:
        with (Path("Mods") / mod / "config.json").open("x") as f:
            json.dump(config, f, indent=2)
            f.write("\n")
    except FileExistsError:
        pass

try:
    cabins = int(os.getenv("STARTING_CABINS", "3"))
except ValueError:
    cabins = 3

initialize("ALOS", {
    "minCabins": max(0, min(7, cabins)),
    "idlePowerSave": True, "idlePowerSaveDelaySeconds": 15,
    "idleTickMs": 100, "idleDrawEveryTicks": 20, "festivalsOn": True,
    "timeOfDayToSleep": 2200, "sleepLocationMode": "nearest",
})
url = (os.getenv("LLM_API_URL") or os.getenv("OPENAI_BASE_URL")
       or "https://api.deepseek.com").rstrip("/")
suffix = "/chat/completions"
if url.endswith(suffix):
    url = url[:-len(suffix)]
initialize("BlindWhaleFarmer", {
    "ApiKey": "", "BaseUrl": url, "Model": os.getenv("LLM_MODEL") or "deepseek-v4-flash",
    "EnableMcp": True, "McpCanStartAi": True, "McpPort": 18080,
})
CONFIG

# 单文件挂载必须保留原 inode。
input=$PREFS
[[ -s "$input" ]] || input=/opt/default-startup_preferences
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
sed 's#<pauseWhenOutOfFocus>[^<]*#<pauseWhenOutOfFocus>false#g; s#<languageCode>[^<]*#<languageCode>zh#g' "$input" > "$tmp"
cat "$tmp" > "$PREFS"
rm -f "$tmp"
trap - EXIT

auto_host() {
  local deadline=$((SECONDS + 120)) save=${SAVE_NAME:-} info
  echo "[autohost] Waiting for SMAPI"
  until grep -Fq "Type 'help' for help" "$LOGDIR/SMAPI-latest.txt" 2>/dev/null; do
    if (( SECONDS >= deadline )); then
      echo "[autohost] SMAPI not ready after 120s, skipping auto-host"
      return
    fi
    sleep 1
  done
  echo "[autohost] Setting multiplayer mode 2"
  echo 'servercmd.set_multiplayermode 2' > /tmp/smapi-console
  if [[ -z "$save" || "$save" == */* || "$save" == . || "$save" == .. || ! -d "$SAVES/$save" ]]; then
    save=
    for info in "$SAVES"/*/SaveGameInfo; do
      [[ -f "$info" ]] || continue
      save=${info%/*}
      save=${save##*/}
      break
    done
  fi
  if [[ -n "$save" ]]; then
    [[ "$save" != *[[:cntrl:]]* && "$save" != *'"'* ]] || { echo "[autohost] Invalid save name"; return; }
    echo "[autohost] Loading save $save"
    if [[ "$save" == *" "* ]]; then save="\"$save\""; fi
    printf 'servercmd.load_save %s\n' "$save" > /tmp/smapi-console
  else
    echo "[autohost] Creating new save"
    echo 'servercmd.new_save' > /tmp/smapi-console
  fi
}

rm -f /tmp/.X99-lock
ln -sf "/usr/share/zoneinfo/${TZ:-Asia/Shanghai}" /etc/localtime

Xvfb :99 -screen 0 800x600x24 -ac +extension GLX +extension RANDR +render -noreset -core &
export DISPLAY=:99
sleep 3
openbox-session &

x11vnc -display :99 -forever -shared -passwd "${VNC_PASSWORD:-stardew}" -rfbport 5900 -noxdamage -bg 2>&1
websockify --web=/usr/share/novnc/ 5800 localhost:5900 &
sleep 3
export DISPLAY=:99

# SMAPI 直接以读写模式打开 FIFO，单次写入结束后仍能继续接收命令。
rm -f /tmp/smapi-console
mkfifo /tmp/smapi-console

# 上一轮 SMAPI 日志改名归档：秘书的聊天抓取靠它把没来得及抓的行读回来。
# 不用 SMAPI- 前缀，避免被 SMAPI 自己的日志清理规则删掉。
if [ -s "$LOGDIR/SMAPI-latest.txt" ]; then
  mv "$LOGDIR/SMAPI-latest.txt" "$LOGDIR/chat-src-$(date +%Y%m%d-%H%M%S).txt"
fi

if [[ ${AUTO_HOST:-1} == 1 ]]; then
  auto_host &
fi

# 管理面板（后台，日志写进持久化目录）
( cd /opt/dashboard && python3 server.py >> /stardew-mem/dashboard.log 2>&1 & )

if [ "${USE_IGPU:-0}" != "0" ] && [ -e /dev/dri/renderD128 ] && command -v vglrun >/dev/null 2>&1; then
  echo "[startapp] iGPU mode enabled: vglrun -d egl"
  exec vglrun -d egl ./StardewModdingAPI <>/tmp/smapi-console
else
  echo "[startapp] CPU software render mode (USE_IGPU=${USE_IGPU:-0})"
  exec ./StardewModdingAPI <>/tmp/smapi-console
fi
