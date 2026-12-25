"""A short rate-limit window must not delete rows still inside a longer window."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))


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
                'display_name = "Rate Limit Test Node"',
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
                "[logging]",
                "archive_completed_rooms = true",
                "log_public_chat = true",
                "log_private_dm_bodies = false",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def _app(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    return app.state.runtime, runtime_mod


def _stamps(runtime, identity_id: str, action_id: str) -> list[float]:
    conn = sqlite3.connect(runtime.paths.runtime_db)
    try:
        rows = conn.execute(
            """
            SELECT timestamp FROM rate_limit_events
            WHERE identity_id = ? AND action_id = ?
            """,
            (identity_id, action_id),
        ).fetchall()
    finally:
        conn.close()
    return [float(row[0]) for row in rows]


def test_a_short_window_keeps_rows_inside_a_longer_window(tmp_path: Path) -> None:
    runtime, runtime_mod = _app(tmp_path)
    now = runtime_mod._epoch_now()
    long_stamp = now - 30
    old_stamp = now - 120
    conn = sqlite3.connect(runtime.paths.runtime_db)
    conn.execute(
        """
        INSERT INTO rate_limit_events (identity_id, action_id, room_id, timestamp)
        VALUES (?, ?, ?, ?)
        """,
        ("person", "long.chat", None, long_stamp),
    )
    conn.execute(
        """
        INSERT INTO rate_limit_events (identity_id, action_id, room_id, timestamp)
        VALUES (?, ?, ?, ?)
        """,
        ("person", "old.chat", None, old_stamp),
    )
    conn.commit()
    conn.close()
    runtime.config.rate_limit_channel_policies["short.chat"] = {
        "public": runtime_mod.RateLimitPolicy(per_minute=30, window_seconds=10),
    }

    runtime._enforce_rate_limit(identity_id="other", action_id="short.chat")

    assert _stamps(runtime, "person", "long.chat") == [long_stamp]
    assert _stamps(runtime, "person", "old.chat") == []
    assert _stamps(runtime, "other", "short.chat")
