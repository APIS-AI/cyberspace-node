"""Node caps, parcel privacy, and who can hear chat or a sound."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

from test_sprawl_node_runtime import _create_room  # noqa: E402


NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

OWNER = "owner-chat"
RENTER = "renter-chat"
MID = "mid-chat"
FAR = "far-chat"
OPEN = "open-chat"
QUIET = "quiet-chat"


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
        "renter": (runtime.ensure_identity(display_name="Renter", identity_id=RENTER), "renter-1", (2.0, 1.0, 1.0)),
        "mid": (runtime.ensure_identity(display_name="Mid", identity_id=MID), "mid-1", (12.0, 1.0, 1.0)),
        "far": (runtime.ensure_identity(display_name="Far", identity_id=FAR), "far-1", (110.0, 1.0, 1.0)),
        "open": (runtime.ensure_identity(display_name="Open", identity_id=OPEN), "open-1", (180.0, 200.0, 1.0)),
        "quiet": (runtime.ensure_identity(display_name="Quiet", identity_id=QUIET), "quiet-1", None),
    }
    room_id = _create_room(runtime, 
        title="Yard",
        privacy_mode="public",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=190,
        max_y=256,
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
        ("parcel-b", "Parcel B", (100, 0, 120, 20)),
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
    renter_id, _participant, _point = people["renter"]
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS parcel_rentals (
                parcel_id TEXT,
                renter_identity_id TEXT,
                rental_status TEXT,
                rental_end_at TEXT,
                evicted_at TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO parcel_rentals (
                parcel_id, renter_identity_id, rental_status, rental_end_at, evicted_at
            ) VALUES ('parcel-a', ?, 'active', '', '')
            """,
            (renter_id,),
        )
        conn.execute(
            """
            DELETE FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = 'quiet-1'
            """
        )
        conn.commit()
    return runtime_mod, runtime, room_id, people


def _speak(runtime, room_id: str, person: tuple, body: str, chat_mode: str = "say") -> str:
    identity_id, participant_id, _point = person
    return runtime.post_room_message(
        room_id=room_id,
        sender_participant_id=participant_id,
        sender_identity_id=identity_id,
        sender_display_name=identity_id,
        body=body,
        auth_proof=_login(runtime, identity_id, participant_id),
        chat_mode=chat_mode,
    )


def _heard(runtime, person: tuple) -> list[str]:
    identity_id, participant_id, _point = person
    page = runtime.page_audible_messages(
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_proof(runtime, identity_id, participant_id),
        limit=50,
    )
    return [item["body"] for item in page["items"]]


def _chat_bodies(runtime, room_id: str) -> list[str]:
    return [
        item["body"]
        for item in runtime.list_room_messages(room_id)
        if item.get("message_kind") == "chat"
    ]


def test_owner_sets_the_cap_and_the_renter_can_only_tighten_it(tmp_path: Path) -> None:
    runtime_mod, runtime, room_id, people = _world(tmp_path)
    owner_id, owner_participant, _point = people["owner"]
    renter_id, renter_participant, _point = people["renter"]
    _far_id, far_participant, _point = people["far"]
    policy = runtime.chat_policy(
        identity_id=owner_id,
        participant_id=owner_participant,
        auth_proof=_proof(runtime, owner_id, owner_participant),
    )
    assert policy["node"]["max_chars"] == 512
    assert policy["node"]["chars_configured"] is False
    assert policy["node"]["can_set"] is True
    assert policy["ranges"] == {
        "whisper_meters": 10.0,
        "say_meters": 20.0,
        "shout": "receiving_parcels",
    }
    assert policy["parcel"]["parcel_id"] == "parcel-a"
    assert policy["parcel"]["emit_public"] is True
    assert policy["parcel"]["receive_outside"] is True
    assert policy["parcel"]["max_chars"] is None
    assert policy["parcel"]["can_set_privacy"] is True
    assert policy["parcel"]["can_set_limits"] is False
    with pytest.raises(runtime_mod.SprawlNodeError, match="chat_limit_forbidden"):
        runtime.set_node_chat_limits(
            identity_id=renter_id,
            participant_id=renter_participant,
            auth_proof=_proof(runtime, renter_id, renter_participant),
            max_chars=10,
            max_per_minute=30,
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="chat_limit_forbidden"):
        runtime.set_parcel_chat_limits(
            identity_id=people["far"][0],
            participant_id=far_participant,
            auth_proof=_proof(runtime, people["far"][0], far_participant),
            parcel_id="parcel-a",
            max_chars=5,
            max_per_minute=1,
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="chat_privacy_forbidden"):
        runtime.set_parcel_chat_privacy(
            identity_id=renter_id,
            participant_id=renter_participant,
            auth_proof=_proof(runtime, renter_id, renter_participant),
            parcel_id="parcel-a",
            emit_public=False,
            receive_outside=True,
        )
    runtime.set_node_chat_limits(
        identity_id=owner_id,
        participant_id=owner_participant,
        auth_proof=_proof(runtime, owner_id, owner_participant),
        max_chars=10,
        max_per_minute=30,
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_chat_limit_above_node"):
        runtime.set_parcel_chat_limits(
            identity_id=renter_id,
            participant_id=renter_participant,
            auth_proof=_proof(runtime, renter_id, renter_participant),
            parcel_id="parcel-a",
            max_chars=11,
            max_per_minute=1,
        )
    tightened = runtime.set_parcel_chat_limits(
        identity_id=renter_id,
        participant_id=renter_participant,
        auth_proof=_proof(runtime, renter_id, renter_participant),
        parcel_id="parcel-a",
        max_chars=5,
        max_per_minute=None,
    )
    assert tightened["node"]["can_set"] is False
    assert tightened["parcel"]["can_set_limits"] is True
    assert tightened["parcel"]["can_set_privacy"] is False
    assert tightened["parcel"]["max_chars"] == 5
    assert tightened["parcel"]["max_per_minute"] is None
    assert tightened["parcel"]["effective_max_chars"] == 5
    assert tightened["parcel"]["effective_max_per_minute"] == 30
    with pytest.raises(runtime_mod.SprawlNodeError, match="message_too_long"):
        _speak(runtime, room_id, people["renter"], "123456")
    message_id = _speak(runtime, room_id, people["renter"], "hi")
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT chat_mode, parcel_id, x, y, z FROM chat_message_reach WHERE message_id = ?",
            (message_id,),
        ).fetchone()
    assert row == ("say", "parcel-a", 2.0, 1.0, 1.0)
    runtime.set_parcel_chat_limits(
        identity_id=renter_id,
        participant_id=renter_participant,
        auth_proof=_proof(runtime, renter_id, renter_participant),
        parcel_id="parcel-a",
        max_chars=5,
        max_per_minute=1,
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="chat_frequency_exceeded"):
        _speak(runtime, room_id, people["renter"], "yo")


def test_privacy_range_and_a_missing_position(tmp_path: Path) -> None:
    runtime_mod, runtime, room_id, people = _world(tmp_path)
    owner_id, owner_participant, _point = people["owner"]
    runtime.set_parcel_chat_privacy(
        identity_id=owner_id,
        participant_id=owner_participant,
        auth_proof=_proof(runtime, owner_id, owner_participant),
        parcel_id="parcel-a",
        emit_public=False,
        receive_outside=True,
    )
    _speak(runtime, room_id, people["owner"], "secret-shout", "shout")
    assert "secret-shout" in _heard(runtime, people["renter"])
    assert "secret-shout" in _heard(runtime, people["mid"])
    assert "secret-shout" not in _heard(runtime, people["far"])
    assert "secret-shout" not in _heard(runtime, people["open"])
    assert "secret-shout" in _chat_bodies(runtime, room_id)
    legacy_id = _speak(runtime, room_id, people["quiet"], "legacy-note")
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        missing = conn.execute(
            "SELECT 1 FROM chat_message_reach WHERE message_id = ?",
            (legacy_id,),
        ).fetchone()
    assert missing is None
    assert "legacy-note" in _heard(runtime, people["far"])
    runtime.set_parcel_chat_privacy(
        identity_id=owner_id,
        participant_id=owner_participant,
        auth_proof=_proof(runtime, owner_id, owner_participant),
        parcel_id="parcel-a",
        emit_public=True,
        receive_outside=True,
    )
    runtime.set_parcel_chat_privacy(
        identity_id=owner_id,
        participant_id=owner_participant,
        auth_proof=_proof(runtime, owner_id, owner_participant),
        parcel_id="parcel-b",
        emit_public=True,
        receive_outside=False,
    )
    _speak(runtime, room_id, people["owner"], "open-shout", "shout")
    assert "open-shout" in _heard(runtime, people["renter"])
    assert "open-shout" in _heard(runtime, people["open"])
    assert "open-shout" not in _heard(runtime, people["far"])
    _speak(runtime, room_id, people["owner"], "near-whisper", "whisper")
    assert "near-whisper" in _heard(runtime, people["renter"])
    assert "near-whisper" not in _heard(runtime, people["mid"])
    _speak(runtime, room_id, people["owner"], "near-say", "say")
    assert "near-say" in _heard(runtime, people["mid"])
    assert "near-say" not in _heard(runtime, people["far"])
    del runtime_mod


def test_sound_uses_chat_reach_and_stores_nothing(tmp_path: Path) -> None:
    runtime_mod, runtime, _room_id, people = _world(tmp_path)
    owner_id, owner_participant, _point = people["owner"]

    def publish(source: str, mode: str):
        return runtime.publish_sound(
            identity_id=owner_id,
            participant_id=owner_participant,
            auth_proof=_proof(runtime, owner_id, owner_participant),
            source=source,
            mode=mode,
        )

    said = publish("plugin", "say")
    assert said["stored"] is False
    assert said["holds_sol"] is False
    assert said["reason"] == "published"
    assert set(said["listeners"]) == {"owner-1", "renter-1", "mid-1"}
    shouted = publish("voice", "shout")
    assert set(shouted["listeners"]) == {"owner-1", "renter-1", "mid-1", "far-1", "open-1"}
    runtime.set_parcel_chat_privacy(
        identity_id=owner_id,
        participant_id=owner_participant,
        auth_proof=_proof(runtime, owner_id, owner_participant),
        parcel_id="parcel-a",
        emit_public=False,
        receive_outside=True,
    )
    private = publish("stream", "shout")
    assert set(private["listeners"]) == {"owner-1", "renter-1", "mid-1"}
    runtime.set_parcel_chat_privacy(
        identity_id=owner_id,
        participant_id=owner_participant,
        auth_proof=_proof(runtime, owner_id, owner_participant),
        parcel_id="parcel-a",
        emit_public=True,
        receive_outside=True,
    )
    runtime.set_parcel_chat_privacy(
        identity_id=owner_id,
        participant_id=owner_participant,
        auth_proof=_proof(runtime, owner_id, owner_participant),
        parcel_id="parcel-b",
        emit_public=True,
        receive_outside=False,
    )
    closed = publish("user_sound", "shout")
    assert set(closed["listeners"]) == {"owner-1", "renter-1", "mid-1", "open-1"}
    quiet_id, quiet_participant, _point = people["quiet"]
    missing = runtime.publish_sound(
        identity_id=quiet_id,
        participant_id=quiet_participant,
        auth_proof=_proof(runtime, quiet_id, quiet_participant),
        source="plugin",
        mode="say",
    )
    assert missing["listeners"] == []
    assert missing["reason"] == "position_missing"
    assert missing["stored"] is False
    with pytest.raises(runtime_mod.SprawlNodeError, match="position_invalid"):
        runtime.publish_sound(
            identity_id=owner_id,
            participant_id=owner_participant,
            auth_proof=_proof(runtime, owner_id, owner_participant),
            source="voice",
            x=1,
            y=1,
            z=None,
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="bad_sound_source"):
        runtime.publish_sound(
            identity_id=owner_id,
            participant_id=owner_participant,
            auth_proof=_proof(runtime, owner_id, owner_participant),
            source="dj",
        )
