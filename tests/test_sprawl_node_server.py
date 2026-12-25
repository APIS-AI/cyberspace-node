from __future__ import annotations

import importlib.util
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / "src" / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_config(tmp_path: Path, endpoint: str) -> Path:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        "\n".join(
            [
                "[node]",
                'display_name = "Server Test Node"',
                'description = "test"',
                f'endpoint = "{endpoint}"',
                'anonymity_policy = "allowed"',
                "headless = true",
                "",
                "[storage]",
                'sprawl_home = "./sprawl_home"',
                'registry_db = "registry/registry.sqlite"',
                'runtime_db = "runtime/runtime.sqlite"',
                'logs_dir = "logs"',
                'rooms_dir = "rooms"',
                "",
                "[keys]",
                'node_private_key = "keys/node.key"',
                'node_public_key = "keys/node.pub"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def test_resolve_listen_target_from_endpoint(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    _load_module("sprawl_node_api", "sprawl_node_api.py")
    server_mod = _load_module("sprawl_node_server", "sprawl_node_server.py")

    config_path = _write_config(tmp_path, "ws://0.0.0.0:9012")
    host, port = server_mod.resolve_listen_target(config_path)
    assert host == "0.0.0.0"
    assert port == 9012


def test_resolve_listen_target_defaults_port(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    _load_module("sprawl_node_api", "sprawl_node_api.py")
    server_mod = _load_module("sprawl_node_server", "sprawl_node_server.py")

    config_path = _write_config(tmp_path, "ws://127.0.0.1")
    host, port = server_mod.resolve_listen_target(config_path)
    assert host == "127.0.0.1"
    assert port == 9001
