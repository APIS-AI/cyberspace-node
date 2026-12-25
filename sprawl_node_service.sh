#!/usr/bin/env bash
set -euo pipefail

SPRAWL_NODE_SERVICE_NAME="${SPRAWL_NODE_SERVICE_NAME:-sprawl-node.service}"
SPRAWL_NODE_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SPRAWL_NODE_CONFIG_PATH="${SPRAWL_CONFIG:-$SPRAWL_NODE_SCRIPT_DIR/src/sprawl_config.example.toml}"
SPRAWL_NODE_UNIT_PATH="${HOME}/.config/systemd/user/${SPRAWL_NODE_SERVICE_NAME}"
SPRAWL_NODE_LOG_DIR="${SPRAWL_LOG_DIR:-$SPRAWL_NODE_SCRIPT_DIR/.sprawl/logs}"
SPRAWL_NODE_RUN_DIR="${SPRAWL_RUN_DIR:-$SPRAWL_NODE_SCRIPT_DIR/.sprawl/run}"
SPRAWL_NODE_LOG_FILE="${SPRAWL_NODE_LOG_DIR}/sprawl_node.service.log"
SPRAWL_NODE_PYTHON_BIN="${SPRAWL_NODE_PYTHON_BIN:-$(command -v python)}"

ensure_sprawl_node_service() {
  mkdir -p "${HOME}/.config/systemd/user" "$SPRAWL_NODE_LOG_DIR" "$SPRAWL_NODE_RUN_DIR"
  cat >"$SPRAWL_NODE_UNIT_PATH" <<EOF
[Unit]
Description=Sprawl Node
After=network.target
StartLimitIntervalSec=120
StartLimitBurst=5

[Service]
Type=simple
WorkingDirectory=$SPRAWL_NODE_SCRIPT_DIR
ExecStart=$SPRAWL_NODE_PYTHON_BIN $SPRAWL_NODE_SCRIPT_DIR/src/sprawl_node_server.py --config $SPRAWL_NODE_CONFIG_PATH
TimeoutStopSec=90
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1
StandardOutput=append:$SPRAWL_NODE_LOG_FILE
StandardError=append:$SPRAWL_NODE_LOG_FILE

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
}

sprawl_node_health_url() {
  CONFIG_PATH="$SPRAWL_NODE_CONFIG_PATH" python - <<'PY'
import os
import tomllib
from pathlib import Path
from urllib.parse import urlparse

config_path = Path(os.environ["CONFIG_PATH"])
raw = tomllib.loads(config_path.read_text())
endpoint = str((raw.get("node") or {}).get("endpoint") or "ws://127.0.0.1:9001")
parsed = urlparse(endpoint)
host = parsed.hostname or "127.0.0.1"
port = parsed.port or 9001
print(f"http://{host}:{port}/health")
PY
}

sprawl_node_pids() {
  pgrep -u "$(id -u)" -f '(^|[ /])sprawl_node_server\.py([[:space:]]|$)' || true
}
