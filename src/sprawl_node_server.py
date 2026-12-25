from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import urlparse

import uvicorn

try:
    from .sprawl_node_api import create_app
    from .sprawl_node_bootstrap import load_config
except ImportError:  # pragma: no cover - direct script/path loading fallback
    from sprawl_node_api import create_app
    from sprawl_node_bootstrap import load_config


def resolve_listen_target(config_path: str | Path) -> tuple[str, int]:
    raw = load_config(config_path)
    endpoint = str((raw.get("node") or {}).get("endpoint") or "ws://127.0.0.1:9001")
    parsed = urlparse(endpoint)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 9001
    return host, port


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a standalone Sprawl node server.")
    parser.add_argument(
        "--config",
        default=str(Path(__file__).with_name("sprawl_config.example.toml")),
        help="Path to node config TOML.",
    )
    parser.add_argument("--host", default=None, help="Override listen host.")
    parser.add_argument("--port", type=int, default=None, help="Override listen port.")
    args = parser.parse_args()

    host, port = resolve_listen_target(args.config)
    uvicorn.run(
        create_app(args.config),
        host=args.host or host,
        port=args.port or port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
