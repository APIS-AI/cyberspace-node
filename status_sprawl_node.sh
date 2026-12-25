#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/sprawl_node_service.sh"

HEALTH_URL="$(sprawl_node_health_url)"
PID="$(systemctl --user show "${SPRAWL_NODE_SERVICE_NAME}" -p MainPID --value 2>/dev/null || true)"
STATE="$(systemctl --user is-active "${SPRAWL_NODE_SERVICE_NAME}" 2>/dev/null || true)"
SUBSTATE="$(systemctl --user show "${SPRAWL_NODE_SERVICE_NAME}" -p SubState --value 2>/dev/null || true)"
mapfile -t EXISTING_PIDS < <(sprawl_node_pids)

echo "service=${SPRAWL_NODE_SERVICE_NAME}"
echo "state=${STATE:-unknown}"
echo "substate=${SUBSTATE:-unknown}"
echo "pid=${PID:-0}"
if [[ "${#EXISTING_PIDS[@]}" -gt 0 ]]; then
  echo "processes=${EXISTING_PIDS[*]}"
else
  echo "processes=none"
fi

if curl -fsS "$HEALTH_URL" >/dev/null 2>&1; then
  echo "health=up"
  echo "endpoint=$HEALTH_URL"
else
  echo "health=down"
  echo "endpoint=$HEALTH_URL"
fi

if [[ -f "$SPRAWL_NODE_LOG_FILE" ]]; then
  echo "log=$SPRAWL_NODE_LOG_FILE"
else
  echo "log=missing"
fi
