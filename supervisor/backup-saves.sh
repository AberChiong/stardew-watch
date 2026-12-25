#!/bin/sh
# 星露谷存档定时备份：打快照 + gzip 完整性校验 + 只保留最近 N 份
# 用法：backup-saves.sh [keep]   默认保留 40 份；任何失败都写日志并退出非 0
set -u
SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd) || exit 1
. "$SCRIPT_DIR/config.sh"
D=$DEPLOY_DIR
BK=$BACKUP_DIR
KEEP=${1:-${BACKUP_KEEP:-40}}
LOG=${BACKUP_LOG:-$DEPLOY_DIR/backup.log}
case "$KEEP" in
    *[!0-9]*|0*) echo "BACKUP_KEEP 必须是正整数（无前导零）" >&2; exit 1 ;;
esac

mkdir -p "$BK"
TS=$(date +%Y%m%d-%H%M%S)
OUT="$BK/stardew-saves-$TS.tgz"

if [ ! -d "$D/Saves" ]; then
    echo "[$(date '+%F %T')] 备份失败：找不到 $D/Saves" >> "$LOG"
    exit 1
fi

if ! tar czf "$OUT" -C "$D" Saves 2>/dev/null; then
    echo "[$(date '+%F %T')] 备份失败：tar 出错" >> "$LOG"
    rm -f "$OUT"
    exit 1
fi

if gzip -t "$OUT" 2>/dev/null; then
    SZ=$(ls -l "$OUT" | awk '{print $5}')
    echo "[$(date '+%F %T')] 备份成功 $OUT ($SZ 字节)" >> "$LOG"
else
    echo "[$(date '+%F %T')] 备份损坏，已删除 $OUT" >> "$LOG"
    rm -f "$OUT"
    exit 1
fi

# 轮转：按时间倒序保留最近 KEEP 份
ls -1t "$BK"/stardew-saves-*.tgz 2>/dev/null | tail -n +$((KEEP + 1)) | while read -r f; do
    rm -f "$f"
done
exit 0
