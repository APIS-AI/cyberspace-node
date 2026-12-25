from __future__ import annotations

import importlib.util
import sqlite3
import sys
import threading
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / "src" / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_config(tmp_path: Path) -> Path:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        "\n".join(
            [
                "[node]",
                'node_id = "11111111-1111-1111-1111-111111111111"',
                'display_name = "API Test Node"',
                'description = "test"',
                'endpoint = "ws://127.0.0.1:9001"',
                'anonymity_policy = "allowed"',
                'public_access_mode = "direct"',
                'relay_mode = "none"',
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
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def _runtime(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    return runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))


def test_a_dead_worker_does_not_keep_its_database_open(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    held: dict[str, object] = {}

    def open_on_worker() -> None:
        conn = runtime._connect(runtime.paths.runtime_db)
        held["conn"] = conn
        held["ident"] = threading.get_ident()

    worker = threading.Thread(target=open_on_worker)
    worker.start()
    worker.join()
    assert not worker.is_alive()
    stale = held["conn"]
    assert isinstance(stale, sqlite3.Connection)
    assert stale.execute("SELECT 1").fetchone()[0] == 1

    current = runtime._connect(runtime.paths.runtime_db)
    again = runtime._connect(runtime.paths.runtime_db)
    assert again is current
    assert current.execute("SELECT 1").fetchone()[0] == 1
    try:
        stale.execute("SELECT 1")
    except sqlite3.ProgrammingError:
        closed = True
    else:
        closed = False
    assert closed
    assert held["ident"] not in runtime._db_registry
    runtime.close()
