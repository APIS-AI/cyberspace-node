"""A participant delta or absolute move is applied by the runtime."""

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
                'owner_identity_id = ""',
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


def _runtime(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    return runtime_mod, runtime


def _join(runtime, *, room_id: str, identity_id: str, participant_id: str) -> None:
    runtime.join_room(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        role_label="walker",
        transport_kind="test",
        auth_proof=_login(runtime, identity_id, f"{participant_id}-join"),
    )


def _topology_events(runtime, room_id: str, event_kind: str) -> list[dict]:
    found = []
    for item in runtime.list_room_messages(room_id):
        if item.get("message_kind") != "topology":
            continue
        body = json.loads(item["body"])
        if body.get("event_kind") == event_kind:
            found.append(body)
    return found


def _position_events(runtime, room_id: str) -> list[dict]:
    return _topology_events(runtime, room_id, "participant.position_changed")


def _rejection_events(runtime, room_id: str) -> list[dict]:
    return _topology_events(runtime, room_id, "participant.move_rejected")


def _stored_position(runtime, participant_id: str) -> tuple[float, float, float] | None:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            """
            SELECT x, y, z
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = ?
            """,
            (participant_id,),
        ).fetchone()
    if row is None:
        return None
    return (float(row[0]), float(row[1]), float(row[2]))


def test_delta_move_stores_summed_coordinates(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_id = _create_room(runtime, privacy_mode="public", title="Move Room", min_x=0, min_y=0, min_z=0, max_x=10, max_y=10, max_z=3)
    participant_id = "walker-1"
    _join(runtime, room_id=room_id, identity_id=identity_id, participant_id=participant_id)
    runtime.set_participant_position(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-seed"),
        x=1.0,
        y=2.0,
        z=2.0,
    )

    result = runtime.apply_move_intent(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, participant_id),
        form="delta",
        dx=1,
        dy=0,
        dz=-2,
    )

    assert result == {
        "kind": "move_intent",
        "accepted": True,
        "form": "delta",
        "room_id": room_id,
        "position": {"x": 2.0, "y": 2.0, "z": 0.0},
        "transition": {
            "changed": False,
            "kind": "none",
            "prior_room_id": None,
            "current_room_id": room_id,
        },
    }
    positions = runtime.list_room_positions(room_id)
    stored = next(
        item
        for item in positions
        if item["entity_kind"] == "participant" and item["entity_id"] == participant_id
    )
    assert (stored["x"], stored["y"], stored["z"]) == (2.0, 2.0, 0.0)
    assert _stored_position(runtime, participant_id) == (2.0, 2.0, 0.0)
    events = _position_events(runtime, room_id)
    assert len(events) == 1
    assert events[0]["payload"] == {
        "participant_id": participant_id,
        "identity_id": identity_id,
        "form": "delta",
        "position": {"x": 2.0, "y": 2.0, "z": 0.0},
        "transition": {
            "changed": False,
            "kind": "none",
            "prior_room_id": None,
            "current_room_id": room_id,
        },
    }
    assert "balance" not in events[0]["payload"]


def test_absolute_move_stores_targets(tmp_path: Path):
    _runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_id = _create_room(runtime, privacy_mode="public", title="Move Room", min_x=0, min_y=0, min_z=0, max_x=10, max_y=10, max_z=3)
    participant_id = "walker-1"
    _join(runtime, room_id=room_id, identity_id=identity_id, participant_id=participant_id)
    runtime.set_participant_position(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-seed"),
        x=1.0,
        y=1.0,
        z=1.0,
    )

    result = runtime.apply_move_intent(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, participant_id),
        form="absolute",
        target_x=4,
        target_y=5,
        target_z=1,
    )

    assert result["form"] == "absolute"
    assert result["accepted"] is True
    assert result["room_id"] == room_id
    assert result["position"] == {"x": 4.0, "y": 5.0, "z": 1.0}
    assert result["transition"] == {
        "changed": False,
        "kind": "none",
        "prior_room_id": None,
        "current_room_id": room_id,
    }
    stored = next(
        item
        for item in runtime.list_room_positions(room_id)
        if item["entity_kind"] == "participant" and item["entity_id"] == participant_id
    )
    assert (stored["x"], stored["y"], stored["z"]) == (4.0, 5.0, 1.0)


def test_delta_missing_dz_raises_intent_missing_and_keeps_position(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_id = _create_room(runtime, privacy_mode="public", title="Move Room", min_x=0, min_y=0, min_z=0, max_x=10, max_y=10, max_z=3)
    participant_id = "walker-1"
    _join(runtime, room_id=room_id, identity_id=identity_id, participant_id=participant_id)
    runtime.set_participant_position(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-seed"),
        x=1.0,
        y=2.0,
        z=2.0,
    )

    with pytest.raises(runtime_mod.SprawlNodeError) as caught:
        runtime.apply_move_intent(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=_login(runtime, identity_id, participant_id),
            form="delta",
            dx=1,
            dy=0,
        )

    assert str(caught.value) == "intent_missing"
    assert _stored_position(runtime, participant_id) == (1.0, 2.0, 2.0)
    assert _position_events(runtime, room_id) == []
    rejected = _rejection_events(runtime, room_id)
    assert len(rejected) == 1
    assert rejected[0]["payload"] == {
        "participant_id": participant_id,
        "identity_id": identity_id,
        "form": "delta",
        "reason": "intent_missing",
    }


def test_delta_without_stored_position_raises_position_missing(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_id = _create_room(runtime, privacy_mode="public", title="Move Room", min_x=0, min_y=0, min_z=0, max_x=10, max_y=10, max_z=3)
    participant_id = "walker-1"
    _join(runtime, room_id=room_id, identity_id=identity_id, participant_id=participant_id)

    # Joining now creates a position. Simulate a missing row explicitly.
    assert _stored_position(runtime, participant_id) is not None
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            "DELETE FROM spatial_positions WHERE entity_kind = 'participant' AND entity_id = ?",
            (participant_id,),
        )

    with pytest.raises(runtime_mod.SprawlNodeError) as caught:
        runtime.apply_move_intent(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=_login(runtime, identity_id, participant_id),
            form="delta",
            dx=1,
            dy=0,
            dz=-2,
        )

    assert str(caught.value) == "position_missing"
    assert _stored_position(runtime, participant_id) is None
    rejected = _rejection_events(runtime, room_id)
    assert len(rejected) == 1
    assert rejected[0]["payload"]["reason"] == "position_missing"
    assert _position_events(runtime, room_id) == []


def test_move_refuses_a_login_bound_to_another_participant(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_id = _create_room(runtime, privacy_mode="public", title="Move Room", min_x=0, min_y=0, min_z=0, max_x=10, max_y=10, max_z=3)
    participant_id = "walker-1"
    _join(runtime, room_id=room_id, identity_id=identity_id, participant_id=participant_id)
    runtime.set_participant_position(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-seed"),
        x=1.0,
        y=2.0,
        z=2.0,
    )

    with pytest.raises(runtime_mod.AuthProofError) as caught:
        runtime.apply_move_intent(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=_login(runtime, identity_id, "someone-else"),
            form="delta",
            dx=1,
            dy=0,
            dz=0,
        )

    assert str(caught.value) == "participant_binding_mismatch"
    assert _stored_position(runtime, participant_id) == (1.0, 2.0, 2.0)
    assert _rejection_events(runtime, room_id) == []
    assert _position_events(runtime, room_id) == []


def test_blocked_boundary_rejects_the_move_and_keeps_position(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_a = _create_room(runtime, privacy_mode="public", title="Room A", min_x=0, min_y=0, min_z=0, max_x=10, max_y=10, max_z=3)
    room_b = _create_room(runtime, 
        title="Room B",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        privacy_mode="private",
    )
    participant_id = "walker-1"
    _join(runtime, room_id=room_a, identity_id=identity_id, participant_id=participant_id)
    runtime.set_participant_position(
        room_id=room_a,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-seed"),
        x=1.0,
        y=1.0,
        z=1.0,
    )

    with pytest.raises(runtime_mod.RoomStateError) as caught:
        runtime.apply_move_intent(
            room_id=room_a,
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=_login(runtime, identity_id, participant_id),
            form="absolute",
            target_x=11,
            target_y=1,
            target_z=1,
        )

    reason = "parcel_private"
    assert str(caught.value) == reason
    assert _stored_position(runtime, participant_id) == (1.0, 1.0, 1.0)
    assert _position_events(runtime, room_a) == []
    assert _rejection_events(runtime, room_b) == []
    rejected = _rejection_events(runtime, room_a)
    assert len(rejected) == 1
    assert rejected[0]["payload"] == {
        "participant_id": participant_id,
        "identity_id": identity_id,
        "form": "absolute",
        "reason": reason,
    }
    assert "balance" not in rejected[0]["payload"]


def test_public_parcel_edge_lands_without_a_passable_wall(tmp_path: Path):
    _runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_a = _create_room(runtime, privacy_mode="public", title="Room A", min_x=0, min_y=0, min_z=0, max_x=10, max_y=10, max_z=3)
    room_b = _create_room(runtime, privacy_mode="public", title="Room B", min_x=10, min_y=0, min_z=0, max_x=20, max_y=10, max_z=3)
    participant_id = "walker-1"
    _join(runtime, room_id=room_a, identity_id=identity_id, participant_id=participant_id)
    result = runtime.apply_move_intent(
        room_id=room_a,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, participant_id),
        form="absolute",
        target_x=11,
        target_y=1,
        target_z=1,
    )
    assert result["room_id"] == room_b
    assert result["transition"] == {
        "changed": True,
        "kind": "ordinary",
        "prior_room_id": room_a,
        "current_room_id": room_b,
    }
    assert _stored_position(runtime, participant_id) == (11.0, 1.0, 1.0)


def test_passable_boundary_reports_an_ordinary_room_change(tmp_path: Path):
    _runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_a = _create_room(runtime,
        privacy_mode="public",
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
        boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
    )
    room_b = _create_room(runtime,
        privacy_mode="public",
        title="Room B",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
    )
    participant_id = "walker-1"
    _join(runtime, room_id=room_a, identity_id=identity_id, participant_id=participant_id)
    runtime.set_participant_position(
        room_id=room_a,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-seed"),
        x=9.0,
        y=1.0,
        z=1.0,
    )
    changed_before = {
        room_a: len(_topology_events(runtime, room_a, "participant.room_changed")),
        room_b: len(_topology_events(runtime, room_b, "participant.room_changed")),
    }

    result = runtime.apply_move_intent(
        room_id=room_a,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, participant_id),
        form="absolute",
        target_x=11,
        target_y=1,
        target_z=1,
    )

    transition = {
        "changed": True,
        "kind": "ordinary",
        "prior_room_id": room_a,
        "current_room_id": room_b,
    }
    assert result["room_id"] == room_b
    assert result["position"] == {"x": 11.0, "y": 1.0, "z": 1.0}
    assert result["transition"] == transition
    assert _stored_position(runtime, participant_id) == (11.0, 1.0, 1.0)
    assert len(_topology_events(runtime, room_a, "participant.room_changed")) == changed_before[room_a] + 1
    assert len(_topology_events(runtime, room_b, "participant.room_changed")) == changed_before[room_b] + 1
    assert _position_events(runtime, room_a) == []
    landed = _position_events(runtime, room_b)
    assert len(landed) == 1
    assert landed[0]["payload"]["transition"] == transition
    assert "balance" not in landed[0]["payload"]


def test_outside_rooms_reports_home_without_an_ordinary_crossing(tmp_path: Path):
    _runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_a = _create_room(runtime, privacy_mode="public", title="Room A", min_x=0, min_y=0, min_z=0, max_x=10, max_y=10, max_z=3)
    room_b = _create_room(runtime, privacy_mode="public", title="Room B", min_x=40, min_y=0, min_z=0, max_x=50, max_y=10, max_z=3)
    participant_id = "walker-1"
    _join(runtime, room_id=room_a, identity_id=identity_id, participant_id=participant_id)
    runtime.set_home_destination(
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, identity_id, "walker-home"),
        room_id=room_b,
        x=45,
        y=5,
        z=1,
    )
    runtime.set_participant_position(
        room_id=room_a,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-seed"),
        x=1.0,
        y=1.0,
        z=1.0,
    )

    result = runtime.apply_move_intent(
        room_id=room_a,
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, participant_id),
        form="absolute",
        target_x=20,
        target_y=5,
        target_z=1,
    )

    transition = {
        "changed": True,
        "kind": "home",
        "prior_room_id": room_a,
        "current_room_id": room_b,
    }
    assert result["room_id"] == room_b
    assert result["position"] == {"x": 45.0, "y": 5.0, "z": 1.0}
    assert result["transition"] == transition
    assert _topology_events(runtime, room_a, "participant.room_changed") == []
    assert _topology_events(runtime, room_b, "participant.room_changed") == []
    assert len(_topology_events(runtime, room_a, "participant.went_home")) == 1
    assert len(_topology_events(runtime, room_b, "participant.went_home")) == 1
    landed = _position_events(runtime, room_b)
    assert len(landed) == 1
    assert landed[0]["payload"]["transition"] == transition
