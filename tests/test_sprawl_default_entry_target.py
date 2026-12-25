from __future__ import annotations

import importlib.util
import sqlite3
import sys
import uuid
from dataclasses import replace
from pathlib import Path

import pytest

from test_sprawl_node_runtime import _create_room  # noqa: E402


REPO_ROOT = Path(__file__).resolve().parents[1]
OWNER_ID = "22222222-2222-2222-2222-222222222222"
STRANGER_ID = "33333333-3333-3333-3333-333333333333"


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
                f'owner_identity_id = "{OWNER_ID}"',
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
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    return runtime_mod, runtime


def _owner(runtime) -> str:
    return runtime.ensure_identity(display_name="Owner", identity_id=OWNER_ID)


def _public_point(runtime) -> tuple[str, dict[str, float]]:
    room_id = runtime.ensure_default_public_room()
    room = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    return room_id, {
        "x": float(room["min_x"]) + 1.0,
        "y": float(room["min_y"]) + 1.0,
        "z": float(room["min_z"]) + 1.0,
    }


def _set_entry(runtime, *, identity_id: str, participant_id: str, room_id: str, point: dict[str, float]):
    return runtime.set_default_entry_target(
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, identity_id, participant_id),
        room_id=room_id,
        x=point["x"],
        y=point["y"],
        z=point["z"],
    )


def _join(runtime, *, room_id: str, identity_id: str, participant_id: str) -> dict:
    return runtime.join_room(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        role_label="visitor",
        transport_kind="test",
        auth_proof=_login(runtime, identity_id, participant_id),
    )


def _restore(runtime, *, identity_id: str, participant_id: str) -> dict:
    return runtime.restore_presence(
        participant_id=participant_id,
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, participant_id),
    )


def _connected(runtime, room_id: str, participant_id: str) -> bool:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            """
            SELECT membership_state FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            """,
            (room_id, participant_id),
        ).fetchone()
    return bool(row) and row[0] == "connected"


def _set_home(runtime, *, identity_id: str, room_id: str, point: dict[str, float]) -> None:
    runtime.set_home_destination(
        identity_id=identity_id,
        participant_id="home-setter",
        auth_proof=_login(runtime, identity_id, "home-setter"),
        room_id=room_id,
        x=point["x"],
        y=point["y"],
        z=point["z"],
    )


def _unstandable_room(runtime) -> str:
    room_id = _create_room(runtime, 
        privacy_mode="public",
        title="Open Box",
        min_x=0.0,
        min_y=0.0,
        min_z=0.0,
        max_x=10.0,
        max_y=10.0,
        max_z=3.0,
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute("UPDATE rooms SET min_x = 20.0 WHERE room_id = ?", (room_id,))
        conn.commit()
    return room_id


def test_owner_sets_arrival_inside_the_public_room_without_a_governing_group(tmp_path: Path) -> None:
    runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)

    status = _set_entry(
        runtime,
        identity_id=owner_id,
        participant_id="owner-1",
        room_id=room_id,
        point=point,
    )

    assert status["default_entry_target"]["room_id"] == room_id
    assert status["default_entry_target"]["position"]["x"] == point["x"]
    assert status["default_entry_target"]["public"] is True
    assert status["default_entry_target"]["accepts_directory_arrivals"] is True
    assert status["default_entry_target_validation"]["valid"] is True
    assert status["directory_listing_eligible"] is True
    assert runtime_mod.SprawlNodeError


def test_stranger_cannot_set_the_arrival_point(tmp_path: Path) -> None:
    runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)
    _set_entry(runtime, identity_id=owner_id, participant_id="owner-1", room_id=room_id, point=point)
    stranger_id = runtime.ensure_identity(display_name="Stranger", identity_id=STRANGER_ID)

    with pytest.raises(runtime_mod.SprawlNodeError, match="node_governing_group_required"):
        _set_entry(
            runtime,
            identity_id=stranger_id,
            participant_id="stranger-1",
            room_id=room_id,
            point=point,
        )

    kept = runtime.get_default_entry_target_status()
    assert kept["default_entry_target"]["position"]["x"] == point["x"]


def test_a_point_outside_the_room_does_not_replace_a_saved_arrival(tmp_path: Path) -> None:
    runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)
    _set_entry(runtime, identity_id=owner_id, participant_id="owner-1", room_id=room_id, point=point)
    room = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)

    with pytest.raises(runtime_mod.SprawlNodeError, match="target_outside_room_bounds"):
        runtime.set_default_entry_target(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-outside"),
            room_id=room_id,
            x=float(room["max_x"]) + 5.0,
            y=point["y"],
            z=point["z"],
        )

    kept = runtime.get_default_entry_target_status()
    assert kept["default_entry_target"]["position"]["x"] == point["x"]
    assert kept["default_entry_target_validation"]["valid"] is True


def test_config_arrival_wins_over_the_stored_point(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)
    _set_entry(runtime, identity_id=owner_id, participant_id="owner-1", room_id=room_id, point=point)
    other = {
        "node_id": runtime.config.node_id,
        "room_id": room_id,
        "position": {"x": point["x"] + 1.0, "y": point["y"], "z": point["z"]},
        "public": True,
        "accepts_directory_arrivals": True,
    }
    runtime.config = replace(runtime.config, default_entry_target=other)

    settings = runtime.get_node_settings()

    assert settings["default_entry_target"]["position"]["x"] == point["x"] + 1.0


def test_restart_keeps_a_stored_arrival_when_the_config_has_none(tmp_path: Path) -> None:
    runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)
    _set_entry(runtime, identity_id=owner_id, participant_id="owner-1", room_id=room_id, point=point)
    config_path = tmp_path / "config.toml"

    restarted = runtime_mod.SprawlNodeRuntime.from_config(config_path)

    assert restarted.config.default_entry_target is None
    status = restarted.get_default_entry_target_status()
    assert status["default_entry_target"]["room_id"] == room_id
    assert status["default_entry_target"]["position"]["x"] == point["x"]
    assert status["default_entry_target_validation"]["valid"] is True


def test_join_of_the_arrival_room_lands_a_new_visitor(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)
    _set_entry(runtime, identity_id=owner_id, participant_id="owner-1", room_id=room_id, point=point)

    spawn = _join(runtime, room_id=room_id, identity_id=owner_id, participant_id="visitor-1")

    assert spawn["reason"] == "room_entry_used"
    assert spawn["room_id"] == room_id
    assert spawn["redirected"] is False
    positions = runtime.list_room_positions(room_id)
    assert len(positions) == 1
    assert positions[0]["entity_id"] == "visitor-1"
    assert positions[0]["x"] == point["x"]
    assert positions[0]["y"] == point["y"]
    assert positions[0]["z"] == point["z"]
    assert positions[0]["metadata"]["spawn_reason"] == "room_entry_used"
    assert _connected(runtime, room_id, "visitor-1") is True


def test_join_of_another_room_lands_inside_that_room(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)
    _set_entry(runtime, identity_id=owner_id, participant_id="owner-1", room_id=room_id, point=point)
    other_room_id = _create_room(runtime, 
        privacy_mode="public",
        title="Side Hall",
        min_x=40.0,
        min_y=0.0,
        min_z=0.0,
        max_x=50.0,
        max_y=10.0,
        max_z=3.0,
    )

    spawn = _join(runtime, room_id=other_room_id, identity_id=owner_id, participant_id="visitor-2")

    assert spawn["reason"] == "room_bounds_used"
    assert spawn["room_id"] == other_room_id
    assert spawn["redirected"] is False
    assert spawn["x"] == 45.0
    assert spawn["y"] == 5.0
    assert spawn["z"] == 1.5
    positions = runtime.list_room_positions(other_room_id)
    assert len(positions) == 1
    assert positions[0]["entity_id"] == "visitor-2"
    assert positions[0]["x"] == 45.0
    assert _connected(runtime, other_room_id, "visitor-2") is True


def test_join_does_not_move_someone_who_already_has_a_position(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)
    _set_entry(runtime, identity_id=owner_id, participant_id="owner-1", room_id=room_id, point=point)
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO spatial_positions (
                entity_kind, entity_id, room_id, x, y, z, updated_at, metadata_json
            ) VALUES ('participant', 'stood-1', ?, 205.0, 2.0, 1.0, '2026-01-01T00:00:00+00:00', '{}')
            """,
            (room_id,),
        )
        conn.commit()

    spawn = _join(runtime, room_id=room_id, identity_id=owner_id, participant_id="stood-1")

    assert spawn["reason"] == "saved_location_kept"
    assert spawn["redirected"] is False
    positions = runtime.list_room_positions(room_id)
    stood = next(item for item in positions if item["entity_id"] == "stood-1")
    assert stood["x"] == 205.0
    assert stood["y"] == 2.0
    assert stood["z"] == 1.0
    assert stood["updated_at"] == "2026-01-01T00:00:00+00:00"


def test_a_stale_position_in_another_room_does_not_block_the_landing(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    public_id, _point = _public_point(runtime)
    side_id = _create_room(runtime, 
        privacy_mode="public",
        title="Side Hall",
        min_x=40.0,
        min_y=0.0,
        min_z=0.0,
        max_x=50.0,
        max_y=10.0,
        max_z=3.0,
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO spatial_positions (
                entity_kind, entity_id, room_id, x, y, z, updated_at, metadata_json
            ) VALUES ('participant', 'mover-1', ?, 205.0, 2.0, 1.0, '2026-01-01T00:00:00+00:00', '{}')
            """,
            (public_id,),
        )
        conn.commit()

    spawn = _join(runtime, room_id=side_id, identity_id=owner_id, participant_id="mover-1")

    assert spawn["reason"] == "room_bounds_used"
    assert spawn["room_id"] == side_id
    assert runtime.list_room_positions(public_id) == []
    landed = runtime.list_room_positions(side_id)
    assert len(landed) == 1
    assert landed[0]["entity_id"] == "mover-1"
    assert landed[0]["x"] == 45.0
    assert _connected(runtime, side_id, "mover-1") is True


def test_a_bounded_join_does_not_redirect_home(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    public_id, point = _public_point(runtime)
    _set_home(runtime, identity_id=owner_id, room_id=public_id, point=point)
    side_id = _create_room(runtime, 
        privacy_mode="public",
        title="Side Hall",
        min_x=40.0,
        min_y=0.0,
        min_z=0.0,
        max_x=50.0,
        max_y=10.0,
        max_z=3.0,
    )

    spawn = _join(runtime, room_id=side_id, identity_id=owner_id, participant_id="stay-1")

    assert spawn["reason"] == "room_bounds_used"
    assert spawn["room_id"] == side_id
    assert spawn["redirected"] is False
    assert _connected(runtime, side_id, "stay-1") is True
    assert _connected(runtime, public_id, "stay-1") is False


def test_an_unstandable_room_redirects_to_a_real_home(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    public_id, point = _public_point(runtime)
    _set_home(runtime, identity_id=owner_id, room_id=public_id, point=point)
    broken_id = _unstandable_room(runtime)

    spawn = _join(runtime, room_id=broken_id, identity_id=owner_id, participant_id="sent-home")

    assert spawn["reason"] == "home_redirect"
    assert spawn["redirected"] is True
    assert spawn["requested_room_id"] == broken_id
    assert spawn["room_id"] == public_id
    assert spawn["x"] == point["x"]
    assert _connected(runtime, public_id, "sent-home") is True
    assert _connected(runtime, broken_id, "sent-home") is False
    assert runtime.list_room_positions(broken_id) == []


def test_an_unstandable_room_without_a_home_is_refused(tmp_path: Path) -> None:
    runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    broken_id = _unstandable_room(runtime)

    with pytest.raises(runtime_mod.SprawlNodeError, match="spawn_unavailable"):
        _join(runtime, room_id=broken_id, identity_id=owner_id, participant_id="nobody-1")

    assert _connected(runtime, broken_id, "nobody-1") is False
    assert runtime.list_room_positions(broken_id) == []


def test_restore_keeps_a_valid_saved_position(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, _point = _public_point(runtime)
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO spatial_positions (
                entity_kind, entity_id, room_id, x, y, z, updated_at, metadata_json
            ) VALUES ('participant', 'saved-1', ?, 205.0, 2.0, 1.0, '2026-01-01T00:00:00+00:00', '{}')
            """,
            (room_id,),
        )
        conn.commit()

    spawn = _restore(runtime, identity_id=owner_id, participant_id="saved-1")

    assert spawn["reason"] == "saved_location_kept"
    assert spawn["room_id"] == room_id
    assert spawn["x"] == 205.0
    assert spawn["redirected"] is False
    stood = next(item for item in runtime.list_room_positions(room_id) if item["entity_id"] == "saved-1")
    assert stood["updated_at"] == "2026-01-01T00:00:00+00:00"
    assert _connected(runtime, room_id, "saved-1") is True


def test_restore_uses_home_when_the_saved_room_is_gone(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)
    _set_home(runtime, identity_id=owner_id, room_id=room_id, point=point)
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO spatial_positions (
                entity_kind, entity_id, room_id, x, y, z, updated_at, metadata_json
            ) VALUES ('participant', 'lost-1', 'missing-room', 1.0, 1.0, 1.0, '2026-01-01T00:00:00+00:00', '{}')
            """
        )
        conn.commit()

    spawn = _restore(runtime, identity_id=owner_id, participant_id="lost-1")

    assert spawn["reason"] == "home_redirect"
    assert spawn["redirected"] is True
    assert spawn["requested_room_id"] == "missing-room"
    assert spawn["room_id"] == room_id
    assert spawn["x"] == point["x"]
    assert _connected(runtime, room_id, "lost-1") is True


def test_restore_with_no_saved_place_uses_the_public_room(tmp_path: Path) -> None:
    _runtime_mod, runtime = _runtime(tmp_path)
    owner_id = _owner(runtime)

    spawn = _restore(runtime, identity_id=owner_id, participant_id="fresh-1")

    assert spawn["reason"] == "node_safe_spawn"
    assert spawn["redirected"] is False
    assert spawn["requested_room_id"] is None
    room = next(item for item in runtime.list_rooms() if item["room_id"] == spawn["room_id"])
    assert spawn["x"] == (float(room["min_x"]) + float(room["max_x"])) / 2.0
    assert spawn["y"] == (float(room["min_y"]) + float(room["max_y"])) / 2.0
    assert spawn["z"] == (float(room["min_z"]) + float(room["max_z"])) / 2.0
    assert _connected(runtime, spawn["room_id"], "fresh-1") is True


def test_post_route_sets_the_arrival_point(tmp_path: Path) -> None:
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = {
        (tuple(sorted(route.methods)), route.path): route.endpoint
        for route in app.routes
        if hasattr(route, "methods")
    }
    runtime = app.state.runtime
    owner_id = _owner(runtime)
    room_id, point = _public_point(runtime)

    payload = routes[(("POST",), "/node/default_entry_target")](
        api_mod.SetDefaultEntryTargetRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-route"),
            room_id=room_id,
            x=point["x"],
            y=point["y"],
            z=point["z"],
        )
    )

    assert payload["ok"] is True
    assert payload["item"]["default_entry_target"]["room_id"] == room_id
    assert payload["item"]["default_entry_target_validation"]["valid"] is True
    fetched = routes[(("GET",), "/node/default_entry_target")]()
    assert fetched["item"]["default_entry_target"]["position"]["x"] == point["x"]
    joined = routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            identity_id=owner_id,
            participant_id="route-visitor",
            role_label="visitor",
            transport_kind="test",
            auth_proof=_login(runtime, owner_id, "route-visitor"),
        ),
    )
    assert joined["ok"] is True
    assert joined["spawn"]["reason"] == "room_entry_used"
    assert joined["spawn"]["room_id"] == room_id
