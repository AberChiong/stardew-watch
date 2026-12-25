#!/bin/sh
# 兜底：supervisor 没在跑就拉起来（crontab 每 2 分钟调用一次）
SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd) || exit 1
. "$SCRIPT_DIR/config.sh"
LOCK=/tmp/stardew-supervisor.lock
if [ -f "$LOCK" ]; then
  pid=$(cat "$LOCK" 2>/dev/null)
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && exit 0
fi
setsid "$SCRIPT_DIR/supervisor.sh" >> "$SUPERVISOR_LOG" 2>&1 < /dev/null &
