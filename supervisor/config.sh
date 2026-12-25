#!/bin/sh
# 三个入口共用。相对路径以部署目录为准，已导出的环境变量优先。
DEPLOY_DIR=${DEPLOY_DIR:-${SAVE_DIR:-$SCRIPT_DIR}}
cd "$DEPLOY_DIR" || exit 1
DEPLOY_DIR=$(pwd)
if [ -z "${ENV_FILE:-}" ]; then
    ENV_FILE=$DEPLOY_DIR/.env
    if [ ! -f "$ENV_FILE" ] && [ -f "$DEPLOY_DIR/stardew.env" ]; then
        ENV_FILE=$DEPLOY_DIR/stardew.env
    fi
fi
# 仅读取所需的 KEY=value，不执行配置中的 shell 命令。
if [ -f "$ENV_FILE" ]; then
    while IFS= read -r entry || [ -n "$entry" ]; do
        case "$entry" in
            SAVE_NAME=*|CONTAINER_NAME=*|BACKUP_SCRIPT=*|BACKUP_DIR=*|BACKUP_KEEP=*|BACKUP_LOG=*|SUPERVISOR_LOG=*|MEM_DIR=*|DASHBOARD_PASSWORD=*)
                key=${entry%%=*}
                value=${entry#*=}
                case "$value" in
                    \"*\") value=${value#\"}; value=${value%\"} ;;
                    \'*\') value=${value#\'}; value=${value%\'} ;;
                esac
                printenv "$key" >/dev/null || export "$key=$value"
                ;;
        esac
    done < "$ENV_FILE"
fi
BACKUP_DIR=${BACKUP_DIR:-$DEPLOY_DIR/backups}
MEM_DIR=${MEM_DIR:-$DEPLOY_DIR/.stardew-watch}
SUPERVISOR_LOG=${SUPERVISOR_LOG:-$DEPLOY_DIR/supervisor.log}
export DEPLOY_DIR ENV_FILE BACKUP_DIR MEM_DIR
