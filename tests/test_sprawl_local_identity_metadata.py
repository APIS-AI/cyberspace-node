"""Local identity create and update do not store caller governance metadata."""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

GOVERNANCE_KEYS = (
    "groups",
    "group_ids",
    "group_keys",
    "roles",
    "role_ids",
    "role_keys",
    "permissions",
)


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / "src" / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _runtime(tmp_path: Path):
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        "\n".join(
            [
                "[node]",
                'node_id = "11111111-1111-1111-1111-111111111111"',
                'display_name = "Local Identity Node"',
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
                "",
                "[registry]",
                'mode = "local_only"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(config_path)
    return app.state.runtime


def _stored(runtime, identity_id: str) -> dict:
    conn = sqlite3.connect(runtime.paths.registry_db)
    try:
        row = conn.execute(
            "SELECT metadata_json FROM identities WHERE identity_id = ?",
            (identity_id,),
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    return json.loads(row[0] or "{}")


def _public_key(runtime, identity_id: str) -> str:
    conn = sqlite3.connect(runtime.paths.registry_db)
    try:
        row = conn.execute(
            "SELECT public_key FROM identities WHERE identity_id = ?",
            (identity_id,),
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    return str(row[0] or "")


def test_local_ensure_identity_drops_governance_metadata(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(
        display_name="Planter",
        metadata={
            "permissions": ["room.kick"],
            "roles": ["owner"],
            "groups": ["admin"],
            "note": "kept",
        },
    )
    stored = _stored(runtime, identity_id)
    assert stored.get("note") == "kept"
    for key in GOVERNANCE_KEYS:
        assert key not in stored

    conn = sqlite3.connect(runtime.paths.registry_db)
    conn.execute(
        "UPDATE identities SET metadata_json = ? WHERE identity_id = ?",
        (json.dumps({"permissions": ["room.edit"], "note": "old"}), identity_id),
    )
    conn.commit()
    conn.close()

    runtime.ensure_identity(
        display_name="Planter",
        identity_id=identity_id,
        metadata={"permissions": ["room.kick"], "group_ids": ["g-1"], "note": "new"},
    )
    stored = _stored(runtime, identity_id)
    assert stored["permissions"] == ["room.edit"]
    assert "group_ids" not in stored
    assert stored["note"] == "new"


def test_local_ensure_identity_keeps_a_stored_public_key(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Keyed", public_key="first-key")
    assert _public_key(runtime, identity_id) == "first-key"

    runtime.ensure_identity(
        display_name="Keyed",
        identity_id=identity_id,
        public_key="second-key",
    )
    assert _public_key(runtime, identity_id) == "first-key"

    runtime.ensure_identity(display_name="Keyed", identity_id=identity_id, public_key="")
    assert _public_key(runtime, identity_id) == "first-key"

    blank = runtime.ensure_identity(display_name="Blank")
    assert _public_key(runtime, blank) == ""
    runtime.ensure_identity(display_name="Blank", identity_id=blank, public_key="filled-key")
    assert _public_key(runtime, blank) == "filled-key"
