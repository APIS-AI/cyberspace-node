"""Repair writes the channel reading the owner is looking at."""

from __future__ import annotations

import importlib.util
import sys
import uuid
from pathlib import Path

import pytest

from test_sprawl_node_runtime import _create_room  # noqa: E402


NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

OWNER = "owner-repair"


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


def _proof(runtime, identity_id: str, participant_id: str) -> str:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding=f"{participant_id}-{uuid.uuid4()}",
        session_binding_kind="test_session",
    )
    completed = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=challenge_signature(runtime, identity_id, issued["challenge"]),
    )
    return f"{completed['login_id']}:{completed['session_token']}:{uuid.uuid4()}"


def _world(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Owner", identity_id=OWNER)
    participant_id = "owner-1"
    room_id = _create_room(runtime, 
        title="Yard",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=20,
        max_z=10,
    )
    proof = _proof(runtime, identity_id, participant_id)
    runtime.join_room(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        role_label="walker",
        transport_kind="test",
        auth_proof=proof,
    )
    object_id = runtime.register_object(
        owner_identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_proof(runtime, identity_id, participant_id),
        object_kind="lamp",
        display_name="Lamp",
        room_id=room_id,
        state={"color": "amber"},
        metadata={"plugin_id": "lamp"},
    )
    return runtime_mod, runtime, identity_id, participant_id, object_id


def _channel(item: dict, name: str) -> dict:
    found = [field for field in item["channel_fields"] if field["name"] == name]
    assert len(found) == 1
    return found[0]


def test_repair_writes_the_reading_and_clears_a_fault(tmp_path: Path) -> None:
    runtime_mod, runtime, identity_id, participant_id, object_id = _world(tmp_path)
    runtime.publish_object_channel_event(
        object_id=object_id,
        channel="lamp_state",
        owner_identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_proof(runtime, identity_id, participant_id),
        event_kind="prediction",
        sequence_id=1,
        authoritative=False,
        confidence=0.9,
        payload={"color": "amber", "label": "Idle"},
    )
    opened = _channel(runtime.inspect_object(object_id), "lamp_state")
    assert opened["sequence_id"] == 1
    assert opened["event_kind"] == "prediction"
    assert opened["authoritative"] is False
    assert opened["value"] == {"color": "amber", "label": "Idle"}

    runtime.reconcile_object_channel(
        object_id=object_id,
        channel="lamp_state",
        owner_identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_proof(runtime, identity_id, participant_id),
        sequence_id=2,
        prior_sequence_id=1,
        divergence_kind="fault",
        predicted_sequence_id=1,
        authoritative_sequence_id=2,
        summary="power surge",
        payload={"color": "red", "label": "Fault"},
    )
    faulted = _channel(runtime.inspect_object(object_id), "lamp_state")
    assert faulted["sequence_id"] == 2
    assert faulted["event_kind"] == "fault"
    assert faulted["authoritative"] is True

    runtime.reconcile_object_channel(
        object_id=object_id,
        channel="lamp_state",
        owner_identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_proof(runtime, identity_id, participant_id),
        sequence_id=3,
        prior_sequence_id=2,
        divergence_kind="confirmed",
        predicted_sequence_id=2,
        authoritative_sequence_id=3,
        summary="repaired",
        payload=dict(faulted["value"]),
    )
    repaired = _channel(runtime.inspect_object(object_id), "lamp_state")
    assert repaired["sequence_id"] == 3
    assert repaired["event_kind"] == "reconciliation"
    assert repaired["authoritative"] is True
    assert repaired["value"]["color"] == "red"
    assert "lamp_state" in runtime.inspect_object(object_id)["known_channels"]

    with pytest.raises(runtime_mod.SprawlNodeError, match="object_channel_sequence_conflict"):
        runtime.reconcile_object_channel(
            object_id=object_id,
            channel="lamp_state",
            owner_identity_id=identity_id,
            participant_id=participant_id,
            auth_proof=_proof(runtime, identity_id, participant_id),
            sequence_id=3,
            prior_sequence_id=2,
            divergence_kind="confirmed",
            summary="again",
        )
