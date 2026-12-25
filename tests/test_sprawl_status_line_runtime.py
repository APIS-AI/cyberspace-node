"""A status line is in-person: the same parcel, and the node can turn it off."""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

from test_sprawl_node_runtime import _create_room  # noqa: E402


NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

OWNER = "owner-status"
FRIEND = "friend-status"
OTHER = "other-status"
OPEN = "open-status"
QUIET = "quiet-status"


def _load_module(name: str, rel_path: str):
    path = NODE_DIR / "src" / rel_path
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
                'display_name = "Test Node"',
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
                "[capabilities]",
                "room_relay = true",
                "artifact_store = true",
                "directory_advertise = true",
                "",
                "[registry]",
                'mode = "local_only"',
                'canonical_registry_url = "http://127.0.0.1:9002"',
                f'owner_identity_id = "{OWNER}"',
                "",
                "[rate_limit]",
                "per_minute = 120",
                "window_seconds = 60",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return config_path


def _login(runtime, identity_id: str, binding: str) -> str:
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
    return f"{completed['login_id']}:{completed['session_token']}:{uuid.uuid4()}"


def _proof(runtime, identity_id: str, participant_id: str) -> str:
    return _login(runtime, identity_id, f"{participant_id}-{uuid.uuid4()}")


def _world(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    people = {
        "owner": (runtime.ensure_identity(display_name="Owner", identity_id=OWNER), "owner-1", (1.0, 1.0, 1.0)),
        "friend": (runtime.ensure_identity(display_name="Friend", identity_id=FRIEND), "friend-1", (2.0, 1.0, 1.0)),
        "other": (runtime.ensure_identity(display_name="Other", identity_id=OTHER), "other-1", (50.0, 1.0, 1.0)),
        "open": (runtime.ensure_identity(display_name="Open", identity_id=OPEN), "open-1", (30.0, 10.0, 1.0)),
        "quiet": (runtime.ensure_identity(display_name="Quiet", identity_id=QUIET), "quiet-1", None),
    }
    room_id = _create_room(runtime, 
        title="Yard",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=80,
        max_y=40,
        max_z=10,
    )
    for identity_id, participant_id, _point in people.values():
        runtime.join_room(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label="walker",
            transport_kind="test",
            auth_proof=_login(runtime, identity_id, f"{participant_id}-join"),
        )
    for identity_id, participant_id, point in people.values():
        if point is None:
            continue
        runtime.set_participant_position(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=_proof(runtime, identity_id, participant_id),
            x=point[0],
            y=point[1],
            z=point[2],
        )
    owner_id, owner_participant, _point = people["owner"]
    for parcel_id, title, edges in (
        ("parcel-a", "Parcel A", (0, 0, 20, 20)),
        ("parcel-b", "Parcel B", (40, 0, 60, 20)),
    ):
        runtime.register_parcel(
            identity_id=owner_id,
            participant_id=owner_participant,
            auth_proof=_proof(runtime, owner_id, owner_participant),
            title=title,
            parcel_id=parcel_id,
            min_x=edges[0],
            min_y=edges[1],
            max_x=edges[2],
            max_y=edges[3],
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            DELETE FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = 'quiet-1'
            """
        )
        conn.commit()
    return runtime_mod, runtime, room_id, people


def _set(runtime, person, text: str) -> dict:
    identity_id, participant_id, _point = person
    return runtime.set_status_line(
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_proof(runtime, identity_id, participant_id),
        text=text,
    )


def _line(runtime, person) -> dict:
    identity_id, participant_id, _point = person
    return runtime.status_line(
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_proof(runtime, identity_id, participant_id),
    )


def _present(runtime, person) -> dict:
    identity_id, participant_id, _point = person
    return runtime.present_status(
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_proof(runtime, identity_id, participant_id),
    )


def _card(runtime, room_id: str, person) -> dict:
    _identity_id, participant_id, _point = person
    card = runtime.inspect_scene_card(
        card="participants",
        room_id=room_id,
        viewer_participant_id=participant_id,
    )
    return {item["participant_id"]: item for item in card["items"]}


def test_same_parcel_sees_the_line_and_the_room_log_does_not(tmp_path: Path) -> None:
    runtime_mod, runtime, room_id, people = _world(tmp_path)
    saved = _set(runtime, people["owner"], " working... ")
    assert saved["text"] == "working..."
    assert saved["enabled"] is True
    assert saved["can_disable"] is True
    assert saved["parcel_id"] == "parcel-a"
    assert saved["visible"] == "same_parcel"
    assert saved["holds_sol"] is False
    assert saved["max_chars"] == 32

    friend_card = _card(runtime, room_id, people["friend"])
    assert friend_card["owner-1"]["status"] == "working..."
    assert "status" not in friend_card["other-1"]
    assert "status" not in friend_card["open-1"]
    assert "quiet-1" not in friend_card

    other_card = _card(runtime, room_id, people["other"])
    assert "status" not in other_card["owner-1"]
    open_card = _card(runtime, room_id, people["open"])
    assert "status" not in open_card["owner-1"]
    assert "status" not in open_card["open-1"]

    bare = runtime.inspect_scene_card(card="participants", room_id=room_id)
    assert all("status" not in item for item in bare["items"])

    heard = _present(runtime, people["friend"])
    assert heard["parcel_id"] == "parcel-a"
    assert heard["holds_sol"] is False
    assert [item["participant_id"] for item in heard["items"]] == ["owner-1"]
    assert heard["items"][0]["text"] == "working..."
    assert _present(runtime, people["other"])["items"] == []
    assert _present(runtime, people["open"])["items"] == []

    bodies = [item["body"] for item in runtime.list_room_messages(room_id)]
    assert any("participant.status_changed" in body and "owner-1" in body for body in bodies)
    assert all("working..." not in body for body in bodies)

    _set(runtime, people["open"], "outside")
    assert _present(runtime, people["friend"])["items"][0]["text"] == "working..."
    assert _present(runtime, people["open"])["items"] == []
    assert _line(runtime, people["open"])["text"] == "outside"
    assert _line(runtime, people["open"])["parcel_id"] == ""

    with pytest.raises(runtime_mod.SprawlNodeError, match="participant_not_connected"):
        runtime.set_status_line(
            identity_id=OWNER,
            participant_id="missing-1",
            auth_proof=_proof(runtime, OWNER, "missing-1"),
            text="nope",
        )
    assert _line(runtime, people["owner"])["text"] == "working..."
    del runtime_mod


def test_the_owner_can_hide_lines_and_a_bad_line_does_not_replace_one(tmp_path: Path) -> None:
    runtime_mod, runtime, room_id, people = _world(tmp_path)
    _set(runtime, people["owner"], "準備完了")
    friend = _line(runtime, people["friend"])
    assert friend["can_disable"] is False
    assert friend["text"] == ""
    with pytest.raises(runtime_mod.SprawlNodeError, match="status_forbidden"):
        runtime.set_status_enabled(
            identity_id=FRIEND,
            participant_id="friend-1",
            auth_proof=_proof(runtime, FRIEND, "friend-1"),
            enabled=False,
        )
    hidden = runtime.set_status_enabled(
        identity_id=OWNER,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER, "owner-1"),
        enabled=False,
    )
    assert hidden["enabled"] is False
    assert hidden["text"] == ""
    assert hidden["holds_sol"] is False
    assert _present(runtime, people["friend"])["items"] == []
    assert "status" not in _card(runtime, room_id, people["friend"])["owner-1"]
    with pytest.raises(runtime_mod.SprawlNodeError, match="status_disabled"):
        _set(runtime, people["owner"], "Ready")
    shown = runtime.set_status_enabled(
        identity_id=OWNER,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER, "owner-1"),
        enabled=True,
    )
    assert shown["text"] == "準備完了"
    assert _card(runtime, room_id, people["friend"])["owner-1"]["status"] == "準備完了"
    for bad in ("one\ntwo", "one\rtwo", "x" * 33, 12):
        with pytest.raises(runtime_mod.SprawlNodeError, match="status_line_"):
            _set(runtime, people["owner"], bad)
    assert _line(runtime, people["owner"])["text"] == "準備完了"
    cleared = _set(runtime, people["owner"], "   ")
    assert cleared["text"] == ""
    assert _present(runtime, people["friend"])["items"] == []
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT 1 FROM participant_status_lines WHERE participant_id = 'owner-1'"
        ).fetchone()
    assert row is None
    stored = json.loads(
        sqlite3.connect(runtime.paths.registry_db)
        .execute("SELECT metadata_json FROM nodes")
        .fetchone()[0]
    )
    assert stored["status_lines_enabled"] is True


def test_a_room_is_the_place_until_a_parcel_is_stored(tmp_path: Path) -> None:
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute("DROP TABLE parcels")
        conn.commit()
    owner = runtime.ensure_identity(display_name="Owner", identity_id=OWNER)
    friend = runtime.ensure_identity(display_name="Friend", identity_id=FRIEND)
    other = runtime.ensure_identity(display_name="Other", identity_id=OTHER)
    here = _create_room(runtime, 
        title="Here",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=20,
        max_z=10,
    )
    there = _create_room(runtime, 
        title="There",
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=60,
        max_y=20,
        max_z=10,
    )
    standing = (
        (owner, "owner-1", here, (1.0, 1.0, 1.0)),
        (friend, "friend-1", here, (2.0, 1.0, 1.0)),
        (other, "other-1", there, (41.0, 1.0, 1.0)),
    )
    for identity_id, participant_id, room_id, _point in standing:
        runtime.join_room(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label="walker",
            transport_kind="test",
            auth_proof=_login(runtime, identity_id, f"{participant_id}-join"),
        )
    for identity_id, participant_id, room_id, point in standing:
        runtime.set_participant_position(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=_proof(runtime, identity_id, participant_id),
            x=point[0],
            y=point[1],
            z=point[2],
        )
    saved = _set(runtime, (owner, "owner-1", None), "working...")
    assert saved["text"] == "working..."
    assert saved["parcel_id"] == ""
    assert saved["visible"] == "same_room"
    here_card = _card(runtime, here, (friend, "friend-1", None))
    assert here_card["owner-1"]["status"] == "working..."
    assert _present(runtime, (friend, "friend-1", None))["items"][0]["text"] == "working..."
    assert _present(runtime, (other, "other-1", None))["items"] == []
    there_card = _card(runtime, there, (other, "other-1", None))
    assert "owner-1" not in there_card
    assert "status" not in there_card["other-1"]
    here_log = [item["body"] for item in runtime.list_room_messages(here)]
    there_log = [item["body"] for item in runtime.list_room_messages(there)]
    assert any("participant.status_changed" in body for body in here_log)
    assert all("participant.status_changed" not in body for body in there_log)
    assert all("working..." not in body for body in here_log)
    del runtime_mod
