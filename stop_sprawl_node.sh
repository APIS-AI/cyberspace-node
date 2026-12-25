#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/sprawl_node_service.sh"
STOP_TIMEOUT_SECS="${SPRAWL_STOP_TIMEOUT_SECS:-15}"

if ! systemctl --user show "${SPRAWL_NODE_SERVICE_NAME}" >/dev/null 2>&1; then
  echo "Sprawl node service is not installed."
else
  state="$(systemctl --user is-active "${SPRAWL_NODE_SERVICE_NAME}" 2>/dev/null || true)"
  if [[ -n "$state" && "$state" != "inactive" && "$state" != "failed" && "$state" != "unknown" ]]; then
    echo "Stopping Sprawl node service: ${SPRAWL_NODE_SERVICE_NAME}"
    systemctl --user stop "${SPRAWL_NODE_SERVICE_NAME}"
    for ((i=0; i<STOP_TIMEOUT_SECS; i++)); do
      state="$(systemctl --user is-active "${SPRAWL_NODE_SERVICE_NAME}" 2>/dev/null || true)"
      if [[ "$state" != "active" && "$state" != "activating" ]]; then
        break
      fi
      sleep 1
    done
  fi
fi

mapfile -t EXISTING_PIDS < <(sprawl_node_pids)
if [[ "${#EXISTING_PIDS[@]}" -gt 0 ]]; then
  echo "Stopping unmanaged Sprawl node processes: ${EXISTING_PIDS[*]}"
  kill "${EXISTING_PIDS[@]}" 2>/dev/null || true
  for ((i=0; i<STOP_TIMEOUT_SECS; i++)); do
    mapfile -t REMAINING_PIDS < <(sprawl_node_pids)
    if [[ "${#REMAINING_PIDS[@]}" -eq 0 ]]; then
      echo "Sprawl node stopped."
      exit 0
    fi
    sleep 1
  done
  echo "Sprawl node did not stop within ${STOP_TIMEOUT_SECS}s."
  exit 1
fi

state="$(systemctl --user is-active "${SPRAWL_NODE_SERVICE_NAME}" 2>/dev/null || true)"
if [[ "$state" != "active" && "$state" != "activating" ]]; then
  echo "Sprawl node is not running."
  exit 0
fi

for ((i=0; i<STOP_TIMEOUT_SECS; i++)); do
  state="$(systemctl --user is-active "${SPRAWL_NODE_SERVICE_NAME}" 2>/dev/null || true)"
  if [[ "$state" != "active" && "$state" != "activating" ]]; then
    echo "Sprawl node stopped."
    exit 0
  fi
  sleep 1
done

echo "Sprawl node did not stop within ${STOP_TIMEOUT_SECS}s."
systemctl --user status "${SPRAWL_NODE_SERVICE_NAME}" --no-pager -n 40 || true
exit 1
