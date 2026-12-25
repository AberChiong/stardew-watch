#!/bin/sh
# 星露谷值守调度器 v1.1（supervisor）
#  职责：
#   1) 保证容器在跑（挂了就 docker compose up -d）
#   2) 容器起来后自动开服：等 MCP 就绪 -> set_multiplayermode 2 -> load_save -> 校验进入世界且 24642 在听
#   3) 值守循环：有人上线启动 AI、人走光停 AI（世界由 ALOS 冻结）
#   4) 卡死自愈：卡在界面 -> 停 AI + close_menu + 启 AI；时间不动 -> 重启 AI
#   5) 记忆秘书：每轮旁听聊天日志；玩家下线时触发记忆总结（secretary/secretary.py）
#   6) 网页面板：进程挂了自动拉起（8090）
#  用法：通过 supervisor-guard.sh 启动，日志写入 SUPERVISOR_LOG
#  开机自启：/etc/rc.local 调用；crontab 每 2 分钟兜底检测

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd) || exit 1
. "$SCRIPT_DIR/config.sh"
C=${CONTAINER_NAME:-stardew_server}
SAVE=${SAVE_NAME:-}
PROBE=/opt/secretary/state_probe.py
SEC=/opt/secretary/secretary.py
INTERVAL=10
LOCK=/tmp/stardew-supervisor.lock

BACKUP_SCRIPT=${BACKUP_SCRIPT:-$SCRIPT_DIR/backup-saves.sh}

log() { echo "$(date '+%F %T') $*"; }
# 存档快照：容器重建/重启前务必先备份（用户明确要求：存档比功能重要）
backup_saves() {
  if [ -x "$BACKUP_SCRIPT" ]; then
    if "$BACKUP_SCRIPT"; then
      log "存档已快照（$BACKUP_DIR）"
    else
      log "警告：存档快照失败，请检查备份日志"
    fi
  else
    log "警告：备份脚本不存在，跳过快照"
  fi
}

console() { docker exec "$C" sh -c 'echo "$1" > /tmp/smapi-console' sh "$1" 2>/dev/null; }
mcp()     { docker exec "$C" python3 /opt/secretary/mcp2.py "$1" "${2:-{\}}" 2>/dev/null; }
probe()   { docker exec "$C" python3 "$PROBE" 2>/dev/null; }
sec()     { docker exec "$C" python3 "$SEC" "$1" 2>/dev/null; }

# 网页面板（8090）挂在容器里：进程不在了就拉起来。从环境变量读取密码。
ensure_dashboard() {
  # 注意 [p] 写法：pgrep -f 会匹配到自己这条 sh -c 命令行，不这么写永远 rc=0
  if docker exec "$C" sh -c 'pgrep -f "[p]ython3 server\.py" >/dev/null 2>&1'; then return 0; fi
  log "面板没在跑 -> 拉起（8090）"
  set -- docker exec -d
  if [ -n "${DASHBOARD_PASSWORD:-}" ]; then
    set -- "$@" -e DASHBOARD_PASSWORD
  fi
  "$@" "$C" sh -c 'cd /opt/dashboard && python3 server.py >> /stardew-mem/dashboard.log 2>&1'
}

container_running() { [ "$(docker inspect -f '{{.State.Running}}' "$C" 2>/dev/null)" = "true" ]; }
# 必须在容器内看！宿主机 netstat 看到的是 docker-proxy 发布的端口，容器起来就有，不代表游戏在联机
hosting() { docker exec "$C" sh -c "netstat -an 2>/dev/null | grep -q ':24642'" 2>/dev/null; }
# 真的进世界了（时间行形如 time=06:10）
in_world() { echo "$1" | grep -q 'time=[0-9][0-9]:[0-9][0-9]'; }

ensure_container() {
  if ! container_running; then
    log "容器没在跑 -> docker compose up -d（先备份存档）"
    backup_saves
    docker compose up -d >/dev/null 2>&1
    return 1
  fi
  return 0
}

wait_mcp() {  # 等 MCP 能应答（最多 6 分钟）
  i=0
  while [ "$i" -lt 72 ]; do
    if [ -n "$(probe)" ]; then
      return 0
    fi
    sleep 5; i=$((i + 1))
  done
  return 1
}

cstarted() { docker inspect -f '{{.State.StartedAt}}' "$C" 2>/dev/null; }

# 等真正进世界（最多 90 秒）；返回 0=成功 1=超时 2=等的过程里容器重启过
wait_world() {
  t0=$(cstarted)
  i=0
  while [ "$i" -lt 9 ]; do
    line=$(probe)
    if in_world "$line" && hosting; then return 0; fi
    if [ "$(cstarted)" != "$t0" ]; then
      log "等待进世界时容器重启过 -> 立刻重新开服"
      return 2
    fi
    sleep 10; i=$((i + 1))
  done
  return 1
}

boot_world() {  # 把世界开成联机服并读档（最多 4 轮，容器中途重启会立刻重来）
  if [ -z "$SAVE" ]; then
    for dir in "$DEPLOY_DIR"/Saves/*; do
      [ -d "$dir" ] || continue
      name=${dir##*/}
      if [ -f "$dir/SaveGameInfo" ] || [ -f "$dir/$name" ]; then
        SAVE=$name
        break
      fi
    done
    if [ -z "$SAVE" ]; then
      log "在 $DEPLOY_DIR/Saves 未找到有效存档，请放入存档或设置 SAVE_NAME"
      return 1
    fi
  fi
  n=0
  while [ "$n" -lt 4 ]; do
    n=$((n + 1))
    log "开服（第 $n 次）：set_multiplayermode 2 + load_save $SAVE"
    console "ServerCMD.set_multiplayermode 2"
    sleep 8
    console "ServerCMD.load_save $SAVE"
    wait_world
    case $? in
      0) log "开服成功：已进世界且 24642 在听"; return 0 ;;
      2) sleep 15; continue ;;
      *) log "第 $n 次没成功（容器内没有 24642 或没进世界），重来" ;;
    esac
    sleep 10
  done
  log "开服失败（4 次），60 秒后再试"
  sleep 60
  return 1
}

# ---- 单实例保护 ----
if [ -f "$LOCK" ]; then
  oldpid=$(cat "$LOCK" 2>/dev/null)
  if [ -n "$oldpid" ] && kill -0 "$oldpid" 2>/dev/null; then
    echo "已经在跑（pid $oldpid），退出" >&2
    exit 0
  fi
fi
echo $$ > "$LOCK"

log "=== supervisor v1.7 启动 (pid $$) ==="

needs_boot=1; offline=0
last_time=""; stuck=0; last_fest=0; last_gameday=""

while true; do
  if ! ensure_container; then
    log "等容器起来"
    sleep 20
    wait_mcp || { log "MCP 6 分钟没就绪，继续等"; continue; }
    needs_boot=1
  fi

  line=$(probe)
  if [ -z "$line" ]; then
    log "MCP 还没就绪（游戏加载中）"
    needs_boot=1
    sleep "$INTERVAL"
    continue
  fi

  # ---- 开服 / 恢复 ----
  if ! in_world "$line" || ! hosting; then
    offline=$((offline + 1))
    if [ "$needs_boot" = "1" ]; then
      boot_world && needs_boot=0
      offline=0
      sleep 30
      continue
    elif [ "$offline" -ge 2 ]; then
      # 连续两次看不到世界才重开：掉线瞬间如果是切场景/过日，重开会把在线玩家全踢掉
      log "世界掉线了（连续 ${offline} 次：不在世界里或 24642 没了）-> 重新开服"
      needs_boot=1
      sleep 10
      continue
    else
      log "世界看起来掉线（第 ${offline} 次），先等一轮确认（避免切场景/过日误判）"
      sleep 10
      continue
    fi
  fi
  needs_boot=0
  offline=0

  # ---- 记忆秘书：旁听聊天日志（有新行时会在 supervisor.log 里报一条）----
  sec tail

  # ---- 网页面板：挂了就拉起来（面板跑在容器内，从环境变量读取密码）----
  ensure_dashboard

  # ---- 值守逻辑 ----
  players=$(echo "$line" | sed -n 's/.*players=\([0-9]\).*/\1/p')
  ai=$(echo "$line"      | sed -n 's/.*ai=\([0-9]\).*/\1/p')
  tm=$(echo "$line"      | sed -n 's/.*time=\([^ ]*\).*/\1/p')
  day=$(echo "$line"     | sed -n 's/.*day=\([^ ]*\).*/\1/p')
  menu=$(echo "$line"    | sed -n 's/.*menu=\([0-9]\).*/\1/p')
  fest=$(echo "$line"    | sed -n 's/.*fest=\([0-9]\).*/\1/p')
  season=$(echo "$line"  | sed -n 's/.*season=\([^ ]*\).*/\1/p')

  # ---- 玩家刚发了新聊天 -> 静默 30 秒防抖后后台刷新记忆并热注入（约 1 分钟内生效）----
  CHAT_DIRTY=$MEM_DIR/.chat_dirty
  if [ -f "$CHAT_DIRTY" ] && [ "$menu" = "0" ]; then
    dirty_ts=$(cat "$CHAT_DIRTY" 2>/dev/null)
    case "$dirty_ts" in
      ''|*[!0-9]*) dirty_ts=0 ;;
    esac
    now_ts=$(date +%s)
    if [ "$dirty_ts" -gt 0 ] && [ $((now_ts - dirty_ts)) -ge 30 ]; then
      rm -f "$CHAT_DIRTY"
      log "检测到玩家新聊天（静默 ≥30s）-> 后台即时刷新记忆"
      ( sec summarize ) >> "$MEM_DIR/secretary.log" 2>&1 &
    fi
  fi

  # ---- 游戏换天：哪怕玩家在线，每睡一觉换新一天后（结算界面关掉 menu=0）后台轻量刷新一次记忆，
  #      及时清掉前一天已经做完或过期的一次性指令，不打断游玩。
  if [ -n "$season" ] && [ -n "$day" ]; then
    cur_gameday="${season}${day}"
    if [ -z "$last_gameday" ]; then
      last_gameday="$cur_gameday"
    elif [ "$cur_gameday" != "$last_gameday" ] && [ "$menu" = "0" ]; then
      log "游戏换天（${last_gameday} -> ${cur_gameday}）-> 后台刷新记忆"
      last_gameday="$cur_gameday"
      ( sleep 8; sec summarize ) >> "$MEM_DIR/secretary.log" 2>&1 &
    fi
  fi

  # ---- 每周日 03:00 之后，趁没人、AI 停着，做一次记忆大扫除（去重 / 清过期 / 合并同类）。
  #      频率由 secretary 自己用 memory/.last_weekly 控制，一周只跑一次。
  if [ "$players" = "0" ] && [ "$ai" = "0" ] && [ "$(date +%w)" = "0" ] && [ "$(date +%H)" -ge 3 ]; then
    if [ "$(cat "$MEM_DIR/memory/.last_weekly" 2>/dev/null)" != "$(date +%F)" ]; then
      log "周日 -> 后台整理记忆（weekly：清过期、去重、合并同类）"
      ( sec weekly ) >> "$MEM_DIR/secretary.log" 2>&1 &
    fi
  fi

  # ---- 节日窗口：房主在节日时间段里走进会场会让 LAN 直接停掉（2026-11-23 冰雪节两次可复现），
  #      而且节日里游戏时间本来就不走。这里按日历硬性把 AI 停掉，玩家真要它参加再自己开口。
  hm=0
  case "$tm" in
    [0-9][0-9]:[0-9][0-9])
      hm=$(echo "$tm" | tr -d ':' | sed 's/^0*//')
      [ -z "$hm" ] && hm=0
      ;;
  esac
  festwin=0
  case "${season}${day}" in
    春13|春24|夏11|冬8|冬25)
      [ "$hm" -ge 600 ] && [ "$hm" -le 1400 ] && festwin=1 ;;
    秋16)
      [ "$hm" -ge 600 ] && [ "$hm" -le 1500 ] && festwin=1 ;;
    夏28|秋27)
      [ "$hm" -ge 2130 ] && [ "$hm" -le 2350 ] && festwin=1 ;;
  esac
  if [ "$festwin" = "1" ] || [ "$fest" = "1" ]; then
    if [ "$ai" = "1" ]; then
      if [ "$menu" = "0" ]; then
        log "节日（${season}${day}日 $tm）-> 停 AI（房主进会场会掉线）"
        console dsai_stop
      else
        log "节日（${season}${day}日 $tm）AI 在菜单中 -> 暂缓停 AI，跳过卡死判定"
      fi
    else
      [ "$last_festwin" != "1" ] && log "节日（${season}${day}日 $tm）-> 不启动 AI"
    fi
    last_festwin=1; stuck=0; last_time="$tm"
    sleep "$INTERVAL"; continue
  fi
  [ "$last_festwin" = "1" ] && log "节日窗口结束 -> 恢复正常值守"
  last_festwin=0

  if [ "$players" = "1" ] && [ "$ai" = "0" ]; then
    if [ "$menu" = "1" ]; then
      # 过日结算/升级/节日/商店等菜单里不要启停 AI：房主在菜单中被 start/stop 容易掉出世界，
      # 2026-11-19 19:33（Shipping Menu 期间 dsai_start）与 19:42（节日菜单里 dsai_stop）都直接导致 LAN 掉线。
      log "有玩家在菜单里（day $day $tm）-> 推迟启动 AI"
      stuck=0; last_time=""
    else
      log "有人上线（day $day $tm）-> 启动 AI"
      console dsai_start
      stuck=0; last_time=""
    fi
  elif [ "$players" = "0" ] && [ "$ai" = "1" ]; then
    if [ "$menu" = "1" ]; then
      log "AI 还在菜单里（day $day $tm），推迟停止 AI，避免打断过日"
      stuck=0; last_time=""
    else
      log "没人在了 -> 停止 AI（省 token，世界由 ALOS 冻结）"
      console dsai_stop
      stuck=0; last_time=""
      # 玩家下线 -> 后台触发记忆总结（不阻塞值守循环）
      log "玩家下线 -> 触发记忆总结"
      ( sleep 5; sec summarize ) >> "$MEM_DIR/secretary.log" 2>&1 &
    fi
  elif [ "$players" = "1" ] && [ "$ai" = "1" ]; then
    if [ "$fest" = "1" ]; then
      # 节日里时间本来就是停的（mod："你在节日里：时间停止"），不能当卡死处理，
      # 否则会把玩家从节日里 close_menu 出来、甚至把房主从节日踢回农场导致掉线重开。
      [ "$last_fest" != "1" ] && log "玩家在节日里（day $day $tm）-> 暂停卡死判定，不打扰"
      last_fest=1; stuck=0; last_time="$tm"
    else
      [ "$last_fest" = "1" ] && log "节日结束，恢复卡死判定"
      last_fest=0
      if [ "$tm" = "$last_time" ]; then stuck=$((stuck + 1)); else stuck=0; fi
      last_time="$tm"
      if [ "$stuck" -ge 5 ]; then
        if [ "$menu" = "1" ]; then
          log "AI 卡在界面里（day $day $tm，${stuck} 轮时间不动）-> 停 AI + 关界面 + 重启"
          console dsai_stop; sleep 3
          mcp close_menu '{}' >/dev/null; sleep 3
          console dsai_start
        else
          log "AI 卡住（day $day $tm，${stuck} 轮时间不动）-> 重启 AI"
          console dsai_stop; sleep 5; console dsai_start
        fi
        stuck=0
      fi
    fi
  else
    stuck=0; last_time=""; last_fest=0
  fi

  sleep "$INTERVAL"
done
