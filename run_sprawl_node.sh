#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_PATH="${SPRAWL_CONFIG:-$SCRIPT_DIR/src/sprawl_config.example.toml}"

exec python "$SCRIPT_DIR/src/sprawl_node_server.py" --config "$CONFIG_PATH" "$@"
