"""A busy room must not hide an older message the listener can hear."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
import uuid
from pathlib import Path

from test_sprawl_node_runtime import _create_room  # noqa: E402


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
                'display_name = "Audible Page Node"',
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


def _runtime(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    return app.state.runtime


def _session(runtime, identity_id: str, binding: str) -> tuple[str, str]:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding=binding,
        session_binding_kind="test_session",
    )
    completed = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=challenge_signature(runtime, identity_id, issued["challenge"]),
    )
    return str(completed["login_id"]), str(completed["session_token"])


def _proof(login_id: str, session_token: str) -> str:
    return f"{login_id}:{session_token}:{uuid.uuid4()}"


def _message(conn: sqlite3.Connection, room_id: str, body: str, timestamp: str) -> None:
    conn.execute(
        """
        INSERT INTO room_messages (
            message_id, room_id, sender_participant_id, sender_identity_id,
            sender_display_name, target, message_kind, body,
            artifact_links_json, auth_proof, timestamp, is_system_authored
        ) VALUES (?, ?, 'speaker', 'speaker', 'Speaker', 'room', 'chat', ?, '[]', '', ?, 0)
        """,
        (str(uuid.uuid4()), room_id, body, timestamp),
    )


def test_newer_inaudible_messages_do_not_hide_an_older_one(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    listener = runtime.ensure_identity(display_name="Listener")
    login_id, session_token = _session(runtime, listener, "listener")
    quiet = _create_room(runtime, title="Quiet")
    busy = _create_room(runtime, title="Busy")
    runtime.join_room(
        room_id=quiet,
        participant_id="listener",
        identity_id=listener,
        role_label="member",
        transport_kind="test",
        auth_proof=_proof(login_id, session_token),
    )
    conn = sqlite3.connect(runtime.paths.runtime_db)
    try:
        _message(conn, quiet, "quiet-word", "2020-01-01T00:00:00+00:00")
        for index in range(8):
            _message(
                conn,
                busy,
                f"busy-{index}",
                f"2026-01-01T00:00:{index:02d}+00:00",
            )
        conn.commit()
    finally:
        conn.close()

    page = runtime.page_audible_messages(
        identity_id=listener,
        participant_id="listener",
        auth_proof=_proof(login_id, session_token),
        limit=1,
    )

    assert [item["body"] for item in page["items"]] == ["quiet-word"]

    wider = runtime.page_audible_messages(
        identity_id=listener,
        participant_id="listener",
        auth_proof=_proof(login_id, session_token),
        limit=2,
    )
    assert [item["body"] for item in wider["items"]] == ["quiet-word"]

    conn = sqlite3.connect(runtime.paths.runtime_db)
    try:
        _message(conn, quiet, "later-word", "2026-06-01T00:00:00+00:00")
        conn.commit()
    finally:
        conn.close()
    newest = runtime.page_audible_messages(
        identity_id=listener,
        participant_id="listener",
        auth_proof=_proof(login_id, session_token),
        limit=1,
    )
    assert [item["body"] for item in newest["items"]] == ["later-word"]
    both = runtime.page_audible_messages(
        identity_id=listener,
        participant_id="listener",
        auth_proof=_proof(login_id, session_token),
        limit=2,
    )
    assert [item["body"] for item in both["items"]] == ["quiet-word", "later-word"]
