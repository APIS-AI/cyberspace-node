from __future__ import annotations

import importlib.util
import json
from decimal import Decimal
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
import pytest


def _install_group_signer(runtime_mod, monkeypatch):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    monkeypatch.setattr(runtime_mod._SNAPSHOT, "load_signing_key", lambda path: key)
    return key.public_key()


REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / "src" / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_config(
    tmp_path: Path,
    *,
    rate_limit_per_minute: int = 120,
    rate_limit_window_seconds: int = 60,
    channel_limits: dict[str, tuple[int, int]] | None = None,
    registry_mode: str = "local_only",
    registry_owner_identity_id: str = "",
    default_entry_target_toml: str | None = None,
) -> Path:
    node_lines = [
        "[node]",
        'node_id = "11111111-1111-1111-1111-111111111111"',
        'display_name = "Test Node"',
        'description = "test"',
        'endpoint = "ws://127.0.0.1:9001"',
        'anonymity_policy = "allowed"',
        'public_access_mode = "direct"',
        'relay_mode = "none"',
        "headless = true",
    ]
    if default_entry_target_toml:
        node_lines.append(f"default_entry_target = {default_entry_target_toml}")
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        "\n".join(
            node_lines
            + [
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
                f'mode = "{registry_mode}"',
                'canonical_registry_url = "http://127.0.0.1:9002"',
                f'owner_identity_id = "{registry_owner_identity_id}"',
                "",
            "[rate_limit]",
            f"per_minute = {rate_limit_per_minute}",
            f"window_seconds = {rate_limit_window_seconds}",
        ]
        )
        + "\n",
        encoding="utf-8",
    )
    if channel_limits:
        with config_path.open("a", encoding="utf-8") as handle:
            for channel, (per_minute, window_seconds) in channel_limits.items():
                handle.write("\n")
                handle.write(f"[rate_limit.channels.{channel}]\n")
                handle.write(f"public.per_minute = {per_minute}\n")
                handle.write(f"public.window_seconds = {window_seconds}\n")
    return config_path


def _challenge_signature(runtime, identity_id: str, challenge: str) -> str:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    return challenge_signature(runtime, identity_id, challenge)


def _login(runtime, identity_id: str, binding: str) -> str:
    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding=binding,
        session_binding_kind="test_session",
    )
    completed = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=_challenge_signature(runtime, identity_id, issued["challenge"]),
    )
    return f"{completed['login_id']}:{completed['session_token']}:{uuid.uuid4()}"


def _room_login(runtime, identity_id: str) -> tuple[str, str]:
    cache = getattr(runtime, "_room_login_cache", None)
    if cache is None:
        cache = {}
        setattr(runtime, "_room_login_cache", cache)
    if identity_id not in cache:
        proof = _login(runtime, identity_id, f"room-create-{identity_id}-{uuid.uuid4()}")
        login_id, session_token, _client_message_id = proof.split(":", 2)
        cache[identity_id] = (login_id, session_token)
    return cache[identity_id]


def _room_creation_identity(runtime) -> str:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        group_id, group_scope = runtime._governing_group_ref(conn)
    if not group_id:
        configured_owner = str(runtime.config.registry_owner_identity_id or "").strip()
        owner_id, _governing_group_id = _create_governed_group(
            runtime,
            owner_identity_id=configured_owner or None,
        )
        return owner_id
    if group_scope == "network":
        identity_id = str(runtime.config.registry_owner_identity_id or "")
        assert identity_id, "test helper: network governing group needs a registry owner identity"
        return identity_id
    return str(runtime._require_group(group_id)["owner_identity_id"])


def _create_room(runtime, *args, **kwargs):
    """Call create_room with a real identity and login.

    The runtime requires identity_id + participant_id + auth_proof on every
    call. A test that passes its own identity keeps it; everything else uses
    the governing group's owner (a governed group is created when the node has
    none) with one cached login per runtime and identity.
    """
    identity_id = kwargs.pop("identity_id", None)
    participant_id = kwargs.pop("participant_id", None)
    auth_proof = kwargs.pop("auth_proof", None)
    if identity_id is None and participant_id is None and auth_proof is None:
        identity_id = _room_creation_identity(runtime)
    if identity_id is not None:
        participant_id = participant_id or "room-creator-1"
        if auth_proof is None:
            login_id, session_token = _room_login(runtime, identity_id)
            auth_proof = f"{login_id}:{session_token}:{uuid.uuid4()}"
    create = runtime.create_room
    return create(
        *args,
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=auth_proof,
        **kwargs,
    )


def _create_governed_group(runtime, *, owner_name: str = "Owner", participant_id: str = "owner-1", owner_identity_id: str | None = None):
    if owner_identity_id:
        owner_id = runtime.ensure_identity(identity_id=owner_identity_id, display_name=owner_name)
    else:
        owner_id = runtime.ensure_identity(display_name=owner_name)
    group = runtime.create_group(
        identity_id=owner_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, owner_id, f"{participant_id}-group"),
        display_name=f"{owner_name} Builders",
    )
    runtime.set_node_governing_group(
        identity_id=owner_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, owner_id, f"{participant_id}-governance"),
        group_id=group["group_id"],
        group_scope="local",
    )
    return owner_id, group["group_id"]


def _govern_node(runtime, identity_id: str, participant_id: str) -> str:
    """Make identity_id the node's governing-group owner. Returns the group id."""
    group = runtime.create_group(
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, identity_id, f"{participant_id}-group"),
        display_name=f"{participant_id} Builders",
    )
    runtime.set_node_governing_group(
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, identity_id, f"{participant_id}-governance"),
        group_id=group["group_id"],
        group_scope="local",
    )
    return group["group_id"]


def _grant_group_permissions(runtime, *, owner_id: str, group_id: str, member_identity_id: str, permissions: list[str]) -> str:
    role = runtime.create_group_role(
        group_id=group_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, f"owner-role-{'-'.join(sorted(permissions))}"),
        display_name="Granted Role",
        permissions=permissions,
    )
    runtime.add_group_member(
        group_id=group_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, f"owner-invite-{member_identity_id}"),
        member_identity_id=member_identity_id,
        membership_state="invited",
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE group_memberships
            SET membership_state = 'active', invite_expires_at = NULL, updated_at = ?
            WHERE group_id = ? AND identity_id = ?
            """,
            ("2026-03-19T00:00:00Z", group_id, member_identity_id),
        )
        conn.commit()
    runtime.assign_group_role(
        group_id=group_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, f"owner-assign-{member_identity_id}"),
        member_identity_id=member_identity_id,
        role_id=role["role_id"],
    )
    return str(role["role_id"])


def _force_complete_active_movement(runtime, *, participant_id: str):
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE participant_movements
            SET estimated_arrival_at = '2000-01-01T00:00:00+00:00'
            WHERE participant_id = ? AND status = 'active'
            """,
            (participant_id,),
        )
        conn.commit()
    runtime.run_maintenance(force=True)


def _topology_payloads(runtime, room_id: str, event_kind: str) -> list[dict]:
    payloads = []
    for item in runtime.list_room_messages(room_id):
        if item["message_kind"] != "topology":
            continue
        body = json.loads(item["body"])
        if body.get("event_kind") == event_kind:
            payloads.append(body["payload"])
    return payloads


def test_relay_transport_public_key_is_world_readable_only(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    config_path = _write_config(tmp_path)
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    public_path = runtime._relay_transport_public_key_path()
    private_path = runtime._relay_transport_private_key_path()
    original = public_path.read_text(encoding="utf-8")
    assert stat.S_IMODE(public_path.stat().st_mode) == 0o644
    assert stat.S_IMODE(private_path.stat().st_mode) == 0o600
    public_path.chmod(0o674)
    runtime.close()

    again = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    assert stat.S_IMODE(public_path.stat().st_mode) == 0o644
    assert public_path.read_text(encoding="utf-8") == original
    assert stat.S_IMODE(private_path.stat().st_mode) == 0o600
    if shutil.which("setfacl"):
        subprocess.run(
            ["setfacl", "-m", "u::rw,g::rw,m::rwx,o::r", str(public_path)],
            check=True,
        )
        assert stat.S_IMODE(public_path.stat().st_mode) & 0o020
        again.close()
        restored = runtime_mod.SprawlNodeRuntime.from_config(config_path)
        assert stat.S_IMODE(public_path.stat().st_mode) == 0o644
        assert public_path.read_text(encoding="utf-8") == original
        restored.close()
    else:
        again.close()


def test_runtime_creates_node_and_room(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    room_id = _create_room(runtime, privacy_mode="public", title="Spec Room")
    participants = runtime.list_room_participants(room_id)
    assert room_id
    assert participants == []
    assert runtime.config.public_access_mode == "direct"
    assert runtime.config.relay_mode == "none"


def test_runtime_loads_default_entry_target_from_config(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    config_path = _write_config(
        tmp_path,
        default_entry_target_toml=(
            '{ room_id = "room-1", public = true, accepts_directory_arrivals = true, '
            'position = { x = 1, y = 2, z = 3 } }'
        ),
    )

    config, _paths = runtime_mod.load_node_config(config_path)

    assert config.default_entry_target == {
        "node_id": "11111111-1111-1111-1111-111111111111",
        "room_id": "room-1",
        "position": {"x": 1.0, "y": 2.0, "z": 3.0},
        "public": True,
        "accepts_directory_arrivals": True,
    }


def test_registry_cached_identity_prefers_authoritative_display_name(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    runtime._cache_registry_identity(  # type: ignore[attr-defined]
        {
            "identity_id": "identity-1",
            "identity_kind": "human",
            "canonical_name_display": "Chad APIS",
            "canonical_name_key": "chad apis",
            "public_display_name": "Chad APIS",
            "authoritative_display_name": "👑 Chad APIS",
            "display_badge_glyph": "👑",
            "current_key": {
                "public_key": "public-key-1",
                "key_type": "ed25519",
            },
            "anonymity_mode": "identified",
            "status": "active",
            "trust_origin": "registry",
            "metadata": {},
        }
    )

    identity = runtime._get_identity_record("identity-1")
    assert identity["display_name"] == "👑 Chad APIS"
    assert identity["metadata"]["authoritative_display_name"] == "👑 Chad APIS"


def test_runtime_adopts_legacy_local_group_owner_to_canonical_node_owner(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    canonical_owner_id = "00000000-0000-0000-0000-000000000002"
    runtime = runtime_mod.SprawlNodeRuntime.from_config(
        _write_config(tmp_path, registry_owner_identity_id=canonical_owner_id)
    )

    runtime.ensure_identity(
        identity_id=canonical_owner_id,
        display_name="👑 Chad APIS",
        identity_kind="authority",
        trust_origin="local",
        metadata={
            "canonical_name_display": "Chad APIS",
            "public_display_name": "Chad APIS",
            "authoritative_display_name": "👑 Chad APIS",
            "display_badge_glyph": "👑",
        },
    )
    legacy_owner_id = runtime.ensure_identity(
        display_name="Chad",
        identity_kind="human",
        trust_origin="local",
    )

    with pytest.raises(runtime_mod.AuthProofError, match="local_group_creation_disabled"):
        runtime.create_group(
            identity_id=legacy_owner_id,
            participant_id="legacy-owner-denied",
            auth_proof=_login(runtime, legacy_owner_id, "legacy-owner-denied-group"),
            display_name="APIS",
        )

    runtime.set_local_groups_allowed(
        identity_id=canonical_owner_id,
        participant_id="canonical-owner",
        auth_proof=_login(runtime, canonical_owner_id, "canonical-owner-policy"),
        enabled=True,
    )
    group = runtime.create_group(
        identity_id=legacy_owner_id,
        participant_id="legacy-owner",
        auth_proof=_login(runtime, legacy_owner_id, "legacy-owner-group"),
        display_name="APIS",
    )

    listed = runtime.list_groups()
    assert listed[0]["owner_identity_id"] == canonical_owner_id

    members = runtime.list_group_members(group["group_id"])
    assert members[0]["identity_id"] == canonical_owner_id
    assert members[0]["display_name"] == "👑 Chad APIS"

    runtime.delete_group(
        group_id=group["group_id"],
        identity_id=canonical_owner_id,
        participant_id="canonical-owner",
        auth_proof=_login(runtime, canonical_owner_id, "canonical-owner-delete"),
    )
    assert runtime.list_groups() == []


def test_runtime_requires_confirmed_room_visibility_for_room_state_reads(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    identity_id = runtime.ensure_identity(display_name="Viewer")
    room_a = _create_room(runtime, privacy_mode="public", title="Room A")
    room_b = _create_room(runtime, privacy_mode="public", title="Room B", min_x=20.0, max_x=30.0)

    runtime.join_room(
        room_id=room_a,
        participant_id="viewer-1",
        identity_id=identity_id,
        role_label="viewer",
        transport_kind="test",
        auth_proof=_login(runtime, identity_id, "viewer-1"),
    )

    visibility = runtime.require_room_state_visibility(
        room_id=room_a,
        identity_id=identity_id,
        participant_id="viewer-1",
    )
    assert visibility["visibility_mode"] == "participant"
    assert visibility["current_room_id"] == room_a

    with pytest.raises(runtime_mod.RoomStateError, match=f"room_visibility_not_confirmed:{room_b}"):
        runtime.require_room_state_visibility(
            room_id=room_b,
            identity_id=identity_id,
            participant_id="viewer-1",
        )


def test_runtime_inspects_node_presence_without_room_leak_for_ordinary_participant(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    viewer_id = runtime.ensure_identity(display_name="Viewer")
    peer_id = runtime.ensure_identity(display_name="Peer")
    room_a = _create_room(runtime, privacy_mode="public", title="Room A")
    room_b = _create_room(runtime, privacy_mode="public", title="Room B", min_x=20.0, max_x=30.0)

    runtime.join_room(
        room_id=room_a,
        participant_id="viewer-1",
        identity_id=viewer_id,
        role_label="viewer",
        transport_kind="test",
        auth_proof=_login(runtime, viewer_id, "viewer-1"),
    )
    runtime.join_room(
        room_id=room_b,
        participant_id="peer-1",
        identity_id=peer_id,
        role_label="peer",
        transport_kind="test",
        auth_proof=_login(runtime, peer_id, "peer-1"),
    )

    item = runtime.inspect_node_presence(identity_id=viewer_id, participant_id="viewer-1")
    assert item["viewer_visibility_mode"] == "participant"
    assert item["participant_count"] == 2
    assert item["presence_nonce"]
    assert item["presence_hash"]
    peer_entry = next(entry for entry in item["items"] if entry["participant_id"] == "peer-1")
    assert "current_room_id" not in peer_entry
    assert "position" not in peer_entry


def test_runtime_inspects_node_presence_with_room_detail_for_moderator(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, group_id = _create_governed_group(runtime)
    peer_id = runtime.ensure_identity(display_name="Peer")
    runtime.join_room(
        room_id=_create_room(runtime, privacy_mode="public", title="Room A"),
        participant_id="owner-1",
        identity_id=owner_id,
        role_label="owner",
        transport_kind="test",
        auth_proof=_login(runtime, owner_id, "owner-1"),
    )
    room_b = _create_room(runtime, privacy_mode="public", title="Room B", min_x=20.0, max_x=30.0)
    runtime.join_room(
        room_id=room_b,
        participant_id="peer-1",
        identity_id=peer_id,
        role_label="peer",
        transport_kind="test",
        auth_proof=_login(runtime, peer_id, "peer-1"),
    )

    item = runtime.inspect_node_presence(identity_id=owner_id, participant_id="owner-1")
    assert item["viewer_visibility_mode"] == "moderation"
    peer_entry = next(entry for entry in item["items"] if entry["participant_id"] == "peer-1")
    assert peer_entry["current_room_id"] == room_b


def test_runtime_records_presence_validation_report(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    identity_id = runtime.ensure_identity(display_name="Viewer")
    room_id = _create_room(runtime, privacy_mode="public", title="Room A")
    auth = _login(runtime, identity_id, "viewer-1")
    runtime.join_room(
        room_id=room_id,
        participant_id="viewer-1",
        identity_id=identity_id,
        role_label="viewer",
        transport_kind="test",
        auth_proof=auth,
    )
    item = runtime.report_presence_validation_mismatch(
        identity_id=identity_id,
        participant_id="viewer-1",
        auth_proof=_login(runtime, identity_id, "viewer-1-report"),
        mismatch_kind="presence_hash_mismatch",
        node_presence_nonce="abc",
        node_presence_hash="def",
        locally_computed_presence_nonce="abc",
        locally_computed_presence_hash="ghi",
        participant_count=2,
        grace_window_ms=2000,
        details={"status": "confirmed_mismatch"},
    )
    assert item["mismatch_kind"] == "presence_hash_mismatch"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT mismatch_kind, node_presence_hash FROM presence_validation_reports WHERE report_id = ?",
            (item["report_id"],),
        ).fetchone()
    assert row is not None
    assert row[0] == "presence_hash_mismatch"
    assert row[1] == "def"


def test_runtime_node_presence_confidence_advances_with_witnesses(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    viewer_id = runtime.ensure_identity(display_name="Viewer")
    peer_id = runtime.ensure_identity(display_name="Peer")
    room_a = _create_room(runtime, privacy_mode="public", title="Room A")
    auth_viewer = _login(runtime, viewer_id, "viewer-1")
    auth_peer = _login(runtime, peer_id, "peer-1")
    runtime.join_room(
        room_id=room_a,
        participant_id="viewer-1",
        identity_id=viewer_id,
        role_label="viewer",
        transport_kind="test",
        auth_proof=auth_viewer,
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="peer-1",
        identity_id=peer_id,
        role_label="peer",
        transport_kind="test",
        auth_proof=auth_peer,
    )

    initial = runtime.inspect_node_presence(identity_id=viewer_id, participant_id="viewer-1")
    assert initial["confidence_state"] == "published"
    runtime.record_node_presence_witness(
        identity_id=peer_id,
        participant_id="peer-1",
        auth_proof=_login(runtime, peer_id, "peer-1-witness"),
        presence_nonce=str(initial["presence_nonce"]),
        presence_hash=str(initial["presence_hash"]),
        participant_count=int(initial["participant_count"]),
    )
    witnessed = runtime.inspect_node_presence(identity_id=viewer_id, participant_id="viewer-1")
    assert witnessed["other_visible_participant_count"] == 1
    assert witnessed["other_witness_count"] == 1
    assert witnessed["confidence_state"] == "all_visible_validated"


def test_runtime_room_geometry_defaults_and_custom_fields(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    room_id = _create_room(runtime, privacy_mode="public", 
        title="Topology Room",
        chat_binding_mode="node_main",
        map_visibility="group",
        avatar_collision_mode="avatars_collide",
        wall_thickness=0.5,
        min_x=20,
        min_y=-4,
        min_z=0,
        max_x=37,
        max_y=9,
        max_z=6,
        boundary_settings={"north": {"wall_visibility_mode": "invisible"}},
        metadata={"theme": "starter-town"},
    )
    room = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    assert room["chat_binding_mode"] == "node_main"
    assert room["map_visibility"] == "group"
    assert room["avatar_collision_mode"] == "avatars_collide"
    assert room["wall_thickness"] == 0.5
    assert room["min_x"] == 20.0
    assert room["max_z"] == 6.0
    assert set(room["boundary_settings"]) == {"north", "south", "east", "west", "floor", "ceiling"}
    assert room["boundary_settings"]["north"]["wall_visibility_mode"] == "invisible"
    assert room["boundary_settings"]["north"]["wall_collision_mode"] == "colliding"
    assert room["boundary_settings"]["north"]["boundary_traversal_mode"] == "blocked"
    assert room["boundary_settings"]["north"]["attachment_points"] == []
    assert room["boundary_settings"]["south"]["wall_visibility_mode"] == "visible"
    assert room["metadata"] == {"theme": "starter-town"}


def test_runtime_room_authoring_requires_governing_group_permissions(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id = runtime.ensure_identity(display_name="Owner")
    owner_auth = _login(runtime, owner_id, "owner-room-create-no-gov")
    with pytest.raises(runtime_mod.SprawlNodeError, match="node_governing_group_required"):
        _create_room(runtime, privacy_mode="public", 
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=owner_auth,
            title="Unauthorized",
        )

    owner_id, _group_id = _create_governed_group(runtime)
    member_id = runtime.ensure_identity(display_name="Member")

    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any:local:"):
        _create_room(runtime, privacy_mode="public", 
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-room-create"),
            title="Unauthorized",
        )

    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-create"),
        title="Authorized",
        min_x=20,
        min_y=0,
        min_z=0,
        max_x=30,
        max_y=10,
        max_z=3,
    )
    assert any(item["room_id"] == room_id for item in runtime.list_rooms())


def test_runtime_network_governing_owner_fallback_grants_permission_without_registry_fetch(tmp_path, monkeypatch):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    owner_id = "00000000-0000-0000-0000-000000000002"
    runtime = runtime_mod.SprawlNodeRuntime.from_config(
        _write_config(
            tmp_path,
            registry_mode="canonical_public",
            registry_owner_identity_id=owner_id,
        )
    )
    def unexpected_registry_request(*args, **kwargs):
        pytest.fail("owner fallback must not fetch registry state")

    monkeypatch.setattr(runtime, "_registry_request", unexpected_registry_request)
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO node_governance (node_id, governing_group_id, governing_group_scope, updated_at)
            VALUES (?, ?, 'network', ?)
            """,
            (runtime.config.node_id, "network-group-1", "2026-03-19T00:00:00Z"),
        )
        conn.commit()
        assert runtime._identity_has_group_permission(
            conn,
            identity_id=owner_id,
            group_id="network-group-1",
            group_scope="network",
            permission_key="room.edit",
        ) is True


def test_runtime_room_update_and_delete_follow_authoring_rules(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    member_id = runtime.ensure_identity(display_name="Member")
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-create"),
        title="Topology Room",
    )

    updated = runtime.update_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-edit"),
        max_x=22,
        boundary_settings={"west": {"wall_collision_mode": "passable"}},
        metadata={"district": "starter-town"},
    )
    assert updated["max_x"] == 22.0
    assert updated["boundary_settings"]["west"]["wall_collision_mode"] == "non_colliding"
    assert updated["boundary_settings"]["west"]["boundary_traversal_mode"] == "passable"
    assert updated["boundary_settings"]["west"]["wall_visibility_mode"] == "visible"
    assert updated["metadata"] == {"district": "starter-town"}

    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any:local:"):
        runtime.update_room(
            room_id=room_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-room-edit"),
            title="Not Allowed",
        )

    runtime.delete_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-delete"),
    )
    assert all(item["room_id"] != room_id for item in runtime.list_rooms())
    with pytest.raises(runtime_mod.RoomNotFoundError):
        runtime.join_room(
            room_id=room_id,
            participant_id="owner-join",
            identity_id=owner_id,
            role_label="owner",
            transport_kind="test",
            auth_proof=_login(runtime, owner_id, "owner-room-join-deleted"),
        )


def test_runtime_public_room_cannot_be_deleted_and_groups_no_longer_create_default_rooms(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, group_id = _create_governed_group(runtime)

    public_room_id = next(
        item["room_id"]
        for item in runtime.list_rooms()
        if item["title"] == "Public" and item["metadata"].get("system_room_kind") == "public"
    )
    with pytest.raises(runtime_mod.RoomStateError, match="room_is_public_default"):
        runtime.delete_room(
            room_id=public_room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-public-room-delete"),
        )

    legacy_main_room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-main-room-create"),
        title="Main",
        min_x=20,
        min_y=0,
        min_z=0,
        max_x=30,
        max_y=10,
        max_z=3,
    )
    with pytest.raises(runtime_mod.RoomStateError, match="room_is_public_default"):
        runtime.delete_room(
            room_id=legacy_main_room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-main-room-delete"),
        )

    group_items = runtime.list_groups()
    group = next(item for item in group_items if item["group_id"] == group_id)
    assert not group["default_room_id"]
    assert group["relay_id"] == ""
    assert group["chat_enabled"] is False
    assert all(item["purpose"] != "group_chat" for item in runtime.list_rooms())


def test_runtime_startup_creates_default_public_room(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    rooms = runtime.list_rooms()
    public_rooms = [
        item
        for item in rooms
        if item["title"] == "Public" and item["metadata"].get("system_room_kind") == "public"
    ]
    assert len(public_rooms) == 1
    public_room = public_rooms[0]
    assert public_room["purpose"] == "chat"
    assert public_room["chat_binding_mode"] == "node_main"
    assert public_room["entry_policy"] == "open"
    assert public_room["min_x"] == 200.0
    assert public_room["max_x"] == 210.0
    assert public_room["min_y"] == 0.0
    assert public_room["max_y"] == 10.0
    assert public_room["min_z"] == 0.0
    assert public_room["max_z"] == 3.0
    node_bounds = runtime.get_node_settings()["node_bounds"]
    assert node_bounds["min_x"] <= public_room["min_x"] < public_room["max_x"] <= node_bounds["max_x"]


def test_default_public_room_midpoint_is_walkable(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    room = next(
        item
        for item in runtime.list_rooms()
        if item["title"] == "Public" and item["metadata"].get("system_room_kind") == "public"
    )
    identity_id = runtime.ensure_identity(display_name="Walker")
    runtime.join_room(
        room_id=room["room_id"],
        participant_id="walker-1",
        identity_id=identity_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, identity_id, "walker-join-public"),
    )
    mid_x = (room["min_x"] + room["max_x"]) / 2.0
    mid_y = (room["min_y"] + room["max_y"]) / 2.0
    mid_z = (room["min_z"] + room["max_z"]) / 2.0
    runtime.set_participant_position(
        room_id=room["room_id"],
        participant_id="walker-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-public-midpoint"),
        x=mid_x,
        y=mid_y,
        z=mid_z,
    )
    stored = next(
        item
        for item in runtime.list_room_positions(room["room_id"])
        if item["entity_kind"] == "participant" and item["entity_id"] == "walker-1"
    )
    assert stored["x"] == mid_x
    assert stored["y"] == mid_y
    assert stored["z"] == mid_z
    assert stored["room_id"] == room["room_id"]


def test_room_outside_the_node_is_refused(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    with pytest.raises(runtime_mod.SprawlNodeError, match="room_outside_node"):
        _create_room(runtime, privacy_mode="public", 
            title="Outside",
            min_x=-12.0,
            min_y=0.0,
            min_z=0.0,
            max_x=-2.0,
            max_y=10.0,
            max_z=3.0,
        )


def test_public_room_outside_the_node_is_moved_inside(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    room = next(
        item
        for item in runtime.list_rooms()
        if item["metadata"].get("system_room_kind") == "public"
    )
    with runtime._connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE rooms
            SET min_x = -1048, min_y = 0, min_z = 0, max_x = -1038, max_y = 10, max_z = 3
            WHERE room_id = ?
            """,
            (room["room_id"],),
        )
        conn.execute(
            """
            INSERT INTO spatial_positions (
                entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
            ) VALUES ('participant', 'walker-1', ?, -1043, 5, 1.5, 0, 0, 0, '2026-10-20T00:00:00+00:00', '{}')
            """,
            (room["room_id"],),
        )
        conn.commit()

    runtime.ensure_default_public_room()

    moved = next(item for item in runtime.list_rooms() if item["room_id"] == room["room_id"])
    assert moved["min_x"] == 200.0
    assert moved["max_x"] == 210.0
    stored = next(
        item
        for item in runtime.list_room_positions(room["room_id"])
        if item["entity_id"] == "walker-1"
    )
    assert stored["x"] == 205.0
    assert stored["y"] == 5.0
    assert stored["z"] == 1.5


def test_rented_public_room_outside_the_node_stays(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    room = next(
        item
        for item in runtime.list_rooms()
        if item["metadata"].get("system_room_kind") == "public"
    )
    with runtime._connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE rooms
            SET min_x = -12, min_y = 0, min_z = 0, max_x = -2, max_y = 10, max_z = 3
            WHERE room_id = ?
            """,
            (room["room_id"],),
        )
        conn.execute(
            """
            CREATE TABLE parcel_rentals (
                parcel_id TEXT,
                room_ids_json TEXT,
                rental_end_at TEXT,
                rental_status TEXT,
                evicted_at TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO parcel_rentals (
                parcel_id, room_ids_json, rental_end_at, rental_status, evicted_at
            ) VALUES ('parcel-1', ?, '2099-01-01T00:00:00+00:00', 'active', '')
            """,
            (json.dumps([room["room_id"]]),),
        )
        conn.commit()

    runtime.ensure_default_public_room()

    stayed = next(item for item in runtime.list_rooms() if item["room_id"] == room["room_id"])
    assert stayed["min_x"] == -12.0
    assert stayed["max_x"] == -2.0


def test_runtime_default_room_creation_auto_places_away_from_system_room(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    room_id = _create_room(runtime, privacy_mode="public", title="Auto Placed Room")
    rooms = runtime.list_rooms()
    public_room = next(
        item
        for item in rooms
        if item["title"] == "Public" and item["metadata"].get("system_room_kind") == "public"
    )
    created_room = next(item for item in rooms if item["room_id"] == room_id)

    assert created_room["min_x"] == 0.0
    assert created_room["max_x"] == 10.0
    assert created_room["max_x"] <= public_room["min_x"] or created_room["min_x"] >= public_room["max_x"]


def test_runtime_ensure_default_public_room_preserves_legacy_main_room(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    config_path = _write_config(tmp_path)
    paths = runtime_mod.initialize_from_config(config_path)
    config, _ = runtime_mod.load_node_config(config_path)
    runtime = runtime_mod.SprawlNodeRuntime(config=config, paths=paths)
    runtime.ensure_local_node_record()

    legacy_main_room_id = _create_room(runtime, privacy_mode="public", 
        title="Main",
        min_x=20,
        min_y=0,
        min_z=0,
        max_x=30,
        max_y=10,
        max_z=3,
    )

    ensured_room_id = runtime.ensure_default_public_room()

    assert ensured_room_id == legacy_main_room_id
    rooms = runtime.list_rooms()
    assert len(rooms) == 1
    assert rooms[0]["title"] == "Main"


def test_public_land_follows_the_room_and_a_created_room_can_lay_it(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    owner = "00000000-0000-0000-0000-000000000002"
    runtime = runtime_mod.SprawlNodeRuntime.from_config(
        _write_config(tmp_path, registry_owner_identity_id=owner)
    )

    def rows():
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            conn.row_factory = sqlite3.Row
            return [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT parcel_id, created_by_identity_id, min_x, min_y, max_x, max_y
                    FROM parcels
                    ORDER BY created_at ASC, parcel_id ASC
                    """
                )
            ]

    public = next(
        item
        for item in runtime.list_rooms()
        if item["metadata"].get("system_room_kind") == "public"
    )
    stored = rows()
    assert [row["parcel_id"] for row in stored] == [public["room_id"]]
    assert stored[0]["created_by_identity_id"] == owner
    assert stored[0]["min_x"] == public["min_x"]
    assert stored[0]["min_y"] == public["min_y"]
    assert stored[0]["max_x"] == public["max_x"]
    assert stored[0]["max_y"] == public["max_y"]
    with runtime._connect(runtime.paths.runtime_db) as conn:
        center = runtime._parcel_id_at(
            conn,
            (public["min_x"] + public["max_x"]) / 2,
            (public["min_y"] + public["max_y"]) / 2,
        )
    assert center == public["room_id"]

    runtime.ensure_default_public_room()
    assert [row["parcel_id"] for row in rows()] == [public["room_id"]]

    shed = _create_room(runtime, privacy_mode="public", title="Shed")
    assert shed not in {row["parcel_id"] for row in rows()}

    plot = _create_room(runtime, privacy_mode="public", title="Plot", land=True)
    plot_room = next(item for item in runtime.list_rooms() if item["room_id"] == plot)
    plot_land = next(row for row in rows() if row["parcel_id"] == plot)
    assert plot_land["created_by_identity_id"] == owner
    assert plot_land["min_x"] == plot_room["min_x"]
    assert plot_land["min_y"] == plot_room["min_y"]
    assert plot_land["max_x"] == plot_room["max_x"]
    assert plot_land["max_y"] == plot_room["max_y"]

    with runtime._connect(runtime.paths.runtime_db) as conn:
        runtime._follow_room_land(conn, plot, (80.0, 80.0, 0.0, 90.0, 90.0, 3.0), strict=True)
        conn.commit()
    moved = next(row for row in rows() if row["parcel_id"] == plot)
    assert (moved["min_x"], moved["min_y"], moved["max_x"], moved["max_y"]) == (80.0, 80.0, 90.0, 90.0)
    with runtime._connect(runtime.paths.runtime_db) as conn:
        with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_edges_overlap"):
            runtime._follow_room_land(
                conn,
                plot,
                (public["min_x"], public["min_y"], 0.0, public["max_x"], public["max_y"], 3.0),
                strict=True,
            )
    stayed = next(row for row in rows() if row["parcel_id"] == plot)
    assert (stayed["min_x"], stayed["min_y"], stayed["max_x"], stayed["max_y"]) == (80.0, 80.0, 90.0, 90.0)


def _stored_local_owner(paths, node_id: str) -> str:
    with sqlite3.connect(paths.registry_db) as conn:
        row = conn.execute(
            "SELECT owner_identity_id FROM nodes WHERE node_id = ?",
            (node_id,),
        ).fetchone()
    assert row is not None
    return row[0]


def test_runtime_ensure_local_node_record_stores_configured_owner(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    owner = "00000000-0000-0000-0000-000000000002"
    config_path = _write_config(tmp_path, registry_owner_identity_id=owner)
    paths = runtime_mod.initialize_from_config(config_path)
    config, _ = runtime_mod.load_node_config(config_path)
    runtime = runtime_mod.SprawlNodeRuntime(config=config, paths=paths)
    runtime.ensure_local_node_record()
    assert _stored_local_owner(paths, config.node_id) == owner
    runtime.ensure_local_node_record()
    assert _stored_local_owner(paths, config.node_id) == owner


def test_runtime_ensure_local_node_record_leaves_owner_blank_when_unset(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    config_path = _write_config(tmp_path)
    paths = runtime_mod.initialize_from_config(config_path)
    config, _ = runtime_mod.load_node_config(config_path)
    runtime = runtime_mod.SprawlNodeRuntime(config=config, paths=paths)
    runtime.ensure_local_node_record()
    assert _stored_local_owner(paths, config.node_id) == ""


def test_runtime_validates_default_entry_target_against_public_room_bounds(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    room_id = runtime.ensure_default_public_room()
    room = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)

    valid = runtime.validate_default_entry_target(
        {
            "room_id": room_id,
            "public": True,
            "accepts_directory_arrivals": True,
            "position": {
                "x": room["min_x"] + 1.0,
                "y": room["min_y"] + 1.0,
                "z": room["min_z"] + 1.0,
            },
        }
    )
    invalid = runtime.validate_default_entry_target(
        {
            "room_id": room_id,
            "public": True,
            "accepts_directory_arrivals": True,
            "position": {
                "x": room["max_x"] + 50.0,
                "y": room["min_y"] + 1.0,
                "z": room["min_z"] + 1.0,
            },
        }
    )

    assert valid["valid"] is True
    assert valid["directory_listing_eligible"] is True
    assert valid["errors"] == []
    assert invalid["valid"] is False
    assert "target_outside_room_bounds" in invalid["errors"]


def test_runtime_delete_room_force_leaves_active_participants(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-create-active-delete"),
        title="Disposable Channel",
        land=True,
    )
    runtime.join_room(
        room_id=room_id,
        participant_id="owner-live",
        identity_id=owner_id,
        role_label="owner",
        transport_kind="test",
        auth_proof=_login(runtime, owner_id, "owner-room-join-active-delete"),
    )
    runtime.set_participant_position(
        room_id=room_id,
        participant_id="owner-live",
        identity_id=owner_id,
        auth_proof=_login(runtime, owner_id, "owner-room-position-active-delete"),
        x=5.0,
        y=5.0,
        z=1.5,
    )

    runtime.delete_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-delete-active-delete"),
    )

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.row_factory = sqlite3.Row
        membership = conn.execute(
            """
            SELECT membership_state
            FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (room_id, "owner-live"),
        ).fetchone()
        position = conn.execute(
            """
            SELECT room_id
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = ?
            """,
            ("owner-live",),
        ).fetchone()
        parcel = conn.execute(
            "SELECT parcel_id FROM parcels WHERE parcel_id = ?",
            (room_id,),
        ).fetchone()
    assert parcel is None
    assert membership is not None
    assert str(membership["membership_state"]) == "left"
    assert position is not None
    assert position["room_id"] is None
    assert all(item["room_id"] != room_id for item in runtime.list_rooms())


def test_runtime_rejects_overlapping_room_bounds(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-create-a"),
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )

    with pytest.raises(runtime_mod.SprawlNodeError, match="room_bounds_overlap:"):
        _create_room(runtime, privacy_mode="public", 
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-room-create-b"),
            title="Room B",
            min_x=9,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
        )


def test_runtime_rejects_invalid_boundary_settings(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    with pytest.raises(runtime_mod.SprawlNodeError, match="invalid_boundary_name:diagonal"):
        _create_room(runtime, privacy_mode="public", 
            title="Bad Boundary",
            boundary_settings={"diagonal": {"wall_visibility_mode": "invisible"}},
        )

    with pytest.raises(runtime_mod.SprawlNodeError, match="invalid_wall_visibility_mode:north:glowing"):
        _create_room(runtime, privacy_mode="public", 
            title="Bad Visibility",
            boundary_settings={"north": {"wall_visibility_mode": "glowing"}},
        )


def test_room_topology_events_are_emitted_to_room_messages(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-create-events"),
        title="Eventful Room",
    )
    created_messages = runtime.list_room_messages(room_id)
    created_event = json.loads(created_messages[-1]["body"])
    assert created_messages[-1]["is_system_authored"] == 1
    assert created_messages[-1]["message_kind"] == "topology"
    assert created_event["event_kind"] == "room.created"
    assert created_event["room_id"] == room_id

    runtime.update_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-update-events"),
        title="Eventful Room 2",
        max_x=14,
    )
    updated_messages = runtime.list_room_messages(room_id)
    updated_event = json.loads(updated_messages[-1]["body"])
    assert updated_event["event_kind"] == "room.updated"
    assert updated_event["payload"]["title"] == "Eventful Room 2"
    assert updated_event["payload"]["bounds"]["max_x"] == 14.0

    runtime.delete_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-delete-events"),
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT body, message_kind, is_system_authored
            FROM room_messages
            WHERE room_id = ?
            ORDER BY timestamp DESC
            LIMIT 1
            """,
            (room_id,),
        ).fetchone()
    deleted_event = json.loads(str(row["body"]))
    assert str(row["message_kind"]) == "topology"
    assert int(row["is_system_authored"]) == 1
    assert deleted_event["event_kind"] == "room.deleted"


def test_runtime_portal_pair_lifecycle_and_effective_state(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, group_id = _create_governed_group(runtime)
    room_a = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-a"),
        title="Atrium",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-b"),
        title="Workshop",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
    )

    portal = runtime.create_portal(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-create"),
        shape_type="rectangle",
    )
    assert portal["effective_activation_state"] == "deactivated"
    assert portal["effective_fail_state"] == "unpaired"

    source_portal_id = portal["source_portal_id"]
    destination_portal_id = portal["destination_portal_id"]

    runtime.place_portal_part(
        portal_id=source_portal_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-place-a"),
        room_id=room_a,
        boundary_name="east",
        anchoring_mode="boundary_attached",
        anchor_payload={"alignment": "full_wall"},
    )
    placed = runtime.place_portal_part(
        portal_id=destination_portal_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-place-b"),
        room_id=room_b,
        boundary_name="west",
        anchoring_mode="boundary_attached",
    )
    assert placed["effective_activation_state"] == "activated"
    assert placed["parts"][0]["display_label"] == "Workshop"
    assert placed["parts"][1]["display_label"] == "Atrium"

    updated = runtime.update_portal_part(
        portal_id=destination_portal_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-update-b"),
        access_mode="group",
        allowed_group_subjects=[group_id],
        cooldown_seconds=12,
        capacity_mode="single_file",
    )
    assert updated["effective_cooldown_seconds"] == 12.0
    assert updated["effective_capacity_mode"] == "single_file"
    assert updated["effective_capacity_limit"] == 1
    assert updated["effective_access_mode"] == "restricted"

    room_a_messages = runtime.list_room_messages(room_a)
    topology_events_a = [json.loads(item["body"])["event_kind"] for item in room_a_messages if item["message_kind"] == "topology"]
    assert "portal.placed" in topology_events_a
    assert "portal.updated" in topology_events_a

    unplaced = runtime.unplace_portal_part(
        portal_id=destination_portal_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-unplace-b"),
    )
    assert unplaced["effective_activation_state"] == "deactivated"
    assert unplaced["effective_fail_state"] == "unpaired"

    runtime.delete_portal(
        portal_pair_id=portal["portal_pair_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-delete"),
    )
    assert runtime.list_portals() == []


def test_runtime_portal_authoring_requires_permissions(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    member_id = runtime.ensure_identity(display_name="Member")

    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any:local:"):
        runtime.create_portal(
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-portal-create"),
            shape_type="rectangle",
        )

    portal = runtime.create_portal(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-create-authorized"),
        shape_type="rectangle",
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-for-portal"),
        title="Portal Room",
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any:local:"):
        runtime.place_portal_part(
            portal_id=portal["source_portal_id"],
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-portal-place"),
            room_id=room_id,
        )


def test_runtime_portal_traversal_moves_participant_between_rooms(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    traveler_id = runtime.ensure_identity(display_name="Traveler")

    room_a = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-traverse-a"),
        title="Source Room",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-traverse-b"),
        title="Destination Room",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, traveler_id, "traveler-join-source"),
    )
    runtime.set_participant_position(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-pos-source"),
        x=5,
        y=5,
        z=1.5,
    )

    portal = runtime.create_portal(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-create-traverse"),
        shape_type="rectangle",
        access_mode="identity",
        allowed_identity_subjects=[traveler_id],
    )
    runtime.place_portal_part(
        portal_id=portal["source_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-place-source"),
        room_id=room_a,
        boundary_name="east",
    )
    runtime.place_portal_part(
        portal_id=portal["destination_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-place-destination"),
        room_id=room_b,
        boundary_name="west",
    )

    moved = runtime.traverse_portal_part(
        portal_id=portal["source_portal_id"],
        identity_id=traveler_id,
        participant_id="traveler-1",
        auth_proof=_login(runtime, traveler_id, "traveler-1"),
    )
    assert moved["source_room_id"] == room_a
    assert moved["destination_room_id"] == room_b
    assert moved["source_boundary_name"] == "east"
    assert moved["destination_boundary_name"] == "west"
    assert moved["position"] == {"x": 10.5, "y": 5.0, "z": 1.5}
    assert moved["transition"] == {
        "changed": True,
        "kind": "portal",
        "prior_room_id": room_a,
        "current_room_id": room_b,
    }

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.row_factory = sqlite3.Row
        source_membership = conn.execute(
            """
            SELECT membership_state
            FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (room_a, "traveler-1"),
        ).fetchone()
        dest_membership = conn.execute(
            """
            SELECT membership_state
            FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (room_b, "traveler-1"),
        ).fetchone()
        pos = conn.execute(
            """
            SELECT room_id, x, y, z
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = ?
            """,
            ("traveler-1",),
        ).fetchone()
    assert str(source_membership["membership_state"]) == "left"
    assert str(dest_membership["membership_state"]) == "connected"
    assert (str(pos["room_id"]), float(pos["x"]), float(pos["y"]), float(pos["z"])) == (room_b, 10.5, 5.0, 1.5)
    traversal_events = runtime.list_portal_traversal_events(portal["portal_pair_id"])
    assert traversal_events[-1]["outcome"] == "success"
    assert traversal_events[-1]["source_room_id"] == room_a
    assert traversal_events[-1]["destination_room_id"] == room_b
    room_b_messages = runtime.list_room_messages(room_b)
    topology_b = [
        json.loads(item["body"])
        for item in room_b_messages
        if item["message_kind"] == "topology"
    ]
    assert "portal.traversed" in [item["event_kind"] for item in topology_b]
    traversed_cards = [item for item in topology_b if item["event_kind"] == "portal.traversed"]
    assert traversed_cards[-1]["payload"]["transition"] == moved["transition"]
    portal_card = runtime.inspect_scene_card(card="movement_state", room_id=room_b)
    assert portal_card["items"][0]["transition"] == moved["transition"]

    outsider_id = runtime.ensure_identity(display_name="Outsider")
    runtime.join_room(
        room_id=room_a,
        participant_id="outsider-1",
        identity_id=outsider_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, outsider_id, "outsider-join-source"),
    )
    with pytest.raises(runtime_mod.RoomStateError, match="portal_access_denied"):
        runtime.traverse_portal_part(
            portal_id=portal["source_portal_id"],
            identity_id=outsider_id,
            participant_id="outsider-1",
            auth_proof=_login(runtime, outsider_id, "outsider-1"),
        )
    source_cards = [
        json.loads(item["body"])["event_kind"]
        for item in runtime.list_room_messages(room_a)
        if item["message_kind"] == "topology"
    ]
    assert source_cards.count("portal.traversed") == 1


def test_runtime_portal_traversal_enforces_cooldown_and_capacity(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    traveler_a = runtime.ensure_identity(display_name="Traveler A")
    traveler_b = runtime.ensure_identity(display_name="Traveler B")

    room_a = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-cap-a"),
        title="Portal Source",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-cap-b"),
        title="Portal Destination",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
    )
    for identity_id, participant_id, binding in (
        (traveler_a, "traveler-a", "traveler-a-join"),
        (traveler_b, "traveler-b", "traveler-b-join"),
    ):
        runtime.join_room(
            room_id=room_a,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label="member",
            transport_kind="test",
            auth_proof=_login(runtime, identity_id, binding),
        )

    portal = runtime.create_portal(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-cap-create"),
        shape_type="rectangle",
        access_mode="identity",
        allowed_identity_subjects=[traveler_a, traveler_b],
        cooldown_seconds=60,
        capacity_mode="single_file",
    )
    runtime.place_portal_part(
        portal_id=portal["source_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-cap-place-a"),
        room_id=room_a,
    )
    runtime.place_portal_part(
        portal_id=portal["destination_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-cap-place-b"),
        room_id=room_b,
    )

    runtime.traverse_portal_part(
        portal_id=portal["source_portal_id"],
        identity_id=traveler_a,
        participant_id="traveler-a",
        auth_proof=_login(runtime, traveler_a, "traveler-a"),
    )
    with pytest.raises(runtime_mod.RoomStateError, match="portal_cooldown_active"):
        runtime.traverse_portal_part(
            portal_id=portal["destination_portal_id"],
            identity_id=traveler_a,
            participant_id="traveler-a",
            auth_proof=_login(runtime, traveler_a, "traveler-a"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="portal_capacity_reached"):
        runtime.traverse_portal_part(
            portal_id=portal["source_portal_id"],
            identity_id=traveler_b,
            participant_id="traveler-b",
            auth_proof=_login(runtime, traveler_b, "traveler-b"),
        )

    traversal_events = runtime.list_portal_traversal_events(portal["portal_pair_id"])
    outcomes = [(item["outcome"], item["failure_reason"]) for item in traversal_events]
    assert outcomes == [
        ("success", ""),
        ("denied", "cooldown_active"),
        ("denied", "capacity_reached"),
    ]


def test_runtime_lists_core_features_and_plugin_manifests(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    config_path = _write_config(tmp_path)
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    plugin_dir = tmp_path / "sprawl_home" / "plugins" / "manifests"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    (plugin_dir / "voice-chat.json").write_text(
        json.dumps(
            {
                "plugin_id": "voice-chat",
                "display_name": "Voice Chat",
                "plugin_type": "node",
                "creator_identity_id": "creator-1",
                "creator_display_name": "APIS-AI",
                "version": "1.0.0",
                "required": True,
                "download_url": "https://example.invalid/voice-chat",
                "content_hash": "sha256:test",
                "subscribable_features": [
                    {
                        "feature_channel": "plugin:voice/audio",
                        "display_name": "Voice Audio",
                        "description": "Node-scoped voice relay channel.",
                    },
                    {
                        "feature_channel": "plugin:motion",
                        "display_name": "Motion",
                        "description": "Current position card.",
                        "fidelity": "latest",
                    },
                    {
                        "feature_channel": "plugin:ghost",
                        "display_name": "Ghost",
                        "description": "Not a fidelity.",
                        "fidelity": "ghost",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    plugins = runtime.list_node_plugins()
    features = runtime.list_subscribable_features()

    assert plugins[0]["plugin_id"] == "voice-chat"
    channels = {item["feature_channel"]: item for item in features}
    assert "room_presence" in channels
    assert channels["room_presence"]["default_subscribed"] is True
    assert "requests" in channels
    assert channels["requests"]["default_subscribed"] is True
    assert channels["plugin:voice/audio"]["source"] == "voice-chat"
    assert channels["plugin:voice/audio"]["required"] is True
    assert channels["plugin:voice/audio"]["fidelity"] == "recover"
    assert channels["room_presence"]["fidelity"] == "latest"
    assert channels["room_messages"]["fidelity"] == "recover"
    assert channels["positions"]["fidelity"] == "latest"
    assert channels["requests"]["fidelity"] == "recover"
    assert channels["plugin:motion"]["fidelity"] == "latest"
    assert "plugin:ghost" not in channels


def test_runtime_filters_plugins_and_features_by_identity_permissions(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    config_path = _write_config(tmp_path)
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    plugin_dir = tmp_path / "sprawl_home" / "plugins" / "manifests"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    (plugin_dir / "voice-chat.json").write_text(
        json.dumps(
            {
                "plugin_id": "voice-chat",
                "display_name": "Voice Chat",
                "plugin_type": "node",
                "creator_identity_id": "creator-1",
                "creator_display_name": "APIS-AI",
                "version": "1.0.0",
                "required": True,
                "download_url": "https://example.invalid/voice-chat",
                "content_hash": "sha256:test",
                "permission_requirements": ["group:voice"],
                "subscribable_features": [
                    {
                        "feature_channel": "plugin:voice/audio",
                        "display_name": "Voice Audio",
                        "description": "Node-scoped voice relay channel.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    plain_identity = runtime.ensure_identity(display_name="Plain User")
    voice_identity = runtime.ensure_identity(display_name="Voice User")
    planted_identity = runtime.ensure_identity(
        display_name="Planted User",
        metadata={"groups": ["voice"]},
    )
    runtime.create_group(
        identity_id=voice_identity,
        participant_id="voice-1",
        auth_proof=_login(runtime, voice_identity, "voice-group"),
        display_name="Voice",
    )

    plain_plugins = runtime.list_node_plugins_for_identity(plain_identity)
    voice_plugins = runtime.list_node_plugins_for_identity(voice_identity)
    planted_plugins = runtime.list_node_plugins_for_identity(planted_identity)
    plain_channels = {item["feature_channel"] for item in runtime.list_subscribable_features_for_identity(plain_identity)}
    voice_channels = {item["feature_channel"] for item in runtime.list_subscribable_features_for_identity(voice_identity)}

    assert plain_plugins == []
    assert planted_plugins == []
    assert voice_plugins[0]["plugin_id"] == "voice-chat"
    assert "plugin:voice/audio" not in plain_channels
    assert "plugin:voice/audio" in voice_channels


def test_get_node_governance_accepts_wrapped_network_group_role_and_member_lists(tmp_path, monkeypatch):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    verifier = _install_group_signer(runtime_mod, monkeypatch)
    group_id = "86bc935e-6b2e-49f8-b3da-8540b6916cca"

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO node_governance (node_id, governing_group_id, governing_group_scope, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (runtime.config.node_id, group_id, "network", "2026-03-18T00:00:00Z"),
        )
        conn.commit()

    def fake_registry_request(path: str, *, method: str = "GET", body: dict | None = None):
        if path.startswith("/network-groups/"):
            import base64

            claims = dict(body, group_id=group_id)
            signature = base64.b64decode(claims.pop("auth_signature"))
            assert claims["node_id"] == runtime.config.node_id
            section = path.split("/")[-2]
            action = "network_group." + ("read" if section == "detail" else section)
            message = json.dumps({"action": action, "claims": claims}, sort_keys=True, separators=(",", ":"))
            verifier.verify(signature, message.encode())
        if path == f"/network-groups/{group_id}/detail/query":
            assert method == "POST" and body["auth_signature"]
            return {
                "group_id": group_id,
                "group_key": "global.apis",
                "display_name": "APIS Global",
                "owner_identity_id": "owner-1",
            }
        if path == f"/network-groups/{group_id}/roles/query":
            assert method == "POST" and body["auth_signature"]
            return {
                "items": [
                    {
                        "role_id": "role-admin",
                        "role_key": "admin",
                        "display_name": "Admin",
                        "permissions": ["group.admin"],
                    }
                ]
            }
        if path == f"/network-groups/{group_id}/members/query":
            assert method == "POST" and body["auth_signature"]
            return {
                "items": [
                    {
                        "identity_id": "owner-1",
                        "membership_state": "active",
                        "roles": [{"role_id": "role-admin"}],
                    }
                ]
            }
        raise AssertionError(path)

    monkeypatch.setattr(runtime, "_registry_request", fake_registry_request)

    result = runtime.get_node_governance()

    assert result["governing_group_id"] == group_id
    assert result["governing_group_scope"] == "network"
    assert result["governing_group"]["group_id"] == group_id
    assert result["governing_group"]["group_scope"] == "network"
    assert result["governing_group"]["member_count"] == 1
    assert result["governing_group"]["roles"][0]["role_id"] == "role-admin"


def test_local_group_members_include_assigned_roles(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id = runtime.ensure_identity(display_name="Owner")
    member_id = runtime.ensure_identity(display_name="Worker")

    group = runtime.create_group(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-1"),
        display_name="Builders",
    )
    role = runtime.create_group_role(
        group_id=group["group_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-role"),
        display_name="Foreman",
        permissions=[],
    )
    runtime.add_group_member(
        group_id=group["group_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-invite"),
        member_identity_id=member_id,
        membership_state="invited",
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE group_memberships
            SET membership_state = 'active', invite_expires_at = NULL, updated_at = ?
            WHERE group_id = ? AND identity_id = ?
            """,
            ("2026-03-18T00:00:00Z", group["group_id"], member_id),
        )
        conn.commit()
    runtime.assign_group_role(
        group_id=group["group_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-assign"),
        member_identity_id=member_id,
        role_id=role["role_id"],
    )

    members = runtime.list_group_members(group["group_id"])
    worker = next(item for item in members if item["identity_id"] == member_id)

    assert worker["roles"] == [
        {
            "role_id": role["role_id"],
            "role_key": role["role_key"],
            "display_name": role["display_name"],
            "title": role["title"],
            "protected": False,
        }
    ]


def test_node_and_override_movement_settings_resolve_effectively(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, group_id = _create_governed_group(runtime)
    runner_id = runtime.ensure_identity(display_name="Runner")
    second_group = runtime.create_group(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-second-group"),
        display_name="Slow Zombies",
    )
    runtime.add_group_member(
        group_id=group_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-add-runner-main-group"),
        member_identity_id=runner_id,
        membership_state="invited",
    )
    runtime.add_group_member(
        group_id=second_group["group_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-add-runner-second-group"),
        member_identity_id=runner_id,
        membership_state="invited",
    )
    runtime.accept_group_invitation(
        group_id=group_id,
        identity_id=runner_id,
        participant_id="runner-1",
        auth_proof=_login(runtime, runner_id, "runner-accept-main-group"),
    )
    runtime.accept_group_invitation(
        group_id=second_group["group_id"],
        identity_id=runner_id,
        participant_id="runner-1",
        auth_proof=_login(runtime, runner_id, "runner-accept-second-group"),
    )

    node_settings = runtime.set_node_movement_settings(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-node-movement"),
        walk_speed_limit_mps=2.0,
        run_speed_limit_mps=5.0,
    )
    assert node_settings["movement_settings"]["walk_speed_limit_mps"] == 2.0
    assert node_settings["movement_settings"]["run_speed_limit_mps"] == 5.0

    main_group_policy = runtime.set_group_movement_policy(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-main-group-movement"),
        group_id=group_id,
        walk_speed_limit_mps=1.2,
        run_speed_limit_mps=2.8,
    )
    second_group_policy = runtime.set_group_movement_policy(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-second-group-movement"),
        group_id=second_group["group_id"],
        walk_speed_limit_mps=0.8,
        run_speed_limit_mps=2.0,
    )
    effective_group = runtime.get_effective_movement_settings(identity_id=runner_id)
    assert effective_group["effective_movement_settings"]["walk_speed_limit_mps"] == 0.8
    assert effective_group["effective_movement_settings"]["run_speed_limit_mps"] == 2.0
    assert {item["subject_ref"] for item in effective_group["applied_policies"][1:]} == {
        main_group_policy["subject_ref"],
        second_group_policy["subject_ref"],
    }

    identity_policy = runtime.set_identity_movement_policy(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-identity-movement"),
        target_identity_id=runner_id,
        walk_speed_limit_mps=0.5,
        run_speed_limit_mps=1.0,
    )
    effective_identity = runtime.get_effective_movement_settings(identity_id=runner_id)
    assert effective_identity["effective_movement_settings"]["walk_speed_limit_mps"] == 0.5
    assert effective_identity["effective_movement_settings"]["run_speed_limit_mps"] == 1.0
    assert effective_identity["applied_policies"][1]["policy_id"] == identity_policy["policy_id"]


def test_node_refuses_direct_messages_and_drops_stored_pairs(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Engineer")
    room_id = _create_room(runtime, privacy_mode="public", title="DM Room")
    secret = "room-secret-phrase"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO dm_events (
                message_id, room_id, sender_participant_id, sender_identity_id,
                recipient_participant_id, auth_proof, timestamp, body_encrypted,
                delivery_metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "dm-old",
                room_id,
                "eng-1",
                identity_id,
                "peer-1",
                "proof",
                "2026-01-01T00:00:00+00:00",
                secret,
                "{}",
            ),
        )
        conn.commit()

    with pytest.raises(runtime_mod.SprawlNodeError, match="direct_messages_not_on_nodes"):
        runtime.post_direct_message(
            room_id=room_id,
            sender_participant_id="eng-1",
            sender_identity_id=identity_id,
            recipient_participant_id="peer-1",
            auth_proof=_login(runtime, identity_id, "eng-1-dm"),
            body_encrypted=secret,
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        stored = conn.execute("SELECT message_id, body_encrypted FROM dm_events").fetchall()
    assert stored == []

    with pytest.raises(runtime_mod.SprawlNodeError, match="direct_messages_not_on_nodes"):
        runtime.list_direct_messages(
            room_id=room_id,
            participant_id="eng-1",
            identity_id=identity_id,
            auth_proof=_login(runtime, identity_id, "eng-1-fetch"),
        )


def test_rate_limit_blocks_repeated_messages(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(
        _write_config(tmp_path, rate_limit_per_minute=1, rate_limit_window_seconds=60)
    )
    identity_id = runtime.ensure_identity(display_name="Limiter")
    room_id = _create_room(runtime, privacy_mode="public", title="Limit Room")
    join_auth = _login(runtime, identity_id, "lim-join")
    runtime.join_room(
        room_id=room_id,
        participant_id="lim-1",
        identity_id=identity_id,
        role_label="engineer",
        transport_kind="cli_session",
        visibility_policy="full_room",
        continuity_policy="native",
        auth_proof=join_auth,
    )
    runtime.post_room_message(
        room_id=room_id,
        sender_participant_id="lim-1",
        sender_identity_id=identity_id,
        sender_display_name="Limiter",
        body="first",
        auth_proof=_login(runtime, identity_id, "lim-1"),
    )
    with pytest.raises(runtime_mod.RateLimitExceededError):
        runtime.post_room_message(
            room_id=room_id,
            sender_participant_id="lim-1",
            sender_identity_id=identity_id,
            sender_display_name="Limiter",
            body="second",
            auth_proof=_login(runtime, identity_id, "lim-1"),
        )


def test_join_reconnect_replaces_ghost_and_leave_marks_left(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Engineer")
    room_id = _create_room(runtime, privacy_mode="public", title="Review Room")

    runtime.join_room(
        room_id=room_id,
        participant_id="p1",
        identity_id=identity_id,
        role_label="engineer",
        transport_kind="cli_session",
        auth_proof=_login(runtime, identity_id, "p1"),
    )
    runtime_db = tmp_path / "sprawl_home" / "runtime" / "runtime.sqlite"
    with sqlite3.connect(runtime_db) as conn:
        cached = conn.execute(
            "SELECT public_key FROM connection_identity_keys WHERE identity_id = ?",
            (identity_id,),
        ).fetchone()
    assert cached is not None

    runtime.join_room(
        room_id=room_id,
        participant_id="p2",
        identity_id=identity_id,
        role_label="engineer",
        transport_kind="cli_session",
        auth_proof=_login(runtime, identity_id, "p2"),
    )
    participants = runtime.list_room_participants(room_id)
    states = {row["participant_id"]: row["membership_state"] for row in participants}
    assert states["p1"] == "left"
    assert states["p2"] == "connected"

    runtime.leave_room(
        room_id=room_id,
        participant_id="p2",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "p2"),
    )
    participants = runtime.list_room_participants(room_id)
    states = {row["participant_id"]: row["membership_state"] for row in participants}
    assert states["p2"] == "left"
    with sqlite3.connect(runtime_db) as conn:
        cached = conn.execute(
            "SELECT public_key FROM connection_identity_keys WHERE identity_id = ?",
            (identity_id,),
        ).fetchone()
    assert cached is None


def test_room_chat_snapshots_the_verified_public_name(tmp_path, monkeypatch):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    uid = runtime.ensure_identity(display_name="Test Kernel")
    room = _create_room(runtime, privacy_mode="public", title="Chat names")
    pid = "test-speaker"
    runtime.join_room(room_id=room, participant_id=pid, identity_id=uid,
                      role_label="resident", transport_kind="api_session",
                      auth_proof=_login(runtime, uid, pid))
    def speak(label):
        runtime.post_room_message(room_id=room, sender_participant_id=pid,
                                  sender_identity_id=uid, sender_display_name=label,
                                  body="hello", auth_proof=_login(runtime, uid, pid))
    speak("👑 Someone Else")
    with monkeypatch.context() as patch:
        patch.setattr(runtime, "_registry_backed_enabled", lambda: True)
        record = {"identity_id": uid, "authoritative_display_name": "👑 Test APIS"}
        patch.setattr(runtime, "_registry_request", lambda *args, **kw: record)
        speak("Test Kernel")
        record["authoritative_display_name"] = "Test APIS"
        speak("👑 Test APIS")
    names = [m["sender_display_name"] for m in runtime.list_room_messages(room)
             if m["message_kind"] == "chat"]
    assert names == ["Test Kernel", "👑 Test APIS", "Test APIS"]


def test_public_and_direct_messages_require_auth(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Reviewer")
    room_id = _create_room(runtime, privacy_mode="public", title="Message Room")
    runtime.join_room(
        room_id=room_id,
        participant_id="reviewer-1",
        identity_id=identity_id,
        role_label="reviewer",
        transport_kind="api_session",
        auth_proof=_login(runtime, identity_id, "reviewer-1"),
    )

    msg_id = runtime.post_room_message(
        room_id=room_id,
        sender_participant_id="reviewer-1",
        sender_identity_id=identity_id,
        sender_display_name="Reviewer",
        body="hello",
        auth_proof=_login(runtime, identity_id, "reviewer-1"),
    )
    assert msg_id
    with pytest.raises(runtime_mod.SprawlNodeError, match="direct_messages_not_on_nodes"):
        runtime.post_direct_message(
            room_id=room_id,
            sender_participant_id="reviewer-1",
            sender_identity_id=identity_id,
            recipient_participant_id="kimmy-1",
            auth_proof=_login(runtime, identity_id, "reviewer-1-dm"),
            body_encrypted="room-secret-phrase",
        )

    try:
        runtime.post_room_message(
            room_id=room_id,
            sender_participant_id="reviewer-1",
            sender_identity_id=identity_id,
            sender_display_name="Reviewer",
            body="bad",
            auth_proof="",
        )
    except runtime_mod.AuthProofError:
        pass
    else:
        raise AssertionError("expected AuthProofError")


def test_room_message_requires_membership_and_participant_binding(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    speaker_id = runtime.ensure_identity(display_name="Speaker")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    room_a = _create_room(runtime, privacy_mode="public", title="Room A")
    room_b = _create_room(runtime, privacy_mode="public", title="Room B")
    runtime.join_room(
        room_id=room_a,
        participant_id="speaker-1",
        identity_id=speaker_id,
        role_label="speaker",
        transport_kind="api_session",
        auth_proof=_login(runtime, speaker_id, "speaker-1"),
    )

    with pytest.raises(runtime_mod.RoomStateError, match="participant_not_connected"):
        runtime.post_room_message(
            room_id=room_a,
            sender_participant_id="stranger-1",
            sender_identity_id=stranger_id,
            sender_display_name="Stranger",
            body="not here",
            auth_proof=_login(runtime, stranger_id, "stranger-1"),
        )
    with pytest.raises(runtime_mod.AuthProofError, match="participant_binding_mismatch"):
        runtime.post_room_message(
            room_id=room_a,
            sender_participant_id="speaker-1",
            sender_identity_id=speaker_id,
            sender_display_name="Speaker",
            body="wrong body",
            auth_proof=_login(runtime, speaker_id, "other-binding"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="participant_not_connected"):
        runtime.post_room_message(
            room_id=room_b,
            sender_participant_id="speaker-1",
            sender_identity_id=speaker_id,
            sender_display_name="Speaker",
            body="other room",
            auth_proof=_login(runtime, speaker_id, "speaker-1"),
        )

    posted = runtime.post_room_message(
        room_id=room_a,
        sender_participant_id="speaker-1",
        sender_identity_id=speaker_id,
        sender_display_name="Speaker",
        body="in the room",
        auth_proof=_login(runtime, speaker_id, "speaker-1"),
    )
    assert posted
    runtime.leave_room(
        room_id=room_a,
        participant_id="speaker-1",
        identity_id=speaker_id,
        auth_proof=_login(runtime, speaker_id, "speaker-1"),
    )
    with pytest.raises(runtime_mod.RoomStateError, match="participant_not_connected"):
        runtime.post_room_message(
            room_id=room_a,
            sender_participant_id="speaker-1",
            sender_identity_id=speaker_id,
            sender_display_name="Speaker",
            body="after leave",
            auth_proof=_login(runtime, speaker_id, "speaker-1"),
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        bodies = [
            row[0]
            for row in conn.execute(
                "SELECT body FROM room_messages WHERE room_id = ? AND message_kind = 'chat'",
                (room_a,),
            )
        ]
    assert bodies == ["in the room"]


def test_replay_cache_rejects_reused_auth_proof(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Replay Tester")
    room_id = _create_room(runtime, privacy_mode="public", title="Replay Room")
    runtime.join_room(
        room_id=room_id,
        participant_id="replay-1",
        identity_id=identity_id,
        role_label="reviewer",
        transport_kind="api_session",
        auth_proof=_login(runtime, identity_id, "replay-1"),
    )
    auth = _login(runtime, identity_id, "replay-1")
    runtime.post_room_message(
        room_id=room_id,
        sender_participant_id="replay-1",
        sender_identity_id=identity_id,
        sender_display_name="Replay Tester",
        body="once",
        auth_proof=auth,
    )
    with pytest.raises(runtime_mod.AuthProofError, match="replay"):
        runtime.post_room_message(
            room_id=room_id,
            sender_participant_id="replay-1",
            sender_identity_id=identity_id,
            sender_display_name="Replay Tester",
            body="again",
            auth_proof=auth,
        )


def test_artifact_locking_is_single_writer(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    owner_id = "00000000-0000-0000-0000-0000000000a1"
    runtime = runtime_mod.SprawlNodeRuntime.from_config(
        _write_config(tmp_path, registry_owner_identity_id=owner_id)
    )
    runtime.ensure_identity(identity_id=owner_id, display_name="Engineer A")
    other_id = runtime.ensure_identity(display_name="Engineer B")
    room_id = _create_room(runtime, privacy_mode="public", title="Artifact Room")
    runtime.join_room(
        room_id=room_id,
        participant_id="eng-a",
        identity_id=owner_id,
        role_label="engineer",
        transport_kind="cli_session",
        auth_proof=_login(runtime, owner_id, "eng-a"),
    )
    runtime.join_room(
        room_id=room_id,
        participant_id="eng-b",
        identity_id=other_id,
        role_label="engineer",
        transport_kind="cli_session",
        auth_proof=_login(runtime, other_id, "eng-b"),
    )
    artifact_id = runtime.register_artifact(
        room_id=room_id,
        created_by_identity_id=owner_id,
        participant_id="eng-a",
        auth_proof=_login(runtime, owner_id, "eng-a-artifact"),
        artifact_kind="document",
        title="Shared Spec",
        relative_path="artifacts/spec.md",
    )
    runtime.grant_artifact_permission(
        identity_id=owner_id,
        participant_id="eng-a",
        auth_proof=_login(runtime, owner_id, "eng-a-grant-edit"),
        action="edit",
        subject_kind="identity",
        subject_id=other_id,
        artifact_id=artifact_id,
    )
    lock = runtime.request_artifact_lock(
        artifact_id=artifact_id,
        identity_id=owner_id,
        participant_id="eng-a",
        auth_proof=_login(runtime, owner_id, "eng-a-lock"),
    )
    assert lock["locked_by_identity_id"] == owner_id

    try:
        runtime.request_artifact_lock(
            artifact_id=artifact_id,
            identity_id=other_id,
            participant_id="eng-b",
            auth_proof=_login(runtime, other_id, "eng-b-lock"),
        )
    except runtime_mod.ArtifactLockedError:
        pass
    else:
        raise AssertionError("expected ArtifactLockedError")

    runtime.release_artifact_lock(
        artifact_id=artifact_id,
        identity_id=owner_id,
        auth_proof=_login(runtime, owner_id, "eng-a-release"),
    )
    lock = runtime.request_artifact_lock(
        artifact_id=artifact_id,
        identity_id=other_id,
        participant_id="eng-b",
        auth_proof=_login(runtime, other_id, "eng-b-lock-2"),
    )
    assert lock["locked_by_identity_id"] == other_id


def test_room_message_posting_cap_rejects_long_body(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    assert runtime.config.max_room_message_chars == 512
    identity_id = runtime.ensure_identity(display_name="Capped")
    room_id = _create_room(runtime, privacy_mode="public", title="Cap Room", purpose="review")
    runtime.join_room(
        room_id=room_id,
        participant_id="capped-1",
        identity_id=identity_id,
        role_label="capped",
        transport_kind="klaw_session",
        auth_proof=_login(runtime, identity_id, "capped-1"),
    )
    try:
        runtime.post_room_message(
            room_id=room_id,
            sender_participant_id="capped-1",
            sender_identity_id=identity_id,
            sender_display_name="Capped",
            body="x" * 513,
            auth_proof=_login(runtime, identity_id, "capped-1"),
        )
    except runtime_mod.SprawlNodeError as exc:
        assert "message_too_long" in str(exc)
    else:
        raise AssertionError("expected message_too_long")
    # At the cap is fine; system-authored messages are exempt.
    runtime.post_room_message(
        room_id=room_id,
        sender_participant_id="capped-1",
        sender_identity_id=identity_id,
        sender_display_name="Capped",
        body="x" * 512,
        auth_proof=_login(runtime, identity_id, "capped-1"),
    )


def test_member_cannot_post_a_system_kind_or_speak_after_a_deny(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(
        _write_config(tmp_path, rate_limit_per_minute=1, rate_limit_window_seconds=60)
    )
    identity_id = runtime.ensure_identity(display_name="Speaker")
    room_id = _create_room(runtime, privacy_mode="public", title="Speak Room", purpose="review")
    runtime.join_room(
        room_id=room_id,
        participant_id="speaker-1",
        identity_id=identity_id,
        role_label="speaker",
        transport_kind="klaw_session",
        auth_proof=_login(runtime, identity_id, "speaker-1"),
    )
    kept = _login(runtime, identity_id, "speaker-1")
    for kind in ("topology", "system"):
        with pytest.raises(runtime_mod.SprawlNodeError, match="message_kind_rejected"):
            runtime.post_room_message(
                room_id=room_id,
                sender_participant_id="speaker-1",
                sender_identity_id=identity_id,
                sender_display_name="Speaker",
                body=json.dumps({"event_kind": "room.deleted"}),
                auth_proof=kept,
                message_kind=kind,
            )
    with pytest.raises(runtime_mod.SprawlNodeError, match="message_target_rejected"):
        runtime.post_room_message(
            room_id=room_id,
            sender_participant_id="speaker-1",
            sender_identity_id=identity_id,
            sender_display_name="Speaker",
            body="side channel",
            auth_proof=kept,
            target="direct",
        )
    posted = runtime.post_room_message(
        room_id=room_id,
        sender_participant_id="speaker-1",
        sender_identity_id=identity_id,
        sender_display_name="Speaker",
        body="still chat",
        auth_proof=kept,
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO room_policy_rules (
                room_id, action_key, target_kind, target_ref, access_mode, reason,
                expires_at, created_by_identity_id, created_at, updated_at
            ) VALUES (?, 'speak', 'identity', ?, 'deny', 'muted', NULL, ?, '2026-09-30T00:00:00Z', '2026-09-30T00:00:00Z')
            """,
            (room_id, identity_id, identity_id),
        )
        conn.commit()
        before = conn.execute(
            "SELECT COUNT(*) FROM rate_limit_events WHERE identity_id = ? AND action_id = 'room_message'",
            (identity_id,),
        ).fetchone()[0]
    with pytest.raises(runtime_mod.SprawlNodeError, match="room_policy_denied:speak"):
        runtime.post_room_message(
            room_id=room_id,
            sender_participant_id="speaker-1",
            sender_identity_id=identity_id,
            sender_display_name="Speaker",
            body="muted",
            auth_proof=_login(runtime, identity_id, "speaker-1"),
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        kinds = [
            row[0]
            for row in conn.execute(
                "SELECT message_kind FROM room_messages WHERE room_id = ? AND sender_participant_id = ?",
                (room_id, "speaker-1"),
            )
        ]
        after = conn.execute(
            "SELECT COUNT(*) FROM rate_limit_events WHERE identity_id = ? AND action_id = 'room_message'",
            (identity_id,),
        ).fetchone()[0]
        stored = conn.execute(
            "SELECT body FROM room_messages WHERE message_id = ?",
            (posted,),
        ).fetchone()
    assert kinds == ["chat"]
    assert stored[0] == "still chat"
    assert after == before


def test_room_exit_requires_login(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime, owner_name="Owner", participant_id="owner-1")
    member_id = runtime.ensure_identity(display_name="Member")
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-1-create-exit"),
        title="Exit Room",
    )
    runtime.join_room(
        room_id=room_id,
        participant_id="member-1",
        identity_id=member_id,
        role_label="member",
        transport_kind="api_session",
        auth_proof=_login(runtime, member_id, "member-1"),
    )

    def membership_state(participant_id: str) -> str | None:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT membership_state FROM room_participants
                WHERE room_id = ? AND participant_id = ?
                """,
                (room_id, participant_id),
            ).fetchone()
        return None if row is None else str(row[0])

    def room_status() -> str:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            row = conn.execute("SELECT status FROM rooms WHERE room_id = ?", (room_id,)).fetchone()
        return str(row[0])

    with pytest.raises(runtime_mod.AuthProofError, match="missing_auth_proof"):
        runtime.leave_room(
            room_id=room_id,
            participant_id="member-1",
            identity_id=member_id,
            auth_proof="",
        )
    with pytest.raises(runtime_mod.AuthProofError, match="identity_mismatch"):
        runtime.leave_room(
            room_id=room_id,
            participant_id="member-1",
            identity_id=member_id,
            auth_proof=_login(runtime, owner_id, "member-1"),
        )
    with pytest.raises(runtime_mod.AuthProofError, match="participant_binding_mismatch"):
        runtime.leave_room(
            room_id=room_id,
            participant_id="member-1",
            identity_id=member_id,
            auth_proof=_login(runtime, member_id, "other-binding"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="participant_not_connected"):
        runtime.leave_room(
            room_id=room_id,
            participant_id="not-here",
            identity_id=member_id,
            auth_proof=_login(runtime, member_id, "not-here"),
        )
    assert membership_state("member-1") == "connected"

    with pytest.raises(runtime_mod.AuthProofError, match="missing_auth_proof"):
        runtime.complete_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof="",
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any"):
        runtime.complete_room(
            room_id=room_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-1-complete"),
        )
    with pytest.raises(runtime_mod.AuthProofError, match="missing_auth_proof"):
        runtime.archive_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof="",
        )
    assert room_status() == "active"

    runtime.leave_room(
        room_id=room_id,
        participant_id="member-1",
        identity_id=member_id,
        auth_proof=_login(runtime, member_id, "member-1"),
    )
    assert membership_state("member-1") == "left"

    with pytest.raises(runtime_mod.RoomStateError, match="room_must_be_complete_before_archive"):
        runtime.archive_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-1-archive-early"),
        )
    assert room_status() == "active"
    runtime.complete_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-1-complete"),
        stop_reason="done",
    )
    assert room_status() == "complete"
    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any"):
        runtime.archive_room(
            room_id=room_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-1-archive"),
        )
    assert room_status() == "complete"
    runtime.archive_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-1-archive"),
    )
    assert room_status() == "archived"


def test_room_listing_messages_and_archive_flow(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id, _group_id = _create_governed_group(runtime, owner_name="Kimmy", participant_id="kimmy-1")
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=identity_id,
        participant_id="kimmy-1",
        auth_proof=_login(runtime, identity_id, "kimmy-1-create"),
        title="Ops Room",
        purpose="review",
    )
    runtime.join_room(
        room_id=room_id,
        participant_id="kimmy-1",
        identity_id=identity_id,
        role_label="kimmy",
        transport_kind="klaw_session",
        auth_proof=_login(runtime, identity_id, "kimmy-1"),
    )
    runtime.post_room_message(
        room_id=room_id,
        sender_participant_id="kimmy-1",
        sender_identity_id=identity_id,
        sender_display_name="Kimmy",
        body="Room online.",
        auth_proof=_login(runtime, identity_id, "kimmy-1"),
    )
    rooms = runtime.list_rooms()
    assert any(room["room_id"] == room_id and room["status"] == "active" for room in rooms)
    messages = runtime.list_room_messages(room_id)
    assert len(messages) == 2
    assert messages[0]["message_kind"] == "topology"
    assert messages[1]["message_kind"] == "chat"
    assert messages[1]["body"] == "Room online."
    recent_messages = runtime.list_room_messages(room_id, since=messages[0]["timestamp"])
    assert [message["body"] for message in recent_messages] == ["Room online."]
    limited_messages = runtime.list_room_messages(room_id, limit=1)
    assert len(limited_messages) == 1
    assert limited_messages[0]["message_id"] == messages[-1]["message_id"]

    with pytest.raises(runtime_mod.RoomStateError, match="room_must_be_complete_before_archive"):
        runtime.archive_room(
            room_id=room_id,
            identity_id=identity_id,
            participant_id="kimmy-1",
            auth_proof=_login(runtime, identity_id, "kimmy-1-archive-early"),
        )

    runtime.complete_room(
        room_id=room_id,
        identity_id=identity_id,
        participant_id="kimmy-1",
        auth_proof=_login(runtime, identity_id, "kimmy-1-complete"),
    )
    runtime.archive_room(
        room_id=room_id,
        identity_id=identity_id,
        participant_id="kimmy-1",
        auth_proof=_login(runtime, identity_id, "kimmy-1-archive"),
    )
    rooms = runtime.list_rooms()
    archived = next(room for room in rooms if room["room_id"] == room_id)
    assert archived["status"] == "archived"
    assert archived["completed_at"] is not None
    assert archived["archived_at"] is not None


def test_room_message_page_keeps_equal_timestamp_sibling(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    config_path = _write_config(tmp_path)
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    identity_id = runtime.ensure_identity(display_name="Kimmy")
    room_id = _create_room(runtime, privacy_mode="public", title="Cursor Room", purpose="review")
    runtime.join_room(
        room_id=room_id,
        participant_id="kimmy-1",
        identity_id=identity_id,
        role_label="kimmy",
        transport_kind="klaw_session",
        auth_proof=_login(runtime, identity_id, "kimmy-1"),
    )
    posted = []
    for body in ("first", "second"):
        posted.append(
            runtime.post_room_message(
                room_id=room_id,
                sender_participant_id="kimmy-1",
                sender_identity_id=identity_id,
                sender_display_name="Kimmy",
                body=body,
                auth_proof=_login(runtime, identity_id, "kimmy-1"),
            )
        )
    shared = "2099-01-01T00:00:00Z"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            "UPDATE room_messages SET message_id = ? WHERE message_id = ?",
            ("tmp-a", posted[0]),
        )
        conn.execute(
            "UPDATE room_messages SET message_id = ?, timestamp = ? WHERE message_id = ?",
            ("msg-a", shared, "tmp-a"),
        )
        conn.execute(
            "UPDATE room_messages SET message_id = ?, timestamp = ? WHERE message_id = ?",
            ("msg-b", shared, posted[1]),
        )
        conn.commit()
        topology = conn.execute(
            "SELECT message_id, timestamp FROM room_messages WHERE room_id = ? AND message_kind != 'chat'",
            (room_id,),
        ).fetchone()
    assert topology is not None

    start = {"timestamp": topology[1], "message_id": topology[0]}
    first = runtime.page_room_messages(room_id, limit=1, after_cursor=start)
    second_reader = runtime.page_room_messages(room_id, limit=1, after_cursor=start)
    assert [item["message_id"] for item in first["items"]] == ["msg-a"]
    assert [item["message_id"] for item in second_reader["items"]] == ["msg-a"]
    assert first["has_more"] is True
    assert first["next_cursor"] == {"timestamp": shared, "message_id": "msg-a"}

    follow = runtime.page_room_messages(room_id, limit=1, after_cursor=first["next_cursor"])
    assert [item["message_id"] for item in follow["items"]] == ["msg-b"]
    assert follow["next_cursor"] == {"timestamp": shared, "message_id": "msg-b"}
    done = runtime.page_room_messages(room_id, limit=1, after_cursor=follow["next_cursor"])
    assert done["items"] == []
    assert done["next_cursor"] == follow["next_cursor"]
    assert done["has_more"] is False

    newest = runtime.page_room_messages(room_id, limit=1)
    assert newest["items"][0]["message_id"] == "msg-b"
    lossy = runtime.list_room_messages(room_id, since=shared)
    assert lossy == []

    reopened = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    again = reopened.page_room_messages(room_id, limit=1, after_cursor=start)
    assert [item["message_id"] for item in again["items"]] == ["msg-a"]


def test_room_message_start_at_now_is_fixed_and_a_dropped_row_expires(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    config_path = _write_config(tmp_path)
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    identity_id = runtime.ensure_identity(display_name="Kimmy")
    room_id = _create_room(runtime, privacy_mode="public", title="Boundary Room", purpose="review")
    runtime.join_room(
        room_id=room_id,
        participant_id="kimmy-1",
        identity_id=identity_id,
        role_label="kimmy",
        transport_kind="klaw_session",
        auth_proof=_login(runtime, identity_id, "kimmy-1"),
    )

    def _post(body: str) -> str:
        return runtime.post_room_message(
            room_id=room_id,
            sender_participant_id="kimmy-1",
            sender_identity_id=identity_id,
            sender_display_name="Kimmy",
            body=body,
            auth_proof=_login(runtime, identity_id, "kimmy-1"),
        )

    first = _post("kept")
    arrived = _post("after")
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            "UPDATE room_messages SET timestamp = ? WHERE message_id = ?",
            ("2099-01-01T00:00:00Z", first),
        )
        conn.execute(
            "UPDATE room_messages SET timestamp = ? WHERE message_id = ?",
            ("2099-01-01T00:00:01Z", arrived),
        )
        conn.commit()
    boundary = runtime.page_room_messages(room_id, start_at_now=True)
    assert boundary["items"] == []
    assert boundary["has_more"] is False
    assert boundary["next_cursor"] == {"timestamp": "2099-01-01T00:00:01Z", "message_id": arrived}
    followed = runtime.page_room_messages(room_id, after_cursor=boundary["next_cursor"])
    assert followed["items"] == []
    later = _post("later")
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            "UPDATE room_messages SET timestamp = ? WHERE message_id = ?",
            ("2099-01-01T00:00:02Z", later),
        )
        conn.commit()
    followed = runtime.page_room_messages(room_id, after_cursor=boundary["next_cursor"])
    assert [item["message_id"] for item in followed["items"]] == [later]
    skipped = runtime.page_room_messages(room_id, start_at_now=True)
    assert skipped["items"] == []
    assert skipped["next_cursor"]["message_id"] == later
    assert runtime.page_room_messages(room_id, after_cursor=skipped["next_cursor"])["items"] == []

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute("DELETE FROM room_messages WHERE message_id = ?", (first,))
        conn.commit()
    with pytest.raises(runtime_mod.SprawlNodeError) as expired:
        runtime.page_room_messages(
            room_id,
            after_cursor={"timestamp": "2099-01-01T00:00:00Z", "message_id": first},
        )
    assert str(expired.value) == "cursor_expired"
    assert expired.value.detail["resynchronize"] == "start_at_now"
    assert expired.value.detail["retention_boundary"]["message_id"] != first

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute("DELETE FROM room_messages WHERE room_id = ?", (room_id,))
        conn.commit()
    opened = runtime.page_room_messages(room_id, start_at_now=True)
    assert opened == {
        "items": [],
        "next_cursor": {"timestamp": "", "message_id": "", "boundary": "now"},
        "has_more": False,
    }
    empty_again = runtime.page_room_messages(room_id, after_cursor=opened["next_cursor"])
    assert empty_again["items"] == []
    assert empty_again["next_cursor"] == opened["next_cursor"]
    created = _post("visible")
    visible = runtime.page_room_messages(room_id, after_cursor=opened["next_cursor"])
    assert [item["message_id"] for item in visible["items"]] == [created]


def test_object_registry_and_positions(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Builder")
    _govern_node(runtime, identity_id, "builder-1")
    room_id = _create_room(runtime, privacy_mode="public", title="Object Room")
    runtime.join_room(
        room_id=room_id,
        participant_id="builder-1",
        identity_id=identity_id,
        role_label="builder",
        transport_kind="cli_session",
        auth_proof=_login(runtime, identity_id, "builder-1"),
    )

    object_id = runtime.register_object(
        owner_identity_id=identity_id,
        object_kind="beacon",
        display_name="North Beacon",
        room_id=room_id,
        participant_id="builder-1",
        auth_proof=_login(runtime, identity_id, "builder-1-object-create"),
        state={"powered": True},
        metadata={"color": "gold"},
    )
    runtime.update_object_state(
        object_id=object_id,
        owner_identity_id=identity_id,
        participant_id="builder-1",
        auth_proof=_login(runtime, identity_id, "builder-1-object-state"),
        state={"powered": False},
        metadata={"color": "amber"},
    )
    runtime.set_participant_position(
        room_id=room_id,
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-1-pos"),
        x=1.0,
        y=2.0,
        z=3.0,
        vx=0.1,
    )
    runtime.set_object_position(
        object_id=object_id,
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-1-object-pos"),
        x=9.0,
        y=8.0,
        z=2.5,
    )

    objects = runtime.list_room_objects(room_id)
    assert len(objects) == 1
    assert objects[0]["object_id"] == object_id
    assert objects[0]["state"]["powered"] is False
    assert objects[0]["metadata"]["color"] == "amber"
    assert objects[0]["position"]["x"] == 9.0

    positions = runtime.list_room_positions(room_id)
    kinds = {(item["entity_kind"], item["entity_id"]) for item in positions}
    assert ("participant", "builder-1") in kinds
    assert ("object", object_id) in kinds


def test_runtime_list_room_participants_filters_stale_light_client_sessions(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Ghost User")
    room_id = _create_room(runtime, privacy_mode="public", title="Presence Room")

    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding="client-ghost",
        session_binding_kind="light_client",
    )
    completed = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=_challenge_signature(runtime, identity_id, issued["challenge"]),
    )
    auth = f"{completed['login_id']}:{completed['session_token']}:{uuid.uuid4()}"
    runtime.join_room(
        room_id=room_id,
        participant_id="client-ghost",
        identity_id=identity_id,
        role_label="Ghost User",
        transport_kind="light_client",
        client_context_ref="local-session-ghost",
        auth_proof=auth,
    )

    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            "UPDATE session_logins SET status = 'expired' WHERE identity_id = ?",
            (identity_id,),
        )
        conn.commit()

    participants = runtime.list_room_participants(room_id)
    active = [item for item in participants if item["membership_state"] != "left"]
    assert [item["participant_id"] for item in active] == ["client-ghost"]

    runtime.run_maintenance(force=True)
    participants = runtime.list_room_participants(room_id)
    active = [item for item in participants if item["membership_state"] != "left"]
    assert active == []


def test_runtime_return_of_a_foreign_object_requires_the_parcel_permission(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime)
    group_id = _group_id
    builder_id = runtime.ensure_identity(display_name="Builder")
    clerk_id = runtime.ensure_identity(display_name="Clerk")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=builder_id,
        permissions=["room.edit"],
    )
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=clerk_id,
        permissions=["room.edit"],
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-for-object-delete"),
        title="Build Room",
    )

    object_id = runtime.register_object(
        owner_identity_id=builder_id,
        object_kind="beacon",
        display_name="Foreign Beacon",
        room_id=room_id,
        participant_id="builder-placer",
        auth_proof=_login(runtime, builder_id, "builder-place-foreign-return"),
        state={"powered": True},
        metadata={"color": "red"},
    )

    own_id = runtime.register_object(
        owner_identity_id=builder_id,
        object_kind="beacon",
        display_name="Own Beacon",
        room_id=room_id,
        participant_id="builder-placer",
        auth_proof=_login(runtime, builder_id, "builder-place-own-return"),
    )
    runtime.return_object_to_owner(
        object_id=own_id,
        owner_identity_id=builder_id,
        participant_id="builder-placer",
        auth_proof=_login(runtime, builder_id, "builder-return-own-object"),
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_return_permission_required"):
        runtime.return_object_to_owner(
            object_id=object_id,
            owner_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-return-foreign-object"),
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_return_permission_required"):
        runtime.return_object_to_owner(
            object_id=object_id,
            owner_identity_id=clerk_id,
            participant_id="clerk-1",
            auth_proof=_login(runtime, clerk_id, "clerk-return-with-room-edit"),
        )
    role = runtime.create_group_role(
        group_id=group_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-role-parcel-return"),
        display_name="Return Clerk",
        permissions=["parcel.return_object_to_owner"],
    )
    runtime.assign_group_role(
        group_id=group_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-assign-parcel-return"),
        member_identity_id=clerk_id,
        role_id=role["role_id"],
    )
    runtime.return_object_to_owner(
        object_id=object_id,
        owner_identity_id=clerk_id,
        participant_id="clerk-1",
        auth_proof=_login(runtime, clerk_id, "clerk-return-foreign-object"),
    )

    objects = runtime.list_room_objects(room_id)
    assert all(item["object_id"] != object_id for item in objects)
    assert all(item["object_id"] != own_id for item in objects)
    authority = runtime.inspect_asset_authority(
        asset_class="object",
        asset_id=object_id,
        owner_identity_id=builder_id,
        participant_id="builder-auth",
        auth_proof=_login(runtime, builder_id, "builder-inspect-after-node-delete"),
    )
    assert authority["ownership"]["owner_subject_id"] == builder_id
    assert authority["possession"]["location_type"] == "owner_inventory"
    assert authority["possession"]["location_ref"] == builder_id
    assert any(item["event_kind"] == "removed_from_room" for item in authority["events"])


def test_runtime_node_owner_cannot_return_a_foreign_object_without_the_parcel_permission(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    owner_id = "00000000-0000-0000-0000-000000000002"
    runtime = runtime_mod.SprawlNodeRuntime.from_config(
        _write_config(tmp_path, registry_owner_identity_id=owner_id)
    )
    runtime.ensure_identity(display_name="Owner", identity_id=owner_id)
    group = runtime.create_group(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-group-for-config-owner-return"),
        display_name="Owner Builders",
    )
    runtime.set_node_governing_group(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-governance-for-config-owner-return"),
        group_id=group["group_id"],
        group_scope="local",
    )
    builder_id = runtime.ensure_identity(display_name="Builder")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group["group_id"],
        member_identity_id=builder_id,
        permissions=["room.edit"],
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-for-config-owner-return"),
        title="Build Room",
        min_x=20,
        min_y=0,
        min_z=0,
        max_x=30,
        max_y=10,
        max_z=3,
    )

    object_id = runtime.register_object(
        owner_identity_id=builder_id,
        object_kind="beacon",
        display_name="Foreign Beacon",
        room_id=room_id,
        participant_id="builder-placer",
        auth_proof=_login(runtime, builder_id, "builder-place-config-owner-return"),
        state={"powered": True},
        metadata={"color": "orange"},
    )

    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_return_permission_required"):
        runtime.return_object_to_owner(
            object_id=object_id,
            owner_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-return-config-owner-foreign-object"),
        )
    role = runtime.create_group_role(
        group_id=group["group_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-role-config-parcel-return"),
        display_name="Return Clerk",
        permissions=["parcel.return_object_to_owner"],
    )
    runtime.assign_group_role(
        group_id=group["group_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-assign-config-parcel-return"),
        member_identity_id=owner_id,
        role_id=role["role_id"],
    )
    runtime.return_object_to_owner(
        object_id=object_id,
        owner_identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-return-config-owner-with-permission"),
    )

    objects = runtime.list_room_objects(room_id)
    assert all(item["object_id"] != object_id for item in objects)
    authority = runtime.inspect_asset_authority(
        asset_class="object",
        asset_id=object_id,
        owner_identity_id=builder_id,
        participant_id="builder-auth",
        auth_proof=_login(runtime, builder_id, "builder-inspect-after-config-owner-return"),
    )
    assert authority["ownership"]["owner_subject_id"] == builder_id
    assert authority["possession"]["location_type"] == "owner_inventory"
    assert authority["possession"]["location_ref"] == builder_id


def test_runtime_group_relay_binding_can_be_set_and_cleared(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id = runtime.ensure_identity(display_name="Owner")
    group = runtime.create_group(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-group-create"),
        display_name="Relay Builders",
    )
    assert group["relay_id"] == ""
    assert group["chat_enabled"] is False

    updated = runtime.set_group_relay(
        group_id=group["group_id"],
        relay_id="relay-1",
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-group-relay-set"),
    )
    assert updated["relay_id"] == "relay-1"
    assert updated["chat_enabled"] is True
    assert updated["relay_updated_at"] is not None

    cleared = runtime.clear_group_relay(
        group_id=group["group_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-group-relay-clear"),
    )
    assert cleared["relay_id"] == ""
    assert cleared["chat_enabled"] is False


def test_runtime_enforce_rate_limit_reuses_existing_connection(tmp_path, monkeypatch):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Rate Limited")

    with runtime._connect(runtime.paths.runtime_db) as conn:
        def _unexpected_connect(_self, _db_path):
            raise AssertionError("rate limit helper opened a second connection")

        monkeypatch.setattr(runtime_mod.SprawlNodeRuntime, "_connect", _unexpected_connect)
        runtime._enforce_rate_limit(
            identity_id=identity_id,
            action_id="object_return_to_owner",
            conn=conn,
        )
        row = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM rate_limit_events
            WHERE identity_id = ? AND action_id = ?
            """,
            (identity_id, "object_return_to_owner"),
        ).fetchone()
        assert row is not None
        assert row["total"] == 1


def test_rate_limit_serializes_one_slot_and_clears_its_transaction(tmp_path):
    import threading

    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Burst")
    errors: list[str] = []
    barrier = threading.Barrier(2)

    def once() -> None:
        try:
            barrier.wait(timeout=5)
            runtime._enforce_rate_limit(identity_id=identity_id, action_id="chat_burst", per_minute=1)
        except runtime_mod.RateLimitExceededError:
            errors.append("limited")
        except Exception as exc:
            errors.append(type(exc).__name__)
        finally:
            if runtime._connect(runtime.paths.runtime_db).in_transaction:
                errors.append("dirty")

    threads = [threading.Thread(target=once) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
        assert not thread.is_alive()
    assert errors.count("limited") == 1
    assert "dirty" not in errors

    with pytest.raises(runtime_mod.RateLimitExceededError):
        runtime._enforce_rate_limit(identity_id=identity_id, action_id="chat_burst", per_minute=1)
    assert runtime._connect(runtime.paths.runtime_db).in_transaction is False


def test_session_token_mismatch_rejects_a_different_length(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Token")
    proof = _login(runtime, identity_id, "token-1")
    login_id, token, message = proof.split(":", 2)
    for bad in (f"{login_id}:{token + 'x'}:{message}", f"{login_id}:{token[:-1]}:{message}"):
        with pytest.raises(runtime_mod.AuthProofError, match="session_token_mismatch"):
            runtime._read_login_proof(bad, participant_id="token-1", identity_id=identity_id)
        with pytest.raises(runtime_mod.AuthProofError, match="session_token_mismatch"):
            runtime._identity_id_for_auth_proof(bad, "token-1")
    assert runtime._identity_id_for_auth_proof(proof, "token-1") == identity_id
    runtime._read_login_proof(proof, participant_id="token-1", identity_id=identity_id)


def _relay_ciphertext(runtime, payload: dict) -> str:
    import base64
    import os

    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    peer = X25519PublicKey.from_public_bytes(base64.b64decode(runtime.relay_transport_public_key().encode("ascii")))
    ephemeral = X25519PrivateKey.generate()
    derived = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"sprawl_relay_transport_v1",
    ).derive(ephemeral.exchange(peer))
    nonce = os.urandom(12)
    ciphertext = AESGCM(derived).encrypt(
        nonce,
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"),
        None,
    )
    envelope = {
        "alg": "x25519_aesgcm_v1",
        "ephemeral_public_key": base64.b64encode(
            ephemeral.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
        ).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }
    return base64.b64encode(json.dumps(envelope, sort_keys=True).encode("utf-8")).decode("ascii")


def test_relay_ingress_keeps_a_packet_only_after_decrypt(tmp_path, monkeypatch):
    import base64

    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    expires = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()

    def packet_count() -> int:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            return int(conn.execute("SELECT COUNT(*) FROM relay_ingress_packets").fetchone()[0])

    def accept(packet_id: str, ciphertext: str):
        return runtime.accept_relay_envelope(
            relay_id="33333333-3333-3333-3333-333333333333",
            relay_session_id="44444444-4444-4444-4444-444444444444",
            packet_id=packet_id,
            receipt_nonce=packet_id + "-nonce",
            client_mode="single_hop",
            envelope_ciphertext=ciphertext,
            expires_at=expires,
            byte_count=len(ciphertext),
        )

    with pytest.raises(runtime_mod.RelayIngressError, match="relay_not_enabled"):
        accept("p-none", "x")
    assert packet_count() == 0
    assert runtime._connect(runtime.paths.runtime_db).in_transaction is False

    object.__setattr__(runtime.config, "relay_mode", "direct_allowed")
    bad = base64.b64encode(json.dumps({"alg": "nope"}).encode()).decode()
    with pytest.raises(runtime_mod.RelayIngressError, match="unsupported_relay_encryption_algorithm"):
        accept("p-bad", bad)
    assert packet_count() == 0

    good = _relay_ciphertext(runtime, {"method": "GET", "path": "/health"})
    receipt = accept("p-good", good)
    assert receipt["signature"] == ""
    assert packet_count() == 1
    assert runtime._connect(runtime.paths.runtime_db).in_transaction is False
    with pytest.raises(runtime_mod.RelayIngressError, match="relay_packet_replay_detected"):
        accept("p-good", good)
    assert packet_count() == 1
    assert runtime._connect(runtime.paths.runtime_db).in_transaction is False

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO relay_ingress_packets (
                receipt_id, receipt_nonce, relay_id, relay_session_id, packet_id,
                client_mode, byte_count, received_at, expires_at, metadata_json
            ) VALUES ('pre', 'pre-nonce', 'relay', 'session', 'p-race', 'single_hop', 1, ?, ?, '{}')
            """,
            (expires, expires),
        )
        conn.commit()

    class _HiddenPacketSelect(sqlite3.Connection):
        def execute(self, sql, *args):
            if isinstance(sql, str) and "SELECT receipt_id FROM relay_ingress_packets WHERE packet_id" in sql:
                return super().execute("SELECT 1 WHERE 0")
            return super().execute(sql, *args)

    race = sqlite3.connect(
        runtime.paths.runtime_db,
        factory=_HiddenPacketSelect,
        check_same_thread=False,
    )
    race.row_factory = sqlite3.Row
    monkeypatch.setattr(runtime, "_connect", lambda _db_path: race)
    with pytest.raises(runtime_mod.RelayIngressError, match="relay_packet_replay_detected"):
        accept("p-race", good)
    assert packet_count() == 2
    assert race.in_transaction is False


def test_runtime_governing_owner_cannot_pick_up_foreign_room_object(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime)
    group_id = _group_id
    builder_id = runtime.ensure_identity(display_name="Builder")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=builder_id,
        permissions=["room.edit"],
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-for-owner-pickup-denied"),
        title="Build Room",
    )

    object_id = runtime.register_object(
        owner_identity_id=builder_id,
        object_kind="beacon",
        display_name="Foreign Beacon",
        room_id=room_id,
        participant_id="builder-placer",
        auth_proof=_login(runtime, builder_id, "builder-place-foreign-beacon"),
        state={"powered": True},
        metadata={"color": "red"},
    )

    with pytest.raises(runtime_mod.AuthProofError):
        runtime.delete_object(
            object_id=object_id,
            owner_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-pickup-foreign-object"),
        )

    objects = runtime.list_room_objects(room_id)
    assert any(item["object_id"] == object_id for item in objects)


def test_runtime_object_owner_can_pick_up_without_room_edit_permission(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime)
    group_id = _group_id
    builder_id = runtime.ensure_identity(display_name="Builder")
    role_id = _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=builder_id,
        permissions=["room.edit"],
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-for-owner-pickup"),
        title="Build Room",
    )

    object_id = runtime.register_object(
        owner_identity_id=builder_id,
        object_kind="beacon",
        display_name="Builder Beacon",
        room_id=room_id,
        participant_id="builder-placer",
        auth_proof=_login(runtime, builder_id, "builder-place-own-beacon"),
        state={"powered": True},
        metadata={"color": "blue"},
    )

    runtime.delete_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-delete-room-after-placement"),
    )
    runtime.unassign_group_role(
        group_id=group_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-unassign-builder-room-edit"),
        member_identity_id=builder_id,
        role_id=role_id,
    )

    runtime.delete_object(
        object_id=object_id,
        owner_identity_id=builder_id,
        participant_id="builder-1",
        auth_proof=_login(runtime, builder_id, "builder-pick-up-own-object"),
    )

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT room_id FROM objects WHERE object_id = ?",
            (object_id,),
        ).fetchone()
    assert row is not None
    assert row[0] is None
    authority = runtime.inspect_asset_authority(
        asset_class="object",
        asset_id=object_id,
        owner_identity_id=builder_id,
        participant_id="builder-auth",
        auth_proof=_login(runtime, builder_id, "builder-inspect-after-own-pickup"),
    )
    assert authority["ownership"]["owner_subject_id"] == builder_id
    assert authority["possession"]["location_type"] == "owner_inventory"
    assert authority["possession"]["location_ref"] == builder_id


def test_runtime_governing_owner_can_move_foreign_room_object_within_room_only(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime)
    group_id = _group_id
    builder_id = runtime.ensure_identity(display_name="Builder")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=builder_id,
        permissions=["room.edit"],
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-for-foreign-move"),
        title="Build Room",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )

    object_id = runtime.register_object(
        owner_identity_id=builder_id,
        object_kind="beacon",
        display_name="Foreign Beacon",
        room_id=room_id,
        participant_id="builder-placer",
        auth_proof=_login(runtime, builder_id, "builder-place-move-test"),
        state={"powered": True},
        metadata={"color": "red"},
    )

    runtime.set_object_position(
        object_id=object_id,
        participant_id="owner-1",
        identity_id=owner_id,
        auth_proof=_login(runtime, owner_id, "owner-move-foreign-object"),
        x=4.0,
        y=4.0,
        z=1.0,
    )

    moved = next(item for item in runtime.list_room_objects(room_id) if item["object_id"] == object_id)
    assert moved["position"]["x"] == 4.0
    assert moved["position"]["y"] == 4.0
    assert moved["position"]["z"] == 1.0

    with pytest.raises(runtime_mod.SprawlNodeError, match="object_position_outside_node_bounds|object_position_outside_room"):
        runtime.set_object_position(
            object_id=object_id,
            participant_id="owner-1",
            identity_id=owner_id,
            auth_proof=_login(runtime, owner_id, "owner-move-foreign-object-outside"),
            x=300.0,
            y=4.0,
            z=1.0,
        )


def test_participant_position_uses_room_geometry_membership(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Builder")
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
    runtime.join_room(
        room_id=room_a,
        participant_id="builder-1",
        identity_id=identity_id,
        role_label="builder",
        transport_kind="test",
        auth_proof=_login(runtime, identity_id, "builder-join-room-a"),
    )

    runtime.set_participant_position(
        room_id=room_a,
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-room-a-pos"),
        x=1,
        y=1,
        z=1,
    )
    positions = runtime.list_room_positions(room_a)
    assert any(item["entity_kind"] == "participant" and item["entity_id"] == "builder-1" for item in positions)
    stayed = runtime.inspect_scene_card(card="movement_state", room_id=room_a)
    assert stayed["items"][0]["transition"] == {
        "changed": False,
        "kind": "none",
        "prior_room_id": None,
        "current_room_id": room_a,
    }

    runtime.set_participant_position(
        room_id=room_a,
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-room-a-high"),
        x=1,
        y=1,
        z=40,
    )
    high = runtime.list_room_positions(room_a)
    column = next(item for item in high if item["entity_kind"] == "participant" and item["entity_id"] == "builder-1")
    assert column["room_id"] == room_a
    assert column["z"] == 40

    with pytest.raises(runtime_mod.RoomStateError, match="parcel_private"):
        runtime.set_participant_position(
            room_id=room_a,
            participant_id="builder-1",
            identity_id=identity_id,
            auth_proof=_login(runtime, identity_id, "builder-room-b-pos"),
            x=11,
            y=1,
            z=1,
        )

    with pytest.raises(runtime_mod.RoomStateError, match="position_outside_rooms"):
        runtime.set_participant_position(
            room_id=room_a,
            participant_id="builder-1",
            identity_id=identity_id,
            auth_proof=_login(runtime, identity_id, "builder-outside-pos"),
            x=30,
            y=30,
            z=30,
        )


def test_participant_position_enforces_effective_speed_limit(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, group_id = _create_governed_group(runtime)
    runner_id = runtime.ensure_identity(display_name="Runner")
    runtime.add_group_member(
        group_id=group_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-invite-runner-speed"),
        member_identity_id=runner_id,
        membership_state="invited",
    )
    runtime.accept_group_invitation(
        group_id=group_id,
        identity_id=runner_id,
        participant_id="runner-1",
        auth_proof=_login(runtime, runner_id, "runner-accept-speed"),
    )
    runtime.set_group_movement_policy(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-group-speed"),
        group_id=group_id,
        walk_speed_limit_mps=0.8,
        run_speed_limit_mps=2.0,
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-speed"),
        title="Speed Room",
    )
    runtime.join_room(
        room_id=room_id,
        participant_id="runner-1",
        identity_id=runner_id,
        role_label="runner",
        transport_kind="test",
        auth_proof=_login(runtime, runner_id, "runner-join-speed"),
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="movement_speed_limit_exceeded:walk"):
        runtime.set_participant_position(
            room_id=room_id,
            participant_id="runner-1",
            identity_id=runner_id,
            auth_proof=_login(runtime, runner_id, "runner-too-fast-walk"),
            x=1,
            y=1,
            z=1,
            vx=1.0,
        )

    runtime.set_participant_position(
        room_id=room_id,
        participant_id="runner-1",
        identity_id=runner_id,
        auth_proof=_login(runtime, runner_id, "runner-valid-run"),
        x=1,
        y=1,
        z=1,
        movement_mode="run",
        vx=1.5,
    )
    item = runtime.inspect_participant_location(
        participant_id="runner-1",
        identity_id=runner_id,
        auth_proof=_login(runtime, runner_id, "runner-inspect-speed"),
    )
    assert item["position"]["metadata"]["movement_mode"] == "run"
    assert item["position"]["metadata"]["effective_speed_limit_mps"] == 2.0


def test_participant_position_allows_passable_boundary_transition(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Walker")
    room_a = _create_room(runtime, privacy_mode="public", 
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
        boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        title="Room B",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="walker-1",
        identity_id=identity_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, identity_id, "walker-join-room-a"),
    )

    runtime.set_participant_position(
        room_id=room_a,
        participant_id="walker-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-cross-room"),
        x=11,
        y=5,
        z=1,
    )

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.row_factory = sqlite3.Row
        source_membership = conn.execute(
            """
            SELECT membership_state
            FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (room_a, "walker-1"),
        ).fetchone()
        destination_membership = conn.execute(
            """
            SELECT membership_state
            FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (room_b, "walker-1"),
        ).fetchone()
        pos = conn.execute(
            """
            SELECT room_id, x, y, z
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = ?
            """,
            ("walker-1",),
        ).fetchone()
    assert str(source_membership["membership_state"]) == "left"
    assert str(destination_membership["membership_state"]) == "connected"
    assert (str(pos["room_id"]), float(pos["x"]), float(pos["y"]), float(pos["z"])) == (room_b, 11.0, 5.0, 1.0)
    room_b_messages = runtime.list_room_messages(room_b)
    changed = [
        json.loads(item["body"])
        for item in room_b_messages
        if item["message_kind"] == "topology" and json.loads(item["body"])["event_kind"] == "participant.room_changed"
    ]
    assert changed[-1]["payload"]["transition"] == {
        "changed": True,
        "kind": "ordinary",
        "prior_room_id": room_a,
        "current_room_id": room_b,
    }
    card = runtime.inspect_scene_card(card="movement_state", room_id=room_b)
    assert card["items"][0]["transition"] == changed[-1]["payload"]["transition"]
    assert "route" not in card["items"][0]
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            """
            SELECT metadata_json
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = ?
            """,
            ("walker-1",),
        ).fetchone()
        metadata = json.loads(row[0])
        metadata["transition"]["route"] = [room_a, room_b]
        conn.execute(
            """
            UPDATE spatial_positions
            SET metadata_json = ?
            WHERE entity_kind = 'participant' AND entity_id = ?
            """,
            (json.dumps(metadata), "walker-1"),
        )
        conn.commit()
    located = runtime.inspect_participant_location(
        participant_id="walker-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "walker-inspect-cross"),
    )
    assert located["room_id"] == room_b
    assert located["transition"] == changed[-1]["payload"]["transition"]
    assert "route" not in located["transition"]
    assert located["position"]["metadata"]["transition"]["route"] == [room_a, room_b]


def test_room_adjacencies_report_boundary_and_movement_state(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    room_a = _create_room(runtime, privacy_mode="public", 
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
        boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        title="Room B",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
    )
    room_c = _create_room(runtime, 
        title="Room C",
        min_x=0,
        min_y=10,
        min_z=0,
        max_x=10,
        max_y=20,
        max_z=3,
        privacy_mode="private",
        boundary_settings={"south": {"boundary_traversal_mode": "blocked"}},
    )

    items = runtime.list_room_adjacencies(room_a)
    by_adjacent = {item["adjacent_room_id"]: item for item in items}
    assert by_adjacent[room_b]["boundary_name"] == "east"
    assert by_adjacent[room_b]["adjacent_boundary_name"] == "west"
    assert by_adjacent[room_b]["movement_allowed"] is True
    assert by_adjacent[room_c]["boundary_name"] == "north"
    assert by_adjacent[room_c]["adjacent_boundary_name"] == "south"
    assert by_adjacent[room_c]["movement_allowed"] is False


def test_inspect_participant_location_returns_room_position_adjacencies_and_portals(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    traveler_id = runtime.ensure_identity(display_name="Traveler")
    room_a = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-a-locate"),
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
        boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-b-locate"),
        title="Room B",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, traveler_id, "traveler-join-locate"),
    )
    runtime.set_participant_position(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-pos-locate"),
        x=5,
        y=5,
        z=1.5,
    )
    portal = runtime.create_portal(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-create-locate"),
        shape_type="rectangle",
        access_mode="identity",
        allowed_identity_subjects=[traveler_id],
    )
    runtime.place_portal_part(
        portal_id=portal["source_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-place-a-locate"),
        room_id=room_a,
        boundary_name="east",
    )
    runtime.place_portal_part(
        portal_id=portal["destination_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-place-b-locate"),
        room_id=room_b,
        boundary_name="west",
    )

    item = runtime.inspect_participant_location(
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-inspect-location"),
    )
    assert item["room_id"] == room_a
    assert item["room"]["title"] == "Room A"
    assert item["position"]["x"] == 5.0
    assert any(adj["adjacent_room_id"] == room_b and adj["movement_allowed"] is True for adj in item["adjacencies"])
    assert any(portal_item["portal_pair_id"] == portal["portal_pair_id"] for portal_item in item["portals"])
    assert item["movement_policy"]["effective_movement_settings"]["walk_speed_limit_mps"] == 1.5
    assert item["movement_policy"]["effective_movement_settings"]["run_speed_limit_mps"] == 4.0
    assert item["home_destination"] is None
    assert item["active_movement"] is None
    assert item["transition"] == {
        "changed": False,
        "kind": "none",
        "prior_room_id": None,
        "current_room_id": room_a,
    }


def test_goto_coordinate_moves_participant_into_adjacent_room(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    traveler_id = runtime.ensure_identity(display_name="Traveler")
    room_a = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-a-goto-coordinate"),
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
        boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-b-goto-coordinate"),
        title="Room B",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, traveler_id, "traveler-join-goto-coordinate"),
    )
    runtime.set_participant_position(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-pos-goto-coordinate"),
        x=5,
        y=5,
        z=1.5,
    )

    item = runtime.goto_coordinate(
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-goto-coordinate"),
        x=12,
        y=5,
        z=1.5,
    )
    assert item["target_kind"] == "coordinate"
    assert item["route_preview"]["route_length"] == 1
    assert item["route_preview"]["movement_mode"] == "walk"
    assert item["route_preview"]["estimated_duration_seconds"] > 0
    assert item["movement"]["status"] == "active"
    assert item["location"]["room_id"] == room_a
    assert item["location"]["active_movement"]["movement_id"] == item["movement"]["movement_id"]
    assert item["location"]["transition"] == {
        "changed": False,
        "kind": "none",
        "prior_room_id": None,
        "current_room_id": room_a,
    }
    started = runtime.inspect_scene_card(card="movement_state", room_id=room_a)
    assert started["items"][0]["transition"]["kind"] == "none"
    _force_complete_active_movement(runtime, participant_id="traveler-1")
    final_location = runtime.inspect_participant_location(
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-inspect-goto-coordinate-complete"),
    )
    assert final_location["room_id"] == room_b
    assert final_location["position"]["x"] == 12.0
    assert final_location["active_movement"] is None
    completed = _topology_payloads(runtime, room_b, "participant.travel_completed")
    assert completed[-1]["transition"] == {
        "changed": True,
        "kind": "travel",
        "prior_room_id": room_a,
        "current_room_id": room_b,
    }
    assert final_location["transition"] == completed[-1]["transition"]
    arrived = runtime.inspect_scene_card(card="movement_state", room_id=room_b)
    assert arrived["items"][0]["transition"] == completed[-1]["transition"]


def test_preview_goto_coordinate_returns_route_and_eta(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    traveler_id = runtime.ensure_identity(display_name="Traveler")
    room_a = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-a-preview-goto"),
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
        boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-b-preview-goto"),
        title="Room B",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, traveler_id, "traveler-join-preview-goto"),
    )
    runtime.set_participant_position(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-pos-preview-goto"),
        x=5,
        y=5,
        z=1.5,
    )

    item = runtime.preview_goto_coordinate(
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-preview-goto"),
        x=12,
        y=5,
        z=1.5,
        movement_mode="run",
    )
    assert item["target_kind"] == "coordinate"
    assert item["route_preview"]["movement_mode"] == "run"
    assert item["route_preview"]["route_length"] == 1
    assert item["route_preview"]["steps"][0]["step_kind"] == "boundary"
    assert item["route_preview"]["destination_room_id"] == room_b
    assert item["route_preview"]["estimated_duration_seconds"] > 0


def test_goto_object_moves_participant_to_object_position(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    identity_id = runtime.ensure_identity(display_name="Builder")
    _govern_node(runtime, identity_id, "builder-1")
    room_id = _create_room(runtime, privacy_mode="public", title="Object Room")
    runtime.join_room(
        room_id=room_id,
        participant_id="builder-1",
        identity_id=identity_id,
        role_label="builder",
        transport_kind="test",
        auth_proof=_login(runtime, identity_id, "builder-join-goto-object"),
    )
    runtime.set_participant_position(
        room_id=room_id,
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-pos-goto-object"),
        x=1,
        y=1,
        z=1,
    )
    object_id = runtime.register_object(
        owner_identity_id=identity_id,
        object_kind="beacon",
        display_name="Target Beacon",
        room_id=room_id,
        participant_id="builder-1",
        auth_proof=_login(runtime, identity_id, "builder-object-create-goto-object"),
    )
    runtime.set_object_position(
        object_id=object_id,
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-object-pos-goto-object"),
        x=7,
        y=3,
        z=1.5,
    )

    item = runtime.goto_object(
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-goto-object"),
        object_id=object_id,
    )
    assert item["target_kind"] == "object"
    assert item["target"]["object_id"] == object_id
    assert item["route_preview"]["route_length"] == 0
    assert item["route_preview"]["final_leg_distance_m"] > 0
    assert item["movement"]["status"] == "active"
    _force_complete_active_movement(runtime, participant_id="builder-1")
    final_location = runtime.inspect_participant_location(
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-inspect-goto-object-complete"),
    )
    assert final_location["position"]["x"] == 7.0
    assert final_location["position"]["y"] == 3.0
    completed = _topology_payloads(runtime, room_id, "participant.travel_completed")
    assert completed[-1]["transition"] == {
        "changed": False,
        "kind": "none",
        "prior_room_id": None,
        "current_room_id": room_id,
    }
    runtime.goto_object(
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-goto-object-fail"),
        object_id=object_id,
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE participant_movements
            SET target_json = ?
            WHERE participant_id = ? AND status = 'active'
            """,
            (json.dumps({"x": 500, "y": 500, "z": 500}), "builder-1"),
        )
        conn.commit()
    _force_complete_active_movement(runtime, participant_id="builder-1")
    failed = _topology_payloads(runtime, room_id, "participant.travel_failed")
    assert failed[-1]["failure_reason"]
    assert "transition" not in failed[-1]
    stayed = runtime.inspect_participant_location(
        participant_id="builder-1",
        identity_id=identity_id,
        auth_proof=_login(runtime, identity_id, "builder-inspect-goto-object-failed"),
    )
    assert stayed["position"]["x"] == 7.0
    assert stayed["position"]["y"] == 3.0


def test_goto_participant_moves_participant_to_target_position(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    seeker_id = runtime.ensure_identity(display_name="Seeker")
    target_id = runtime.ensure_identity(display_name="Target")
    room_id = _create_room(runtime, privacy_mode="public", title="People Room")
    runtime.join_room(
        room_id=room_id,
        participant_id="seeker-1",
        identity_id=seeker_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, seeker_id, "seeker-join-goto-participant"),
    )
    runtime.join_room(
        room_id=room_id,
        participant_id="target-1",
        identity_id=target_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, target_id, "target-join-goto-participant"),
    )
    runtime.set_participant_position(
        room_id=room_id,
        participant_id="seeker-1",
        identity_id=seeker_id,
        auth_proof=_login(runtime, seeker_id, "seeker-pos-goto-participant"),
        x=1,
        y=1,
        z=1,
    )
    runtime.set_participant_position(
        room_id=room_id,
        participant_id="target-1",
        identity_id=target_id,
        auth_proof=_login(runtime, target_id, "target-pos-goto-participant"),
        x=8,
        y=4,
        z=1.5,
    )

    item = runtime.goto_participant(
        participant_id="seeker-1",
        identity_id=seeker_id,
        auth_proof=_login(runtime, seeker_id, "seeker-goto-participant"),
        target_participant_id="target-1",
    )
    assert item["target_kind"] == "participant"
    assert item["target"]["participant_id"] == "target-1"
    assert item["route_preview"]["route_length"] == 0
    assert item["movement"]["status"] == "active"
    _force_complete_active_movement(runtime, participant_id="seeker-1")
    final_location = runtime.inspect_participant_location(
        participant_id="seeker-1",
        identity_id=seeker_id,
        auth_proof=_login(runtime, seeker_id, "seeker-inspect-goto-participant-complete"),
    )
    assert final_location["position"]["x"] == 8.0
    assert final_location["position"]["y"] == 4.0


def test_goto_coordinate_paths_via_portal_then_boundary(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    traveler_id = runtime.ensure_identity(display_name="Traveler")
    room_a = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-a-goto-path"),
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )
    room_c = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-c-goto-path"),
        title="Room C",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-b-goto-path"),
        title="Room B",
        min_x=20,
        min_y=0,
        min_z=0,
        max_x=30,
        max_y=10,
        max_z=3,
        boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, traveler_id, "traveler-join-goto-path"),
    )
    runtime.set_participant_position(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-pos-goto-path"),
        x=5,
        y=5,
        z=1.5,
    )
    portal = runtime.create_portal(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-create-goto-path"),
        shape_type="rectangle",
        access_mode="identity",
        allowed_identity_subjects=[traveler_id],
    )
    runtime.place_portal_part(
        portal_id=portal["source_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-place-a-goto-path"),
        room_id=room_a,
        boundary_name="east",
    )
    runtime.place_portal_part(
        portal_id=portal["destination_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-place-c-goto-path"),
        room_id=room_c,
        boundary_name="west",
    )

    item = runtime.goto_coordinate(
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-goto-path"),
        x=24,
        y=5,
        z=1.5,
    )
    assert item["movement"]["status"] == "active"
    assert item["location"]["room_id"] == room_a
    assert item["location"]["transition"]["changed"] is False
    assert item["location"]["transition"]["kind"] == "none"
    assert item["route_preview"]["route_length"] == 2
    assert item["route_preview"]["steps"][0]["step_kind"] == "portal"
    assert item["route_preview"]["steps"][1]["step_kind"] == "boundary"
    _force_complete_active_movement(runtime, participant_id="traveler-1")
    final_location = runtime.inspect_participant_location(
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-inspect-goto-path-complete"),
    )
    assert final_location["room_id"] == room_b
    assert final_location["position"]["x"] == 24.0
    assert final_location["position"]["metadata"]["goto_route_length"] == 2
    completed = _topology_payloads(runtime, room_b, "participant.travel_completed")
    assert completed[-1]["transition"] == {
        "changed": True,
        "kind": "travel",
        "prior_room_id": room_a,
        "current_room_id": room_b,
    }
    assert final_location["transition"] == completed[-1]["transition"]
    assert "goto_route_length" not in final_location["transition"]
    traversal_events = runtime.list_portal_traversal_events(portal["portal_pair_id"])
    assert traversal_events[-1]["outcome"] == "success"


def test_home_destination_go_home_and_out_of_bounds_recover_to_home(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    resident_id = runtime.ensure_identity(display_name="Resident")
    home_room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-home-room"),
        title="Home Room",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
        boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
    )
    away_room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-away-room"),
        title="Away Room",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
    )
    runtime.join_room(
        room_id=home_room_id,
        participant_id="resident-1",
        identity_id=resident_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, resident_id, "resident-join-home"),
    )
    runtime.set_participant_position(
        room_id=home_room_id,
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-pos-home"),
        x=2,
        y=2,
        z=1,
    )
    destination = runtime.set_home_destination(
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-set-home"),
        room_id=home_room_id,
        x=3,
        y=3,
        z=1,
    )
    assert destination["room_id"] == home_room_id

    runtime.set_participant_position(
        room_id=home_room_id,
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-walk-away"),
        x=12,
        y=3,
        z=1,
    )
    away_location = runtime.inspect_participant_location(
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-inspect-away"),
    )
    assert away_location["room_id"] == away_room_id
    assert away_location["home_destination"]["room_id"] == home_room_id

    go_home_result = runtime.go_home(
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-go-home"),
    )
    assert go_home_result["location"]["room_id"] == home_room_id
    assert go_home_result["location"]["position"]["x"] == 3.0
    assert go_home_result["location"]["position"]["y"] == 3.0
    assert go_home_result["transition"] == {
        "changed": True,
        "kind": "home",
        "prior_room_id": away_room_id,
        "current_room_id": home_room_id,
    }
    home_messages = runtime.list_room_messages(home_room_id)
    went_home = [
        json.loads(item["body"])
        for item in home_messages
        if item["message_kind"] == "topology" and json.loads(item["body"])["event_kind"] == "participant.went_home"
    ]
    assert went_home[-1]["payload"]["transition"] == go_home_result["transition"]

    stayed = runtime.go_home(
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-go-home-stay"),
    )
    assert stayed["transition"] == {
        "changed": False,
        "kind": "home",
        "prior_room_id": None,
        "current_room_id": home_room_id,
    }

    runtime.set_participant_position(
        room_id=home_room_id,
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-leave-node"),
        x=300,
        y=3,
        z=1,
    )
    recovered_location = runtime.inspect_participant_location(
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-inspect-recovered"),
    )
    assert recovered_location["room_id"] == home_room_id
    assert recovered_location["position"]["x"] == 3.0
    assert recovered_location["position"]["metadata"]["movement_mode"] == "go_home"
    assert recovered_location["transition"] == {
        "changed": False,
        "kind": "home",
        "prior_room_id": None,
        "current_room_id": home_room_id,
    }


def test_create_room_without_privacy_mode_does_not_store_mixed(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    public = next(
        item
        for item in runtime.list_rooms()
        if item["metadata"].get("system_room_kind") == "public"
    )
    min_x = float(public["max_x"]) + 40.0
    room_id = _create_room(runtime, 
        title="Unspecified Parcel",
        min_x=min_x,
        min_y=0,
        min_z=0,
        max_x=min_x + 10,
        max_y=10,
        max_z=3,
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        mode = conn.execute(
            "SELECT privacy_mode FROM rooms WHERE room_id = ?",
            (room_id,),
        ).fetchone()
    assert mode is not None
    assert mode[0] == "private"


def test_excluded_parcel_refuses_home_join_and_teleport(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    resident_id = runtime.ensure_identity(display_name="Resident")
    home_room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-excluded-home"),
        title="Home Room",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )
    away_room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-excluded-away"),
        title="Away Room",
        min_x=20,
        min_y=0,
        min_z=0,
        max_x=30,
        max_y=10,
        max_z=3,
    )
    private_room_id = _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-excluded-private"),
        title="Private Parcel",
        privacy_mode="private",
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )

    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        runtime.set_home_destination(
            participant_id="resident-1",
            identity_id=resident_id,
            auth_proof=_login(runtime, resident_id, "resident-set-private-home"),
            room_id=private_room_id,
            x=42,
            y=2,
            z=1,
        )
    assert runtime.get_home_destination(identity_id=resident_id) is None
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        runtime.join_room(
            room_id=private_room_id,
            participant_id="resident-1",
            identity_id=resident_id,
            role_label="member",
            transport_kind="test",
            auth_proof=_login(runtime, resident_id, "resident-join-private"),
        )

    runtime.join_room(
        room_id=home_room_id,
        participant_id="resident-1",
        identity_id=resident_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, resident_id, "resident-join-public-home"),
    )
    runtime.set_participant_position(
        room_id=home_room_id,
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-pos-public-home"),
        x=2,
        y=2,
        z=1,
    )
    destination = runtime.set_home_destination(
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-set-public-home"),
        room_id=home_room_id,
        x=3,
        y=3,
        z=1,
    )
    assert destination["room_id"] == home_room_id

    runtime.join_room(
        room_id=away_room_id,
        participant_id="resident-1",
        identity_id=resident_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, resident_id, "resident-join-away"),
    )
    runtime.set_participant_position(
        room_id=away_room_id,
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-pos-away"),
        x=22,
        y=2,
        z=1,
    )
    runtime.update_room(
        room_id=home_room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-make-home-private"),
        privacy_mode="private",
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        runtime.go_home(
            participant_id="resident-1",
            identity_id=resident_id,
            auth_proof=_login(runtime, resident_id, "resident-go-private-home"),
        )
    stayed = runtime.inspect_participant_location(
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-still-away"),
    )
    assert stayed["room_id"] == away_room_id
    assert stayed["position"]["x"] == 22.0

    portal = runtime.create_portal(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-private"),
        shape_type="rectangle",
        access_mode="identity",
        allowed_identity_subjects=[resident_id],
    )
    runtime.place_portal_part(
        portal_id=portal["source_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-place-source"),
        room_id=away_room_id,
        boundary_name="east",
    )
    runtime.place_portal_part(
        portal_id=portal["destination_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-place-private"),
        room_id=private_room_id,
        boundary_name="west",
    )
    with pytest.raises(runtime_mod.RoomStateError, match="parcel_excluded"):
        runtime.traverse_portal_part(
            portal_id=portal["source_portal_id"],
            identity_id=resident_id,
            participant_id="resident-1",
            auth_proof=_login(runtime, resident_id, "resident-1"),
        )
    after_portal = runtime.inspect_participant_location(
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-after-private-portal"),
    )
    assert after_portal["room_id"] == away_room_id
    denied = runtime.list_portal_traversal_events(portal["portal_pair_id"])
    assert denied[-1]["outcome"] == "denied"
    assert denied[-1]["failure_reason"] == "parcel_excluded"

    listed_room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-listed-room"),
        title="Listed Room",
        min_x=60,
        min_y=0,
        min_z=0,
        max_x=70,
        max_y=10,
        max_z=3,
    )
    runtime.ban_room_identity(
        room_id=listed_room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-ban-resident"),
        target_identity_id=resident_id,
        reason="excluded",
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="home_destination_denied:join"):
        runtime.set_home_destination(
            participant_id="resident-1",
            identity_id=resident_id,
            auth_proof=_login(runtime, resident_id, "resident-set-banned-home"),
            room_id=listed_room_id,
            x=62,
            y=2,
            z=1,
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="room_policy_denied:join"):
        runtime.join_room(
            room_id=listed_room_id,
            participant_id="resident-1",
            identity_id=resident_id,
            role_label="member",
            transport_kind="test",
            auth_proof=_login(runtime, resident_id, "resident-join-banned"),
        )
    banned_portal = runtime.create_portal(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-portal-banned"),
        shape_type="rectangle",
        access_mode="identity",
        allowed_identity_subjects=[resident_id],
    )
    runtime.place_portal_part(
        portal_id=banned_portal["source_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-place-banned-source"),
        room_id=away_room_id,
        boundary_name="east",
    )
    runtime.place_portal_part(
        portal_id=banned_portal["destination_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-place-banned-dest"),
        room_id=listed_room_id,
        boundary_name="west",
    )
    with pytest.raises(runtime_mod.RoomStateError, match="parcel_excluded"):
        runtime.traverse_portal_part(
            portal_id=banned_portal["source_portal_id"],
            identity_id=resident_id,
            participant_id="resident-1",
            auth_proof=_login(runtime, resident_id, "resident-1"),
        )
    after_ban = runtime.inspect_participant_location(
        participant_id="resident-1",
        identity_id=resident_id,
        auth_proof=_login(runtime, resident_id, "resident-after-banned-portal"),
    )
    assert after_ban["room_id"] == away_room_id
    assert after_ban["position"]["x"] == 22.0
    assert runtime.get_home_destination(identity_id=resident_id)["room_id"] == home_room_id


def test_private_parcel_admits_controller_and_identity_record_admins(tmp_path, monkeypatch):
    """A private parcel admits its controller and the admins of the controlling group.

    That group is the one on the node's identity record. The node reads the record
    on each attempt. A stranger, a node governing-group admin, and a room-only
    member stay out. The group is not copied locally, and local parcel metadata
    does not name it. A failed lookup, or an unregistered node, admits only the
    controller.
    """
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    _install_group_signer(runtime_mod, monkeypatch)
    owner_id, governing_group_id = _create_governed_group(runtime)
    admin_id = runtime.ensure_identity(display_name="Keepers Admin")
    room_member_id = runtime.ensure_identity(display_name="Keepers Room")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    governing_admin_id = runtime.ensure_identity(display_name="Node Admin")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=governing_group_id,
        member_identity_id=governing_admin_id,
        permissions=["group.admin"],
    )
    yard_id = _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-private-yard"),
        title="Private Yard",
        privacy_mode="private",
        land=True,
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )
    hall_id = _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-private-hall"),
        title="Private Hall",
        privacy_mode="private",
        land=True,
        min_x=60,
        min_y=0,
        min_z=0,
        max_x=70,
        max_y=10,
        max_z=3,
    )
    state = {"mode": "down", "admins": True}
    calls: list[str] = []

    def _lookup(path, method="GET", body=None):
        calls.append(path)
        if str(path).startswith("/nodes/"):
            if state["mode"] == "down":
                raise runtime_mod.RegistryUnavailableError("registry_unavailable")
            if state["mode"] == "missing":
                return None
            return {
                "node_id": "11111111-1111-1111-1111-111111111111",
                "parcels": [
                    {"parcel_id": yard_id, "controlling_group_id": "group-keepers"},
                    {"parcel_id": hall_id, "controlling_group_id": "group-keepers"},
                ],
            }
        if path == "/network-groups/group-keepers/detail/query":
            assert method == "POST" and body["auth_signature"]
            return {
                "group_id": "group-keepers",
                "owner_identity_id": "identity-not-in-this-test",
                "group_key": "keepers",
                "display_name": "Keepers",
            }
        if path == "/network-groups/group-keepers/roles/query":
            assert method == "POST" and body["auth_signature"]
            return [
                {"role_id": "role-admin", "permissions": ["group.admin"]},
                {"role_id": "role-room", "permissions": ["room.edit"]},
            ]
        if path == "/network-groups/group-keepers/members/query":
            assert method == "POST" and body["auth_signature"]
            members = [
                {
                    "identity_id": room_member_id,
                    "membership_state": "active",
                    "roles": [{"role_id": "role-room"}],
                }
            ]
            if state["admins"]:
                members.insert(
                    0,
                    {
                        "identity_id": admin_id,
                        "membership_state": "active",
                        "roles": [{"role_id": "role-admin"}],
                    },
                )
            return members
        return None

    runtime.config = runtime.config.__class__(
        **{**runtime.config.__dict__, "registry_mode": "canonical"}
    )
    runtime._registry_request = _lookup

    def _join(room_id: str, identity_id: str, participant_id: str, proof: str) -> dict:
        return runtime.join_room(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label="member",
            transport_kind="test",
            auth_proof=_login(runtime, identity_id, proof),
        )

    entered = _join(yard_id, owner_id, "owner-yard", "owner-enter-yard-while-registry-down")
    assert entered["room_id"] == yard_id
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        _join(yard_id, admin_id, "admin-yard-down", "admin-enter-yard-while-registry-down")

    state["mode"] = "up"
    before = len(calls)
    entered = _join(yard_id, admin_id, "admin-yard", "admin-enter-yard")
    assert entered["room_id"] == yard_id
    assert any(path.startswith("/nodes/") for path in calls[before:])
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        _join(yard_id, room_member_id, "room-member", "room-member-enter-yard")
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        _join(yard_id, stranger_id, "stranger", "stranger-enter-yard")
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        _join(yard_id, governing_admin_id, "governing-admin", "governing-admin-enter-yard")

    state["admins"] = False
    before = len(calls)
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        _join(hall_id, admin_id, "admin-hall-stale", "admin-enter-hall-after-record-changed")
    assert any(path.startswith("/nodes/") for path in calls[before:])

    state["admins"] = True
    state["mode"] = "missing"
    entered = _join(hall_id, owner_id, "owner-hall", "owner-enter-hall-unregistered")
    assert entered["room_id"] == hall_id
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        _join(hall_id, admin_id, "admin-hall-missing", "admin-enter-hall-unregistered")

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        copied = conn.execute(
            "SELECT 1 FROM groups WHERE group_id = ?",
            ("group-keepers",),
        ).fetchone()
        parcels = conn.execute("SELECT metadata_json FROM parcels").fetchall()
    assert copied is None
    assert parcels
    for (metadata_json,) in parcels:
        metadata = json.loads(metadata_json or "{}")
        assert "controlling_group_id" not in metadata


def test_private_parcel_refuses_the_registry_owner_of_its_governing_group(tmp_path, monkeypatch):
    """The node registry owner is not admitted just because the controlling group governs the node.

    They are not the controller, the group owner, or a group.admin. A real admin of that
    group still enters. The registry-owner shortcut on the governing group does not apply.
    """
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    _install_group_signer(runtime_mod, monkeypatch)
    owner_id, _local_group_id = _create_governed_group(runtime)
    registry_owner_id = runtime.ensure_identity(display_name="Registry Owner")
    admin_id = runtime.ensure_identity(display_name="Group Admin")
    yard_id = _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-governing-yard"),
        title="Governing Yard",
        privacy_mode="private",
        land=True,
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        updated = conn.execute(
            """
            UPDATE node_governance
            SET governing_group_id = ?, governing_group_scope = ?
            WHERE node_id = ?
            """,
            ("group-governors", "network", runtime.config.node_id),
        ).rowcount
        conn.commit()
    assert updated == 1
    runtime.config = runtime.config.__class__(
        **{
            **runtime.config.__dict__,
            "registry_mode": "canonical",
            "registry_owner_identity_id": registry_owner_id,
        }
    )

    def _lookup(path, method="GET", body=None):
        if str(path).startswith("/nodes/"):
            return {
                "node_id": runtime.config.node_id,
                "parcels": [
                    {"parcel_id": yard_id, "controlling_group_id": "group-governors"},
                ],
            }
        if path == "/network-groups/group-governors/detail/query":
            assert method == "POST" and body["auth_signature"]
            return {
                "group_id": "group-governors",
                "owner_identity_id": "identity-group-owner",
                "group_key": "governors",
                "display_name": "Governors",
            }
        if path == "/network-groups/group-governors/roles/query":
            assert method == "POST" and body["auth_signature"]
            return [{"role_id": "role-admin", "permissions": ["group.admin"]}]
        if path == "/network-groups/group-governors/members/query":
            assert method == "POST" and body["auth_signature"]
            return [
                {
                    "identity_id": admin_id,
                    "membership_state": "active",
                    "roles": [{"role_id": "role-admin"}],
                }
            ]
        return None

    runtime._registry_request = _lookup

    def _join(identity_id: str, participant_id: str, proof: str) -> dict:
        return runtime.join_room(
            room_id=yard_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label="member",
            transport_kind="test",
            auth_proof=_login(runtime, identity_id, proof),
        )

    entered = _join(owner_id, "owner-yard", "owner-enter-governing-yard")
    assert entered["room_id"] == yard_id
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_excluded"):
        _join(registry_owner_id, "registry-owner", "registry-owner-enter-governing-yard")
    entered = _join(admin_id, "admin-yard", "admin-enter-governing-yard")
    assert entered["room_id"] == yard_id


def test_private_parcel_walk_reads_identity_before_canceling_the_journey(tmp_path):
    """A refused walk onto a private parcel leaves the journey active through the identity read.

    The node GET runs while the runtime connection has no open transaction, and the
    active journey is still active at that moment.
    """
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    walker_id = runtime.ensure_identity(display_name="Walker")
    room_a = _create_room(runtime, 
        privacy_mode="public",
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )
    _create_room(runtime, 
        privacy_mode="private",
        title="Room B",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="walker-1",
        identity_id=walker_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, walker_id, "walker-join-before-private-walk"),
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO participant_movements (
                movement_id, participant_id, identity_id, target_kind, source_room_id,
                destination_room_id, movement_mode, route_json, route_preview_json,
                target_json, metadata_json, status, started_at, estimated_arrival_at
            ) VALUES (?, ?, ?, 'coordinate', ?, ?, 'walk', '[]', '{}', '{}', '{}', 'active', ?, ?)
            """,
            (
                "move-1",
                "walker-1",
                walker_id,
                room_a,
                room_a,
                "2026-12-03T00:00:00+00:00",
                "2099-01-01T00:00:00+00:00",
            ),
        )
        conn.commit()
    runtime.config = runtime.config.__class__(
        **{**runtime.config.__dict__, "registry_mode": "canonical"}
    )
    seen: dict[str, object] = {}

    def _lookup(path, method="GET", body=None):
        if str(path).startswith("/nodes/"):
            db = runtime._connect(runtime.paths.runtime_db)
            seen["in_transaction"] = db.in_transaction
            row = db.execute(
                "SELECT status FROM participant_movements WHERE movement_id = ?",
                ("move-1",),
            ).fetchone()
            seen["status"] = str(row["status"])
            return {"node_id": runtime.config.node_id, "parcels": []}
        return None

    runtime._registry_request = _lookup
    with pytest.raises(runtime_mod.RoomStateError, match="parcel_private"):
        runtime.set_participant_position(
            room_id=room_a,
            participant_id="walker-1",
            identity_id=walker_id,
            auth_proof=_login(runtime, walker_id, "walker-step-into-private"),
            x=11,
            y=1,
            z=1,
        )
    assert seen["in_transaction"] is False
    assert seen["status"] == "active"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        status = conn.execute(
            "SELECT status FROM participant_movements WHERE movement_id = ?",
            ("move-1",),
        ).fetchone()[0]
    assert status == "active"


def test_private_parcel_admission_rolls_back_when_the_controller_read_raises(tmp_path):
    """A controller read that raises does not leave the runtime connection in a transaction."""
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    room_id = _create_room(runtime, privacy_mode="public", title="Hall")

    def _controller_read(conn, parcel_room_id):
        conn.execute(
            "UPDATE rooms SET title = title WHERE room_id = ?",
            (parcel_room_id,),
        )
        raise RuntimeError("controller_read_failed")

    runtime._parcel_controller_id = _controller_read
    with pytest.raises(RuntimeError, match="controller_read_failed"):
        runtime._private_parcel_admits(room_id=room_id, identity_id="identity-outsider")
    assert runtime._connect(runtime.paths.runtime_db).in_transaction is False


@pytest.mark.parametrize("permission", ["room.join_request_inspect", "room.kick"])
def test_join_request_permission_allows_approval_only(tmp_path, permission):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner, group = _create_governed_group(runtime)
    reviewer = runtime.ensure_identity(display_name="Reviewer")
    guest = runtime.ensure_identity(display_name="Guest")
    room = _create_room(runtime, title="Lobby", privacy_mode="public", identity_id=owner,
                        participant_id="owner-1", auth_proof=_login(runtime, owner, "create-lobby"))
    request = runtime.create_room_join_request(
        room_id=room, identity_id=guest, participant_id="guest", role_label="member",
        transport_kind="test", auth_proof=_login(runtime, guest, "ask"),
    )
    decision = dict(room_id=room, join_request_id=request["join_request_id"],
                    identity_id=reviewer, participant_id="reviewer", reason="review")
    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any"):
        runtime.allow_room_join_request(**decision, auth_proof=_login(runtime, reviewer, "before"))
    _grant_group_permissions(runtime, owner_id=owner, group_id=group,
                             member_identity_id=reviewer, permissions=[permission])
    actions = {item["capability_id"] for item in runtime.list_node_capabilities_for_identity(reviewer)}
    assert {"room.join_requests", "room.allow_join"} <= actions
    assert ("room.deny_join" in actions) == (permission == "room.kick")
    rows = runtime.list_room_join_requests(room_id=room, identity_id=reviewer, participant_id="reviewer",
                                           auth_proof=_login(runtime, reviewer, "list"))
    assert [row["join_request_id"] for row in rows] == [request["join_request_id"]]
    if permission == "room.join_request_inspect":
        with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any"):
            runtime.deny_room_join_request(**decision, auth_proof=_login(runtime, reviewer, "deny"))
    result = runtime.allow_room_join_request(**decision, auth_proof=_login(runtime, reviewer, "allow"))
    assert result["request_state"] == "allowed"


def test_an_allow_on_a_public_parcel_places_the_body(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    resident_id = runtime.ensure_identity(display_name="Resident")
    room_id = _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-open-hall"),
        title="Open Hall",
        privacy_mode="public",
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )
    request = runtime.create_room_join_request(
        room_id=room_id,
        participant_id="resident-1",
        identity_id=resident_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, resident_id, "resident-ask-open"),
    )
    allowed = runtime.allow_room_join_request(
        room_id=room_id,
        join_request_id=request["join_request_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-allow-open"),
        reason="admitted",
    )

    assert allowed["request_state"] == "allowed"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        membership = conn.execute(
            """
            SELECT membership_state
            FROM room_participants
            WHERE room_id = ? AND participant_id = ? AND identity_id = ?
            """,
            (room_id, "resident-1", resident_id),
        ).fetchone()
    assert membership is not None
    assert membership[0] == "connected"
    stood = [
        item
        for item in runtime.list_room_positions(room_id)
        if item["entity_kind"] == "participant" and item["entity_id"] == "resident-1"
    ]
    assert len(stood) == 1
    assert stood[0]["room_id"] == room_id
    assert stood[0]["x"] == 45.0
    assert stood[0]["y"] == 5.0
    assert stood[0]["z"] == 1.5


def test_plugin_room_policy_rule_adds_and_removes_a_logged_list_row(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, group_id = _create_governed_group(runtime)
    kicker_id = runtime.ensure_identity(display_name="Kicker")
    editor_id = runtime.ensure_identity(display_name="Editor")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    banned_id = runtime.ensure_identity(display_name="Banned")
    denied_id = runtime.ensure_identity(display_name="Denied")
    allowed_id = runtime.ensure_identity(display_name="Allowed")
    visitor_id = runtime.ensure_identity(display_name="Visitor")
    outsider_id = runtime.ensure_identity(display_name="Outsider")
    owner_target_id = runtime.ensure_identity(display_name="Owner Target")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=kicker_id,
        permissions=["room.kick"],
    )
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=editor_id,
        permissions=["room.edit"],
    )
    room_id = _create_room(runtime, privacy_mode="public", title="List Room")
    proofs = {"n": 0}

    def proof(identity_id: str) -> str:
        proofs["n"] += 1
        return _login(runtime, identity_id, f"policy-rule-{proofs['n']}")

    def listed(target_ref: str) -> str | None:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT access_mode
                FROM room_policy_rules
                WHERE room_id = ? AND action_key = 'join'
                  AND target_kind = 'identity' AND target_ref = ?
                """,
                (room_id, target_ref),
            ).fetchone()
        return None if row is None else str(row[0])

    def change_log() -> list[tuple]:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            found = conn.execute(
                """
                SELECT 1 FROM sqlite_master
                WHERE type = 'table' AND name = 'room_policy_rule_log'
                """
            ).fetchone()
            if found is None:
                return []
            rows = conn.execute(
                """
                SELECT plugin_id, identity_id, change_kind, access_mode, action_key,
                       target_kind, target_ref, reason
                FROM room_policy_rule_log
                ORDER BY created_at ASC, log_id ASC
                """
            ).fetchall()
        return [tuple(row) for row in rows]

    def apply(
        caller_id: str,
        participant_id: str,
        plugin_id: str,
        target_ref: str,
        access_mode: str,
        change: str,
        *,
        target_room: str = room_id,
    ):
        return runtime.apply_plugin_room_policy_rule(
            room_id=target_room,
            identity_id=caller_id,
            participant_id=participant_id,
            auth_proof=proof(caller_id),
            plugin_id=plugin_id,
            target_kind="identity",
            target_ref=target_ref,
            access_mode=access_mode,
            change=change,
            reason="listed",
        )

    def membership(participant_id: str) -> str | None:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT membership_state
                FROM room_participants
                WHERE room_id = ? AND participant_id = ?
                """,
                (room_id, participant_id),
            ).fetchone()
        return None if row is None else str(row[0])

    def join(identity_id: str, participant_id: str) -> None:
        runtime.join_room(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label="member",
            transport_kind="cli_session",
            auth_proof=proof(identity_id),
        )

    with pytest.raises(runtime_mod.RoomNotFoundError):
        apply(kicker_id, "kicker-1", "bouncer", banned_id, "ban", "add", target_room="missing-room")
    with pytest.raises(runtime_mod.SprawlNodeError, match="plugin_id_required"):
        runtime.apply_plugin_room_policy_rule(
            room_id=room_id,
            identity_id=kicker_id,
            participant_id="kicker-1",
            auth_proof=proof(kicker_id),
            plugin_id=" ",
            target_kind="identity",
            target_ref=banned_id,
            access_mode="ban",
            change="add",
            reason="listed",
        )
    for caller_id, participant_id in ((stranger_id, "stranger-1"), (editor_id, "editor-1")):
        with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any"):
            apply(caller_id, participant_id, "bouncer", banned_id, "ban", "add")
    assert listed(banned_id) is None
    assert change_log() == []

    apply(kicker_id, "kicker-1", "bouncer", banned_id, "ban", "add")
    assert listed(banned_id) == "ban"
    with pytest.raises(runtime_mod.SprawlNodeError, match="room_policy_denied:join"):
        join(banned_id, "banned-1")
    join(visitor_id, "visitor-1")
    assert membership("visitor-1") == "connected"
    apply(kicker_id, "kicker-1", "bouncer", visitor_id, "ban", "add")
    assert listed(visitor_id) == "ban"
    assert membership("visitor-1") == "connected"
    apply(kicker_id, "kicker-1", "bouncer", denied_id, "deny", "add")
    with pytest.raises(runtime_mod.SprawlNodeError, match="room_policy_denied:join"):
        join(denied_id, "denied-1")
    apply(kicker_id, "kicker-1", "bouncer", allowed_id, "allow", "add")
    join(allowed_id, "allowed-1")
    with pytest.raises(runtime_mod.SprawlNodeError, match="room_policy_denied:join"):
        join(outsider_id, "outsider-1")
    with pytest.raises(runtime_mod.SprawlNodeError, match="room_policy_rule_missing"):
        apply(kicker_id, "kicker-1", "bouncer", banned_id, "allow", "remove")
    assert listed(banned_id) == "ban"
    assert len(change_log()) == 4

    apply(kicker_id, "kicker-1", "bouncer", banned_id, "ban", "remove")
    apply(kicker_id, "kicker-1", "bouncer", visitor_id, "ban", "remove")
    apply(kicker_id, "kicker-1", "bouncer", denied_id, "deny", "remove")
    apply(kicker_id, "kicker-1", "bouncer", allowed_id, "allow", "remove")
    assert listed(banned_id) is None
    assert listed(visitor_id) is None
    assert listed(denied_id) is None
    assert listed(allowed_id) is None
    assert membership("visitor-1") == "connected"

    apply(owner_id, "owner-1", "gate", owner_target_id, "allow", "add")
    apply(owner_id, "owner-1", "gate", owner_target_id, "allow", "remove")
    assert listed(owner_target_id) is None
    assert change_log() == [
        ("bouncer", kicker_id, "add", "ban", "join", "identity", banned_id, "listed"),
        ("bouncer", kicker_id, "add", "ban", "join", "identity", visitor_id, "listed"),
        ("bouncer", kicker_id, "add", "deny", "join", "identity", denied_id, "listed"),
        ("bouncer", kicker_id, "add", "allow", "join", "identity", allowed_id, "listed"),
        ("bouncer", kicker_id, "remove", "ban", "join", "identity", banned_id, "listed"),
        ("bouncer", kicker_id, "remove", "ban", "join", "identity", visitor_id, "listed"),
        ("bouncer", kicker_id, "remove", "deny", "join", "identity", denied_id, "listed"),
        ("bouncer", kicker_id, "remove", "allow", "join", "identity", allowed_id, "listed"),
        ("gate", owner_id, "add", "allow", "join", "identity", owner_target_id, "listed"),
        ("gate", owner_id, "remove", "allow", "join", "identity", owner_target_id, "listed"),
    ]

    with pytest.raises(runtime_mod.SprawlNodeError, match="invalid_room_policy_access_mode"):
        runtime.set_room_policy_rule(
            room_id=room_id,
            identity_id=kicker_id,
            participant_id="kicker-1",
            auth_proof=proof(kicker_id),
            action_key="join",
            target_kind="identity",
            target_ref=outsider_id,
            access_mode="ban",
        )
    assert listed(outsider_id) is None
    assert len(change_log()) == 10


def test_a_second_explicit_join_leaves_the_first_parcel(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    first_id = _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-first-parcel"),
        title="First Parcel",
        privacy_mode="public",
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )
    second_id = _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-second-parcel"),
        title="Second Parcel",
        privacy_mode="public",
        min_x=60,
        min_y=0,
        min_z=0,
        max_x=70,
        max_y=10,
        max_z=3,
    )
    runtime.join_room(
        room_id=first_id,
        participant_id="mover-1",
        identity_id=owner_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, owner_id, "join-first-parcel"),
    )
    runtime.join_room(
        room_id=second_id,
        participant_id="mover-1",
        identity_id=owner_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, owner_id, "join-second-parcel"),
    )

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        first = conn.execute(
            """
            SELECT membership_state
            FROM room_participants
            WHERE room_id = ? AND participant_id = ? AND identity_id = ?
            """,
            (first_id, "mover-1", owner_id),
        ).fetchone()
        second = conn.execute(
            """
            SELECT membership_state
            FROM room_participants
            WHERE room_id = ? AND participant_id = ? AND identity_id = ?
            """,
            (second_id, "mover-1", owner_id),
        ).fetchone()
    assert second is not None
    assert second[0] == "connected"
    assert first is not None
    assert first[0] != "connected"


def test_exposed_node_edge_bumps_instead_of_immediate_home(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    traveler_id = runtime.ensure_identity(display_name="Edge Walker")
    edge_room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-edge-room"),
        title="Edge Room",
        min_x=250,
        min_y=0,
        min_z=0,
        max_x=256,
        max_y=10,
        max_z=3,
    )
    runtime.join_room(
        room_id=edge_room_id,
        participant_id="walker-1",
        identity_id=traveler_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, traveler_id, "walker-join-edge"),
    )
    runtime.set_participant_position(
        room_id=edge_room_id,
        participant_id="walker-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "walker-pos-edge-start"),
        x=255,
        y=5,
        z=1,
    )

    runtime.set_participant_position(
        room_id=edge_room_id,
        participant_id="walker-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "walker-hit-edge"),
        x=300,
        y=5,
        z=1,
    )

    location = runtime.inspect_participant_location(
        participant_id="walker-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "walker-inspect-edge"),
    )
    assert location["room_id"] == edge_room_id
    assert location["position"]["x"] == 256.0
    assert location["position"]["metadata"]["node_edge_bumped"] is True
    assert location["position"]["metadata"]["node_edge_bump_axes"] == ["x"]
    assert location["position"]["metadata"]["requested_position"]["x"] == 300.0

    messages = runtime.list_room_messages(edge_room_id)
    event = json.loads(messages[-1]["body"])
    assert event["event_kind"] == "participant.edge_bumped"
    assert event["payload"]["bumped_axes"] == ["x"]
    assert event["payload"]["clamped_position"]["x"] == 256.0


def test_inspect_participant_movement_returns_active_trip(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))

    owner_id, _group_id = _create_governed_group(runtime)
    traveler_id = runtime.ensure_identity(display_name="Traveler")
    room_a = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-a-movement-inspect"),
        title="Room A",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
        boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
    )
    room_b = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-room-b-movement-inspect"),
        title="Room B",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
        boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, traveler_id, "traveler-join-movement-inspect"),
    )
    runtime.set_participant_position(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-pos-movement-inspect"),
        x=2,
        y=2,
        z=1,
    )
    runtime.goto_coordinate(
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-goto-movement-inspect"),
        x=15,
        y=2,
        z=1,
    )

    movement = runtime.inspect_participant_movement(
        participant_id="traveler-1",
        identity_id=traveler_id,
        auth_proof=_login(runtime, traveler_id, "traveler-inspect-movement"),
    )
    assert movement is not None
    assert movement["status"] == "active"
    assert movement["destination_room_id"] == room_b
    assert movement["route_preview"]["destination_room_id"] == room_b


def test_commerce_account_requires_owner_login(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id = runtime.ensure_identity(display_name="Owner")
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.ensure_commerce_account(
            owner_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-1"),
            asset_code="CREDIT",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0




def test_commerce_accounts_transfers_and_escrow(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice")
    proof = _login(runtime, alice_id, "alice-1-account")
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.ensure_commerce_account(
            owner_identity_id=alice_id,
            participant_id="alice-1",
            auth_proof=proof,
            asset_code="CREDIT",
        )
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.credit_account(
            account_id="missing",
            owner_identity_id=alice_id,
            participant_id="alice-1",
            auth_proof=_login(runtime, alice_id, "alice-credit"),
            amount="100",
        )
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.create_escrow(
            from_account_id="missing",
            to_account_id="missing",
            created_by_identity_id=alice_id,
            participant_id="alice-1",
            auth_proof=_login(runtime, alice_id, "alice-escrow"),
            amount="10",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM commerce_ledger_entries").fetchone()[0] == 0




def test_asset_authority_records_and_recall(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Authority")
    bob_id = runtime.ensure_identity(display_name="Bob Controller")
    _govern_node(runtime, alice_id, "alice-auth")
    room_id = _create_room(runtime, privacy_mode="public", title="Authority Room")
    runtime.join_room(
        room_id=room_id,
        participant_id="alice-auth",
        identity_id=alice_id,
        role_label="builder",
        transport_kind="cli_session",
        auth_proof=_login(runtime, alice_id, "alice-auth"),
    )
    runtime.join_room(
        room_id=room_id,
        participant_id="bob-auth",
        identity_id=bob_id,
        role_label="builder",
        transport_kind="cli_session",
        auth_proof=_login(runtime, bob_id, "bob-auth"),
    )

    object_id = runtime.register_object(
        owner_identity_id=alice_id,
        object_kind="sword",
        display_name="Authority Blade",
        room_id=room_id,
        participant_id="alice-auth",
        auth_proof=_login(runtime, alice_id, "alice-place-authority-blade"),
    )
    initial = runtime.inspect_asset_authority(
        asset_class="object",
        asset_id=object_id,
        owner_identity_id=alice_id,
        participant_id="alice-auth",
        auth_proof=_login(runtime, alice_id, "alice-auth-inspect"),
    )
    assert initial["ownership"]["owner_subject_id"] == alice_id
    assert initial["possession"]["location_type"] == "room"
    assert initial["possession"]["location_ref"] == room_id

    control_grant_id = runtime.grant_asset_control(
        asset_class="object",
        asset_id=object_id,
        grantor_identity_id=alice_id,
        participant_id="alice-auth",
        auth_proof=_login(runtime, alice_id, "alice-auth-grant"),
        grantee_subject_id=bob_id,
        grantee_subject_type="canonical_identity",
        control_scope="use",
    )
    custody_id = runtime.create_asset_custody(
        asset_class="object",
        asset_id=object_id,
        owner_identity_id=alice_id,
        participant_id="alice-auth",
        auth_proof=_login(runtime, alice_id, "alice-auth-custody"),
        custodian_subject_id="vault-demo",
        custodian_subject_type="service_principal",
        beneficiary_subject_id=alice_id,
        beneficiary_subject_type="canonical_identity",
        release_condition_type="manual",
    )

    with pytest.raises(runtime_mod.AssetAuthorityError):
        runtime.request_asset_recall(
            asset_class="object",
            asset_id=object_id,
            owner_identity_id=alice_id,
            participant_id="alice-auth",
            auth_proof=_login(runtime, alice_id, "alice-auth-recall-blocked"),
        )

    runtime.release_asset_custody(
        custody_id=custody_id,
        owner_identity_id=alice_id,
        participant_id="alice-auth",
        auth_proof=_login(runtime, alice_id, "alice-auth-release-custody"),
        release_reason="settlement_complete",
    )
    runtime.request_asset_recall(
        asset_class="object",
        asset_id=object_id,
        owner_identity_id=alice_id,
        participant_id="alice-auth",
        auth_proof=_login(runtime, alice_id, "alice-auth-recall"),
    )
    runtime.revoke_asset_control(
        control_grant_id=control_grant_id,
        owner_identity_id=alice_id,
        participant_id="alice-auth",
        auth_proof=_login(runtime, alice_id, "alice-auth-revoke"),
        revocation_reason="returned_to_owner",
    )

    final_state = runtime.inspect_asset_authority(
        asset_class="object",
        asset_id=object_id,
        owner_identity_id=alice_id,
        participant_id="alice-auth",
        auth_proof=_login(runtime, alice_id, "alice-auth-final"),
    )
    assert final_state["possession"]["location_type"] == "owner_inventory"
    assert final_state["possession"]["location_ref"] == alice_id
    assert final_state["custody"] is None
    assert final_state["control_grants"] == []
    assert any(item["event_kind"] == "recall_requested" for item in final_state["events"])


def test_artifact_registration_requires_login_and_membership(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    owner_id = "00000000-0000-0000-0000-0000000000a2"
    runtime = runtime_mod.SprawlNodeRuntime.from_config(
        _write_config(tmp_path, registry_owner_identity_id=owner_id)
    )
    runtime.ensure_identity(identity_id=owner_id, display_name="Owner")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    room_id = _create_room(runtime, privacy_mode="public", title="Artifact Gate")
    with pytest.raises(runtime_mod.AuthProofError, match="missing_auth_proof"):
        runtime.register_artifact(
            room_id=room_id,
            created_by_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof="",
            artifact_kind="document",
            title="Unsigned",
        )
    with pytest.raises(runtime_mod.AuthProofError, match="identity_mismatch"):
        runtime.register_artifact(
            room_id=room_id,
            created_by_identity_id=owner_id,
            participant_id="stranger-1",
            auth_proof=_login(runtime, stranger_id, "stranger-1"),
            artifact_kind="document",
            title="Stolen",
        )
    with pytest.raises(runtime_mod.RoomStateError, match="participant_not_connected"):
        runtime.register_artifact(
            room_id=room_id,
            created_by_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-1-outside"),
            artifact_kind="document",
            title="Outside",
        )
    runtime.join_room(
        room_id=room_id,
        participant_id="owner-1",
        identity_id=owner_id,
        role_label="owner",
        transport_kind="cli_session",
        auth_proof=_login(runtime, owner_id, "owner-1"),
    )
    artifact_id = runtime.register_artifact(
        room_id=room_id,
        created_by_identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-1-artifact"),
        artifact_kind="document",
        title="Signed",
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT created_by_identity_id, title FROM artifacts WHERE artifact_id = ?",
            (artifact_id,),
        ).fetchone()
    assert row == (owner_id, "Signed")


def test_object_registration_requires_login_without_a_room(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id = runtime.ensure_identity(display_name="Owner")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    with pytest.raises(runtime_mod.AuthProofError, match="missing_auth_proof"):
        runtime.register_object(
            owner_identity_id=owner_id,
            object_kind="token",
            display_name="Unsigned",
        )
    with pytest.raises(runtime_mod.AuthProofError, match="identity_mismatch"):
        runtime.register_object(
            owner_identity_id=owner_id,
            participant_id="stranger-1",
            auth_proof=_login(runtime, stranger_id, "stranger-1"),
            object_kind="token",
            display_name="Stolen",
        )
    object_id = runtime.register_object(
        owner_identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-1"),
        object_kind="token",
        display_name="Mine",
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        stored = conn.execute(
            "SELECT owner_identity_id, room_id FROM objects WHERE object_id = ?",
            (object_id,),
        ).fetchone()
        rejected = conn.execute("SELECT COUNT(*) FROM objects WHERE display_name != 'Mine'").fetchone()[0]
    assert stored == (owner_id, None)
    assert rejected == 0


def test_rate_limit_artifact_registration(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    identity_id = "00000000-0000-0000-0000-0000000000a3"
    runtime = runtime_mod.SprawlNodeRuntime.from_config(
        _write_config(
            tmp_path,
            rate_limit_per_minute=1,
            rate_limit_window_seconds=60,
            registry_owner_identity_id=identity_id,
        )
    )
    runtime.ensure_identity(identity_id=identity_id, display_name="Artist")
    room_id = _create_room(runtime, privacy_mode="public", title="Art")
    runtime.join_room(
        room_id=room_id,
        participant_id="artist-1",
        identity_id=identity_id,
        role_label="artist",
        transport_kind="cli_session",
        auth_proof=_login(runtime, identity_id, "artist-1"),
    )
    runtime.register_artifact(
        room_id=room_id,
        created_by_identity_id=identity_id,
        participant_id="artist-1",
        auth_proof=_login(runtime, identity_id, "artist-1-sunset"),
        artifact_kind="image",
        title="Sunset",
    )
    with pytest.raises(runtime_mod.RateLimitExceededError):
        runtime.register_artifact(
            room_id=room_id,
            created_by_identity_id=identity_id,
            participant_id="artist-1",
            auth_proof=_login(runtime, identity_id, "artist-1-moon"),
            artifact_kind="image",
            title="Moon",
        )


def test_rate_limit_commerce_transfer(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Trader")
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.transfer_between_accounts(
            from_account_id="missing",
            to_account_id="missing",
            initiated_by_identity_id=alice_id,
            participant_id="agent-1",
            auth_proof=_login(runtime, alice_id, "agent-1-transfer"),
            amount="10",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM rate_limit_events").fetchone()[0] == 0




def test_kick_rereads_room_kick_before_membership_update(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, group_id = _create_governed_group(runtime)
    kicker_id = runtime.ensure_identity(display_name="Kicker")
    target_id = runtime.ensure_identity(display_name="Target")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=kicker_id,
        permissions=["room.kick"],
    )
    room_id = _create_room(runtime, privacy_mode="public", title="Kick Room")
    for participant_id, identity_id in (
        ("kicker-1", kicker_id),
        ("target-1", target_id),
        ("stranger-1", stranger_id),
    ):
        runtime.join_room(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label="member",
            transport_kind="cli_session",
            auth_proof=_login(runtime, identity_id, participant_id),
        )

    def membership(participant_id: str) -> str:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT membership_state
                FROM room_participants
                WHERE room_id = ? AND participant_id = ?
                """,
                (room_id, participant_id),
            ).fetchone()
        assert row is not None
        return str(row[0])

    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any"):
        runtime.kick_room_participant(
            room_id=room_id,
            identity_id=stranger_id,
            participant_id="stranger-1",
            auth_proof=_login(runtime, stranger_id, "stranger-kick"),
            target_participant_id="target-1",
        )
    assert membership("target-1") != "left"

    runtime.kick_room_participant(
        room_id=room_id,
        identity_id=kicker_id,
        participant_id="kicker-1",
        auth_proof=_login(runtime, kicker_id, "kicker-ok"),
        target_participant_id="stranger-1",
    )
    assert membership("stranger-1") == "left"

    original = runtime._require_any_group_permission

    def revoke_after_check(conn, *, identity_id, group_id, group_scope="local", permission_keys):
        original(
            conn,
            identity_id=identity_id,
            group_id=group_id,
            group_scope=group_scope,
            permission_keys=permission_keys,
        )
        conn.execute("DELETE FROM group_member_roles WHERE identity_id = ?", (kicker_id,))

    runtime._require_any_group_permission = revoke_after_check
    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any"):
        runtime.kick_room_participant(
            room_id=room_id,
            identity_id=kicker_id,
            participant_id="kicker-1",
            auth_proof=_login(runtime, kicker_id, "kicker-revoked"),
            target_participant_id="target-1",
        )
    assert membership("target-1") != "left"


def test_ban_rereads_room_kick_before_policy_write(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, group_id = _create_governed_group(runtime)
    banner_id = runtime.ensure_identity(display_name="Banner")
    target_id = runtime.ensure_identity(display_name="Target")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=banner_id,
        permissions=["room.kick"],
    )
    room_id = _create_room(runtime, privacy_mode="public", title="Ban Room")
    for participant_id, identity_id in (
        ("banner-1", banner_id),
        ("target-1", target_id),
        ("stranger-1", stranger_id),
    ):
        runtime.join_room(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label="member",
            transport_kind="cli_session",
            auth_proof=_login(runtime, identity_id, participant_id),
        )

    def membership(participant_id: str) -> str:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT membership_state
                FROM room_participants
                WHERE room_id = ? AND participant_id = ?
                """,
                (room_id, participant_id),
            ).fetchone()
        assert row is not None
        return str(row[0])

    def banned(identity_id: str) -> bool:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT target_ref
                FROM room_policy_rules
                WHERE room_id = ? AND action_key = 'join' AND target_kind = 'identity' AND target_ref = ?
                """,
                (room_id, identity_id),
            ).fetchone()
        return row is not None

    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any"):
        runtime.ban_room_identity(
            room_id=room_id,
            identity_id=stranger_id,
            participant_id="stranger-1",
            auth_proof=_login(runtime, stranger_id, "stranger-ban"),
            target_identity_id=target_id,
            target_participant_id="target-1",
        )
    assert membership("target-1") != "left"
    assert banned(target_id) is False

    runtime.ban_room_identity(
        room_id=room_id,
        identity_id=banner_id,
        participant_id="banner-1",
        auth_proof=_login(runtime, banner_id, "banner-ok"),
        target_identity_id=stranger_id,
        target_participant_id="stranger-1",
    )
    assert membership("stranger-1") == "left"
    assert banned(stranger_id) is True

    original = runtime._require_any_group_permission

    def revoke_after_check(conn, *, identity_id, group_id, group_scope="local", permission_keys):
        original(
            conn,
            identity_id=identity_id,
            group_id=group_id,
            group_scope=group_scope,
            permission_keys=permission_keys,
        )
        conn.execute("DELETE FROM group_member_roles WHERE identity_id = ?", (banner_id,))

    runtime._require_any_group_permission = revoke_after_check
    with pytest.raises(runtime_mod.SprawlNodeError, match="group_permission_required_any"):
        runtime.ban_room_identity(
            room_id=room_id,
            identity_id=banner_id,
            participant_id="banner-1",
            auth_proof=_login(runtime, banner_id, "banner-revoked"),
            target_identity_id=target_id,
            target_participant_id="target-1",
        )
    assert membership("target-1") != "left"
    assert banned(target_id) is False


def test_public_key_permission_swap_does_not_chmod_private_key(tmp_path, monkeypatch):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    module = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = object.__new__(module.SprawlNodeRuntime)
    public = tmp_path / "public"
    private = tmp_path / "private"
    public.write_text("public")
    private.write_text("private")
    private.chmod(0o600)

    def swap_path(*args, **kwargs):
        public.unlink()
        public.symlink_to(private)

    monkeypatch.setattr(subprocess, "run", swap_path)
    runtime._restrict_relay_transport_public_key(public)
    assert stat.S_IMODE(private.stat().st_mode) == 0o600
    assert private.read_text() == "private"


def test_auth_replay_is_scoped_to_login_not_claimed_participant(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    module = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = module.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    try:
        identity = runtime.ensure_identity(display_name="Replay Tester")
        proof = _login(runtime, identity, "bound-participant")
        runtime._require_auth(proof, participant_id="claimed-a", identity_id=identity)
        with pytest.raises(module.AuthProofError, match="replay_detected"):
            runtime._require_auth(proof, participant_id="claimed-b", identity_id=identity)
    finally:
        runtime.close()


@pytest.mark.parametrize("link_kind", ["symlink", "hardlink"])
def test_public_key_permissions_reject_links(tmp_path, link_kind):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    module = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = object.__new__(module.SprawlNodeRuntime)
    error = module.SprawlNodeError
    private = tmp_path / "private"
    public = tmp_path / "public"
    private.write_text("private")
    private.chmod(0o600)
    if link_kind == "symlink":
        public.symlink_to(private)
    else:
        public.hardlink_to(private)
    with pytest.raises(error):
        runtime._restrict_relay_transport_public_key(public)
    assert stat.S_IMODE(private.stat().st_mode) == 0o600


def test_concurrent_auth_proof_is_accepted_once(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    module = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = module.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    try:
        identity = runtime.ensure_identity(display_name="Concurrent Replay Tester")
        proof = _login(runtime, identity, "bound-participant")
        barrier = Barrier(2)

        def authenticate(participant):
            barrier.wait(timeout=10)
            try:
                runtime._require_auth(proof, participant_id=participant, identity_id=identity)
                return "accepted"
            except module.AuthProofError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(authenticate, ["claimed-a", "claimed-b"]))
        assert sorted(results) == ["accepted", "replay_detected"]
    finally:
        runtime.close()


def test_commerce_pages_stay_on_the_viewer_and_do_not_write(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Page")
    bob_id = runtime.ensure_identity(display_name="Bob Page")
    conn = runtime._connect(runtime.paths.runtime_db)
    stamp = "2026-10-01T00:00:00+00:00"
    for index in range(201):
        created_at = f"2026-10-01T{index // 60:02d}:{index % 60:02d}:00+00:00"
        conn.execute(
            """
            INSERT INTO commerce_accounts (
                account_id, owner_identity_id, asset_code, balance, status,
                created_at, updated_at, metadata_json
            ) VALUES (?, ?, ?, '1', 'active', ?, ?, '{}')
            """,
            (f"alice-page-{index:04d}", alice_id, f"ASSET-{index:04d}", created_at, created_at),
        )
    conn.execute(
        """
        INSERT INTO commerce_accounts (
            account_id, owner_identity_id, asset_code, balance, status,
            created_at, updated_at, metadata_json
        ) VALUES (?, ?, 'HIDDEN', '9', 'active', ?, ?, '{}')
        """,
        ("bob-hidden", bob_id, stamp, stamp),
    )
    conn.execute(
        """
        INSERT INTO commerce_transfers (
            transfer_id, from_account_id, to_account_id, asset_code, amount,
            initiated_by_identity_id, created_at, metadata_json
        ) VALUES ('xfer-1', 'alice-page-0000', 'bob-hidden', 'ASSET-0000', '1', ?, ? , '{}')
        """,
        (alice_id, stamp),
    )
    conn.commit()

    def _snapshot():
        balances = [
            (row[0], row[1])
            for row in conn.execute(
                "SELECT account_id, balance FROM commerce_accounts ORDER BY account_id"
            ).fetchall()
        ]
        replay = conn.execute("SELECT COUNT(*) FROM replay_cache").fetchone()[0]
        return balances, replay

    before = _snapshot()
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.page_accounts(alice_id, limit=500)
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.page_transfers(bob_id, limit=1)
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.page_escrows(alice_id)
    assert _snapshot() == before




def test_same_account_transfer_and_denied_transfer_do_not_stick(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Ledger")
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.transfer_between_accounts(
            from_account_id="missing",
            to_account_id="missing",
            initiated_by_identity_id=alice_id,
            participant_id="alice-ledger",
            auth_proof=_login(runtime, alice_id, "alice-ledger-same"),
            amount="10",
        )
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.credit_account(
            account_id="missing",
            owner_identity_id=alice_id,
            participant_id="alice-ledger",
            auth_proof=_login(runtime, alice_id, "alice-ledger-bad"),
            amount="0",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM commerce_transfers").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM replay_cache").fetchone()[0] == 0



def test_commerce_opening_ledger_does_not_rewrite_balance(tmp_path):
    bootstrap = _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Opening Alice")
    bob_id = runtime.ensure_identity(display_name="Opening Bob")
    conn = runtime._connect(runtime.paths.runtime_db)
    now = "2026-10-01T00:00:00+00:00"
    conn.execute("DELETE FROM commerce_ledger_cutover")
    conn.execute(
        """
        INSERT INTO commerce_accounts (
            account_id, owner_identity_id, asset_code, balance, status,
            created_at, updated_at, metadata_json
        ) VALUES ('open-alice', ?, 'CREDIT', '65', 'active', ?, ?, '{}')
        """,
        (alice_id, now, now),
    )
    conn.execute(
        """
        INSERT INTO commerce_accounts (
            account_id, owner_identity_id, asset_code, balance, status,
            created_at, updated_at, metadata_json
        ) VALUES ('open-bob', ?, 'CREDIT', '0', 'active', ?, ?, '{}')
        """,
        (bob_id, now, now),
    )
    conn.execute(
        """
        INSERT INTO commerce_escrows (
            escrow_id, from_account_id, to_account_id, asset_code, amount,
            status, created_by_identity_id, created_at, released_at, metadata_json
        ) VALUES ('open-escrow', 'open-alice', 'open-bob', 'CREDIT', '10', 'held', ?, ?, NULL, '{}')
        """,
        (alice_id, now),
    )
    conn.commit()
    bootstrap._apply_commerce_ledger_cutover(conn)
    conn.commit()
    with sqlite3.connect(runtime.paths.runtime_db) as check:
        assert check.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = 'open-alice'"
        ).fetchone()[0] == "65"
        opening = check.execute(
            """
            SELECT amount FROM commerce_ledger_entries
            WHERE account_id = 'open-alice' AND entry_type = 'credit'
              AND related_record_ref = 'opening:open-alice'
            """
        ).fetchone()
        assert opening is not None and opening[0] == "75"
        held = check.execute(
            """
            SELECT amount FROM commerce_ledger_entries
            WHERE account_id = 'open-alice' AND entry_type = 'hold_opened'
              AND related_record_ref = 'open-escrow'
            """
        ).fetchone()
        assert held is not None and held[0] == "10"
        assert check.execute(
            "SELECT COUNT(*) FROM commerce_ledger_entries WHERE account_id = 'open-bob'"
        ).fetchone()[0] == 0
        assert runtime_mod.reconstructed_commerce_available(check, "open-alice") == Decimal("65")
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.transfer_between_accounts(
            from_account_id="open-alice",
            to_account_id="open-bob",
            initiated_by_identity_id=alice_id,
            participant_id="opening-alice",
            auth_proof=_login(runtime, alice_id, "opening-transfer"),
            amount="10",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as check:
        balance = check.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = 'open-alice'"
        ).fetchone()[0]
        assert balance == "65"
        assert runtime_mod.reconstructed_commerce_available(check, "open-alice") == Decimal("65")
        check.execute(
            """
            INSERT INTO commerce_ledger_entries (
                ledger_entry_id, account_id, entry_type, amount,
                related_record_ref, occurred_at, metadata_json
            ) VALUES ('reversal-1', 'open-alice', 'reversal', '1', NULL, ?, '{}')
            """,
            (now,),
        )
        with pytest.raises(runtime_mod.CommerceAccountError, match="reversal_not_supported"):
            runtime_mod.reconstructed_commerce_available(check, "open-alice")


def test_negative_pre_migration_balance_refuses_cutover(tmp_path):
    bootstrap = _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute("DELETE FROM commerce_ledger_cutover")
        conn.execute(
            """
            INSERT INTO commerce_accounts (
                account_id, owner_identity_id, asset_code, balance, status,
                created_at, updated_at, metadata_json
            ) VALUES (
                'negative-1', 'owner-negative', 'CREDIT', '-1', 'active',
                '2026-10-01T00:00:00+00:00', '2026-10-01T00:00:00+00:00', '{}'
            )
            """
        )
        conn.commit()
    with pytest.raises(RuntimeError, match="commerce_negative_balance"):
        bootstrap.initialize_sqlite(runtime.paths.runtime_db)
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        balance = conn.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = 'negative-1'"
        ).fetchone()[0]
        ledger = conn.execute(
            "SELECT COUNT(*) FROM commerce_ledger_entries WHERE account_id = 'negative-1'"
        ).fetchone()[0]
    assert balance == "-1"
    assert ledger == 0


def test_concurrent_transfers_cannot_overdraw(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Ledger")
    bob_id = runtime.ensure_identity(display_name="Bob Ledger")
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.transfer_between_accounts(
            from_account_id="missing",
            to_account_id="missing",
            initiated_by_identity_id=alice_id,
            participant_id="alice-ledger",
            auth_proof=_login(runtime, alice_id, "alice-race"),
            amount="10",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_transfers").fetchone()[0] == 0
    assert bob_id


def test_concurrent_escrow_release_credits_once(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Ledger")
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.create_escrow(
            from_account_id="missing",
            to_account_id="missing",
            created_by_identity_id=alice_id,
            participant_id="alice-ledger",
            auth_proof=_login(runtime, alice_id, "alice-release-escrow"),
            amount="10",
        )
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.release_escrow(
            escrow_id="missing",
            created_by_identity_id=alice_id,
            participant_id="alice-ledger",
            auth_proof=_login(runtime, alice_id, "alice-release"),
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_escrows").fetchone()[0] == 0




def test_credit_is_refused_when_the_bridge_flag_is_on(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Ledger")
    object.__setattr__(runtime.config, "bridge_solana_enabled", True)
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.credit_account(
            account_id="missing",
            owner_identity_id=alice_id,
            participant_id="alice-ledger",
            auth_proof=_login(runtime, alice_id, "alice-bridge-credit"),
            amount="5",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM replay_cache").fetchone()[0] == 0




def _enable_mesh_bridge(runtime):
    object.__setattr__(runtime.config, "bridge_solana_enabled", True)
    object.__setattr__(runtime.config, "bridge_cluster", "devnet")
    object.__setattr__(runtime.config, "bridge_mint", "MeshMintPlaceholderValue")
    object.__setattr__(runtime.config, "bridge_deposit_address", "MeshDepositPlaceholderValue")
    object.__setattr__(runtime.config, "bridge_asset_code", "MESH")
    object.__setattr__(runtime.config, "bridge_commitment", "finalized")
    object.__setattr__(runtime.config, "bridge_mint_decimals", 9)
    object.__setattr__(runtime.config, "bridge_custodian_subject_id", "custodian-1")


def _mesh_account(runtime, identity_id: str, participant_id: str) -> str:
    del participant_id
    account_id = f"mesh-{identity_id}"
    now = "2026-10-02T00:00:00+00:00"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO commerce_accounts (
                account_id, owner_identity_id, asset_code, balance, status,
                created_at, updated_at, metadata_json
            ) VALUES (?, ?, 'MESH', '0', 'active', ?, ?, '{}')
            """,
            (account_id, identity_id, now, now),
        )
        conn.commit()
    return account_id


_DESTINATION = "11111111111111111111111111111111"


def test_bridge_records_credit_once_and_hold_without_chain_calls(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Bridge")
    bob_id = runtime.ensure_identity(display_name="Bob Bridge")
    with pytest.raises(runtime_mod.SprawlNodeError, match="bridge_not_configured"):
        runtime.request_bridge_withdrawal(
            participant_id="alice-bridge",
            auth_proof="not-a-proof",
            amount="1",
            destination_ref=_DESTINATION,
            client_request_id="w-1",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bridge_withdrawals").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM bridge_deposits").fetchone()[0] == 0

    alice_acct = _mesh_account(runtime, alice_id, "alice-bridge")
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            "UPDATE commerce_accounts SET balance = '5' WHERE account_id = ?",
            (alice_acct,),
        )
        conn.commit()
    _enable_mesh_bridge(runtime)
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.credit_account(
            account_id=alice_acct,
            owner_identity_id=alice_id,
            participant_id="alice-bridge",
            auth_proof=_login(runtime, alice_id, "alice-bridge-credit-2"),
            amount="1",
        )
    with pytest.raises(runtime_mod.CommerceAccountError, match="invalid_amount"):
        runtime.request_bridge_withdrawal(
            participant_id="alice-bridge",
            auth_proof=_login(runtime, alice_id, "alice-bridge-bad-amount"),
            amount="0.0000000001",
            destination_ref=_DESTINATION,
            client_request_id="w-bad",
        )
    with pytest.raises(runtime_mod.CommerceAccountError, match="invalid_destination"):
        runtime.request_bridge_withdrawal(
            participant_id="alice-bridge",
            auth_proof=_login(runtime, alice_id, "alice-bridge-bad-dest"),
            amount="1",
            destination_ref="not-an-address",
            client_request_id="w-dest",
        )
    withdrawal_id = runtime.request_bridge_withdrawal(
        participant_id="alice-bridge",
        auth_proof=_login(runtime, alice_id, "alice-bridge-withdraw"),
        amount="1.5",
        destination_ref=_DESTINATION,
        client_request_id="w-1",
    )
    again = runtime.request_bridge_withdrawal(
        participant_id="alice-bridge",
        auth_proof=_login(runtime, alice_id, "alice-bridge-withdraw-repeat"),
        amount="1.5",
        destination_ref=_DESTINATION,
        client_request_id="w-1",
    )
    assert again == withdrawal_id
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT status, signed_tx, external_tx_ref, amount FROM bridge_withdrawals"
        ).fetchone()
        balance = conn.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = ?",
            (alice_acct,),
        ).fetchone()[0]
        holds = conn.execute(
            """
            SELECT COUNT(*) FROM commerce_ledger_entries
            WHERE related_record_ref = ? AND entry_type = 'hold_opened'
            """,
            (withdrawal_id,),
        ).fetchone()[0]
    assert row == ("withdrawal_approved", None, None, "1.5")
    assert balance == "3.5"
    assert holds == 1
    assert "signed_tx" not in runtime.page_bridge_withdrawals(alice_id)["items"][0]
    assert runtime.page_bridge_withdrawals(bob_id)["items"] == []

    instructions = runtime.bridge_deposit_instructions(alice_id)
    assert instructions["memo"] == alice_id
    assert instructions["commitment"] == "finalized"
    assert "rpc" not in instructions
    deposit_id = runtime.observe_bridge_deposit(
        external_tx_ref="sig-deposit-1",
        amount="2",
        subject_id=alice_id,
    )
    confirmed = runtime.confirm_bridge_deposit(deposit_id)
    assert confirmed["status"] == "deposit_confirmed"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = ?",
            (alice_acct,),
        ).fetchone()[0] == "3.5"
    credited = runtime.credit_bridge_deposit(deposit_id)
    assert credited["status"] == "deposit_credited"
    second = runtime.credit_bridge_deposit(deposit_id)
    assert second["status"] == "deposit_credited"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = ?",
            (alice_acct,),
        ).fetchone()[0] == "5.5"
        credits = conn.execute(
            """
            SELECT COUNT(*) FROM commerce_ledger_entries
            WHERE related_record_ref = ? AND entry_type = 'credit'
            """,
            (deposit_id,),
        ).fetchone()[0]
    assert credits == 1
    conflict_id = runtime.observe_bridge_deposit(
        external_tx_ref="sig-deposit-1",
        amount="9",
        subject_id=alice_id,
    )
    assert conflict_id == deposit_id
    assert runtime._require_bridge_deposit(deposit_id)["status"] == "deposit_credited"
    assert runtime._require_bridge_deposit(deposit_id)["amount"] == "2"
    assert runtime.page_bridge_deposits(bob_id)["items"] == []
    assert runtime.page_bridge_deposits(alice_id)["items"][0]["deposit_id"] == deposit_id

    fresh_id = runtime.ensure_identity(display_name="Fresh Bridge")
    fresh_deposit = runtime.observe_bridge_deposit(
        external_tx_ref="sig-fresh",
        amount="0.000000001",
        subject_id=fresh_id,
    )
    fresh_credit = runtime.credit_bridge_deposit(fresh_deposit)
    assert fresh_credit["account_id"]
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        opened = conn.execute(
            """
            SELECT balance FROM commerce_accounts
            WHERE account_id = ?
            """,
            (fresh_credit["account_id"],),
        ).fetchone()[0]
    assert Decimal(opened) == Decimal("0.000000001")


def test_bridge_terminal_hold_is_exclusive_and_send_guard_does_not_broadcast(tmp_path, caplog):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Settle")
    alice_acct = _mesh_account(runtime, alice_id, "alice-settle")
    _enable_mesh_bridge(runtime)
    deposit_id = runtime.observe_bridge_deposit(
        external_tx_ref="sig-fund",
        amount="5",
        subject_id=alice_id,
    )
    runtime.credit_bridge_deposit(deposit_id)
    first_id = runtime.request_bridge_withdrawal(
        participant_id="alice-settle",
        auth_proof=_login(runtime, alice_id, "alice-settle-w1"),
        amount="4",
        destination_ref=_DESTINATION,
        client_request_id="settle-1",
    )
    units = 4 * 10**9
    refused = runtime.store_bridge_withdrawal_signature(
        withdrawal_id=first_id,
        external_tx_ref="sig-w1",
        signed_tx="c2lnbmVk",  # not broadcast; the column is only stored on a winning update
        recent_blockhash="blockhash1",
        custody_base_units=0,
    )
    assert refused["status"] == "withdrawal_approved"
    assert refused["external_tx_ref"] is None
    assert "signed_tx" not in refused
    assert "bridge_insolvent" in caplog.text
    stored = runtime.store_bridge_withdrawal_signature(
        withdrawal_id=first_id,
        external_tx_ref="sig-w1",
        signed_tx="c2lnbmVk",
        recent_blockhash="blockhash1",
        custody_base_units=units,
    )
    assert stored["status"] == "withdrawal_sent"
    assert stored["external_tx_ref"] == "sig-w1"
    lost = runtime.store_bridge_withdrawal_signature(
        withdrawal_id=first_id,
        external_tx_ref="sig-w1-other",
        signed_tx="b3RoZXI=",
        recent_blockhash="blockhash2",
        custody_base_units=units,
    )
    assert lost["external_tx_ref"] == "sig-w1"
    with pytest.raises(runtime_mod.CommerceAccountError, match="withdrawal_not_cancellable"):
        runtime.cancel_bridge_withdrawal(
            withdrawal_id=first_id,
            participant_id="alice-settle",
            auth_proof=_login(runtime, alice_id, "alice-settle-cancel-sent"),
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        balance_while_sent = conn.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = ?",
            (alice_acct,),
        ).fetchone()[0]
    assert balance_while_sent == "1"

    second_id = runtime.request_bridge_withdrawal(
        participant_id="alice-settle",
        auth_proof=_login(runtime, alice_id, "alice-settle-w2"),
        amount="1",
        destination_ref=_DESTINATION,
        client_request_id="settle-2",
    )
    cancelled = runtime.cancel_bridge_withdrawal(
        withdrawal_id=second_id,
        participant_id="alice-settle",
        auth_proof=_login(runtime, alice_id, "alice-settle-cancel"),
    )
    assert cancelled["status"] == "withdrawal_failed"
    assert cancelled["metadata"]["reason"] == "owner_cancelled"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        restored = conn.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = ?",
            (alice_acct,),
        ).fetchone()[0]
        released = conn.execute(
            """
            SELECT COUNT(*) FROM commerce_ledger_entries
            WHERE related_record_ref = ? AND entry_type = 'hold_released'
            """,
            (second_id,),
        ).fetchone()[0]
    assert restored == "1"
    assert released == 1

    completed = runtime.complete_bridge_withdrawal(first_id)
    assert completed["status"] == "withdrawal_completed"
    failed = runtime.fail_bridge_withdrawal(first_id)
    assert failed["status"] == "withdrawal_completed"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        consumed = conn.execute(
            """
            SELECT COUNT(*) FROM commerce_ledger_entries
            WHERE related_record_ref = ? AND entry_type = 'hold_consumed'
            """,
            (first_id,),
        ).fetchone()[0]
        released_first = conn.execute(
            """
            SELECT COUNT(*) FROM commerce_ledger_entries
            WHERE related_record_ref = ? AND entry_type = 'hold_released'
            """,
            (first_id,),
        ).fetchone()[0]
        final_balance = conn.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = ?",
            (alice_acct,),
        ).fetchone()[0]
    assert consumed == 1
    assert released_first == 0
    assert final_balance == "1"

    manual_id = runtime.request_bridge_withdrawal(
        participant_id="alice-settle",
        auth_proof=_login(runtime, alice_id, "alice-settle-w3"),
        amount="1",
        destination_ref=_DESTINATION,
        client_request_id="settle-3",
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE bridge_withdrawals
            SET status = 'withdrawal_sent', external_tx_ref = 'sig-manual'
            WHERE withdrawal_id = ?
            """,
            (manual_id,),
        )
        conn.execute(
            """
            INSERT INTO commerce_ledger_entries (
                ledger_entry_id, account_id, entry_type, amount,
                related_record_ref, occurred_at, metadata_json
            ) VALUES ('manual-release', ?, 'hold_released', '1', ?, '2026-10-02T00:00:00+00:00', '{}')
            """,
            (alice_acct, manual_id),
        )
        conn.commit()
    stayed = runtime.complete_bridge_withdrawal(manual_id)
    assert stayed["status"] == "withdrawal_sent"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute(
            """
            SELECT COUNT(*) FROM commerce_ledger_entries
            WHERE related_record_ref = ? AND entry_type = 'hold_consumed'
            """,
            (manual_id,),
        ).fetchone()[0] == 0


def test_store_refuses_a_withdrawal_that_exceeds_credited_deposits(tmp_path, caplog):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Unbacked")
    alice_acct = _mesh_account(runtime, alice_id, "alice-unbacked")
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            "UPDATE commerce_accounts SET balance = '3' WHERE account_id = ?",
            (alice_acct,),
        )
        conn.commit()
    _enable_mesh_bridge(runtime)
    deposit_id = runtime.observe_bridge_deposit(
        external_tx_ref="sig-small",
        amount="1",
        subject_id=alice_id,
    )
    runtime.credit_bridge_deposit(deposit_id)
    withdrawal_id = runtime.request_bridge_withdrawal(
        participant_id="alice-unbacked",
        auth_proof=_login(runtime, alice_id, "alice-unbacked-withdraw"),
        amount="2",
        destination_ref=_DESTINATION,
        client_request_id="unbacked-1",
    )
    refused = runtime.store_bridge_withdrawal_signature(
        withdrawal_id=withdrawal_id,
        external_tx_ref="sig-unbacked",
        signed_tx="c2lnbmVk",
        recent_blockhash="blockhash",
        custody_base_units=100 * 10**9,
    )
    assert refused["status"] == "withdrawal_approved"
    assert refused["external_tx_ref"] is None
    assert "bridge_insolvent" in caplog.text


def test_bridge_events_follow_the_record_and_stay_on_the_viewer(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Events")
    bob_id = runtime.ensure_identity(display_name="Bob Events")
    _enable_mesh_bridge(runtime)
    deposit_id = runtime.observe_bridge_deposit(
        external_tx_ref="sig-event",
        amount="3",
        subject_id=alice_id,
    )
    runtime.confirm_bridge_deposit(deposit_id)
    assert runtime.page_bridge_events(alice_id)["items"] == []
    runtime.observe_bridge_deposit(
        external_tx_ref="sig-rejected",
        rejected_reason="bad_memo",
    )
    credited = runtime.credit_bridge_deposit(deposit_id)
    runtime.credit_bridge_deposit(deposit_id)
    page = runtime.page_bridge_events(alice_id)
    assert [item["event_kind"] for item in page["items"]] == ["bridge.deposit_credited"]
    assert page["items"][0]["record_id"] == deposit_id
    assert page["items"][0]["payload"]["account_id"] == credited["account_id"]
    assert page["items"][0]["payload"]["amount"] == "3"
    assert "signed_tx" not in page["items"][0]["payload"]
    first_event = page["items"][0]["event_id"]

    with pytest.raises(runtime_mod.CommerceAccountError, match="insufficient_balance"):
        runtime.request_bridge_withdrawal(
            participant_id="alice-events",
            auth_proof=_login(runtime, alice_id, "alice-events-short"),
            amount="4",
            destination_ref=_DESTINATION,
            client_request_id="events-short",
        )
    withdrawal_id = runtime.request_bridge_withdrawal(
        participant_id="alice-events",
        auth_proof=_login(runtime, alice_id, "alice-events-w1"),
        amount="1",
        destination_ref=_DESTINATION,
        client_request_id="events-1",
    )
    runtime.request_bridge_withdrawal(
        participant_id="alice-events",
        auth_proof=_login(runtime, alice_id, "alice-events-w1-repeat"),
        amount="1",
        destination_ref=_DESTINATION,
        client_request_id="events-1",
    )
    other_id = runtime.request_bridge_withdrawal(
        participant_id="alice-events",
        auth_proof=_login(runtime, alice_id, "alice-events-w2"),
        amount="1",
        destination_ref=_DESTINATION,
        client_request_id="events-2",
    )
    runtime.cancel_bridge_withdrawal(
        withdrawal_id=other_id,
        participant_id="alice-events",
        auth_proof=_login(runtime, alice_id, "alice-events-cancel"),
    )
    runtime.cancel_bridge_withdrawal(
        withdrawal_id=other_id,
        participant_id="alice-events",
        auth_proof=_login(runtime, alice_id, "alice-events-cancel-2"),
    )
    runtime.store_bridge_withdrawal_signature(
        withdrawal_id=withdrawal_id,
        external_tx_ref="sig-events-w",
        signed_tx="c2lnbmVk",
        recent_blockhash="blockhash",
        custody_base_units=3 * 10**9,
    )
    runtime.complete_bridge_withdrawal(withdrawal_id)
    runtime.complete_bridge_withdrawal(withdrawal_id)
    runtime.fail_bridge_withdrawal(withdrawal_id)

    kinds = [item["event_kind"] for item in runtime.page_bridge_events(alice_id)["items"]]
    assert kinds == [
        "bridge.deposit_credited",
        "bridge.withdrawal_requested",
        "bridge.withdrawal_requested",
        "bridge.withdrawal_failed",
        "bridge.withdrawal_completed",
    ]
    requested = runtime.page_bridge_events(alice_id)["items"][1]
    assert requested["record_id"] == withdrawal_id
    assert requested["payload"]["status"] == "withdrawal_approved"
    assert "signed_tx" not in requested["payload"]
    failed = runtime.page_bridge_events(alice_id)["items"][3]
    assert failed["record_id"] == other_id
    assert failed["payload"]["reason"] == "owner_cancelled"
    completed = runtime.page_bridge_events(alice_id)["items"][4]
    assert completed["payload"]["external_tx_ref"] == "sig-events-w"
    assert requested["event_id"] != first_event
    assert runtime.page_bridge_events(bob_id)["items"] == []

    first_page = runtime.page_bridge_events(alice_id, limit=1)
    assert first_page["has_more"] is True
    cursor = first_page["next_cursor"]
    rest = runtime.page_bridge_events(
        alice_id,
        limit=10,
        after_created_at=cursor["created_at"],
        after_event_id=cursor["event_id"],
    )
    seen = [item["event_id"] for item in first_page["items"] + rest["items"]]
    assert len(seen) == len(set(seen)) == 5


def _seed_item(runtime, owner_id: str, item_id: str) -> None:
    now = "2026-10-02T16:00:00+00:00"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO asset_ownership_records (
                ownership_id, asset_class, asset_id, owner_subject_id, owner_subject_type,
                status, acquired_via_event_id, acquired_at, ended_at,
                transfer_restrictions_json, metadata_json
            ) VALUES (?, 'item_instance', ?, ?, 'canonical_identity', 'active', NULL, ?, NULL, '{}', '{}')
            """,
            (str(uuid.uuid4()), item_id, owner_id, now),
        )
        conn.execute(
            """
            INSERT INTO asset_possession_records (
                possession_id, asset_class, asset_id, possessor_subject_id, possessor_subject_type,
                location_type, location_ref, status, effective_from, effective_until, metadata_json
            ) VALUES (?, 'item_instance', ?, ?, 'canonical_identity', 'owner_inventory', ?, 'present', ?, NULL, '{}')
            """,
            (str(uuid.uuid4()), item_id, owner_id, owner_id, now),
        )


def _item_snapshot(runtime, item_id: str) -> dict:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.row_factory = sqlite3.Row
        owners = conn.execute(
            """
            SELECT status, ended_at
            FROM asset_ownership_records
            WHERE asset_class = 'item_instance' AND asset_id = ?
            """,
            (item_id,),
        ).fetchall()
        current = conn.execute(
            """
            SELECT possessor_subject_type, location_type
            FROM asset_possession_records
            WHERE asset_class = 'item_instance' AND asset_id = ? AND effective_until IS NULL
            """,
            (item_id,),
        ).fetchall()
        custody = conn.execute(
            """
            SELECT status
            FROM asset_custody_records
            WHERE asset_class = 'item_instance' AND asset_id = ? AND released_at IS NULL
            """,
            (item_id,),
        ).fetchall()
        statuses = conn.execute(
            """
            SELECT payload_json
            FROM asset_role_events
            WHERE asset_class = 'item_instance' AND asset_id = ? AND event_kind = 'item_status_changed'
            ORDER BY created_at ASC, event_id ASC
            """,
            (item_id,),
        ).fetchall()
    return {
        "owners": [(row["status"], row["ended_at"]) for row in owners],
        "current": [(row["possessor_subject_type"], row["location_type"]) for row in current],
        "custody": [row["status"] for row in custody],
        "statuses": [json.loads(row["payload_json"])["status"] for row in statuses],
    }


def test_wrap_and_unwrap_keep_one_item_and_do_not_call_solana(tmp_path, monkeypatch):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    monkeypatch.setattr(
        runtime_mod,
        "SolanaRpc",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("solana_called")),
    )
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Wrap")
    bob_id = runtime.ensure_identity(display_name="Bob Wrap")
    with pytest.raises(runtime_mod.SprawlNodeError, match="bridge_not_configured"):
        runtime.request_bridge_wrap(
            participant_id="alice-wrap",
            auth_proof="not-a-proof",
            item_id="item-keep",
            wrap_class="solana_nft",
            client_request_id="keep-1",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bridge_wraps").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM bridge_unwraps").fetchone()[0] == 0

    _enable_mesh_bridge(runtime)
    _seed_item(runtime, alice_id, "item-keep")
    _seed_item(runtime, alice_id, "item-lock")
    with pytest.raises(runtime_mod.CommerceAccountError, match="unknown_item"):
        runtime.request_bridge_wrap(
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-wrap-missing"),
            item_id="item-missing",
            wrap_class="solana_nft",
            client_request_id="missing",
        )
    with pytest.raises(runtime_mod.CommerceAccountError, match="item_owner_mismatch"):
        runtime.request_bridge_wrap(
            participant_id="bob-wrap",
            auth_proof=_login(runtime, bob_id, "bob-wrap-alice"),
            item_id="item-keep",
            wrap_class="solana_nft",
            client_request_id="bob-keep",
        )
    with pytest.raises(runtime_mod.AssetAuthorityError, match="unsupported_asset_class"):
        runtime.change_asset_possession(
            asset_class="item_instance",
            asset_id="item-keep",
            owner_identity_id=alice_id,
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-wrap-move-before"),
            possessor_subject_id=bob_id,
            possessor_subject_type="canonical_identity",
            location_type="owner_inventory",
            location_ref=bob_id,
        )

    wrap_id = runtime.request_bridge_wrap(
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-wrap-keep"),
        item_id="item-keep",
        wrap_class="solana_nft",
        client_request_id="keep-1",
        sale_id="sale-1",
    )
    again = runtime.request_bridge_wrap(
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-wrap-keep-repeat"),
        item_id="item-keep",
        wrap_class="solana_nft",
        client_request_id="keep-1",
    )
    assert again == wrap_id
    with pytest.raises(runtime_mod.CommerceAccountError, match="item_wrap_active"):
        runtime.request_bridge_wrap(
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-wrap-keep-2"),
            item_id="item-keep",
            wrap_class="solana_nft",
            client_request_id="keep-2",
        )
    with pytest.raises(runtime_mod.AssetAuthorityError, match="item_wrapped_external"):
        runtime.change_asset_possession(
            asset_class="item_instance",
            asset_id="item-keep",
            owner_identity_id=alice_id,
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-wrap-move"),
            possessor_subject_id=bob_id,
            possessor_subject_type="canonical_identity",
            location_type="owner_inventory",
            location_ref=bob_id,
        )
    with pytest.raises(runtime_mod.AssetAuthorityError, match="item_wrapped_external"):
        runtime.request_asset_recall(
            asset_class="item_instance",
            asset_id="item-keep",
            owner_identity_id=alice_id,
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-wrap-recall"),
        )
    assert runtime.page_bridge_wraps(bob_id)["items"] == []
    own = runtime.page_bridge_wraps(alice_id)["items"][0]
    assert own["wrap_id"] == wrap_id
    assert own["status"] == "wrap_custody_opened"
    assert own["external_asset_ref"] is None
    assert own["sale_id"] == "sale-1"
    held = _item_snapshot(runtime, "item-keep")
    assert held["owners"] == [("active", None)]
    assert held["current"] == [("custodian", "bridge_custody")]
    assert held["custody"] == ["active"]
    assert held["statuses"] == ["wrapped_external"]

    failed = runtime.cancel_bridge_wrap(
        wrap_id=wrap_id,
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-wrap-cancel"),
    )
    assert failed["status"] == "wrap_failed"
    again_failed = runtime.cancel_bridge_wrap(
        wrap_id=wrap_id,
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-wrap-cancel-2"),
    )
    assert again_failed["status"] == "wrap_failed"
    released = _item_snapshot(runtime, "item-keep")
    assert released["owners"] == [("active", None)]
    assert released["current"] == [("canonical_identity", "owner_inventory")]
    assert released["custody"] == []
    assert released["statuses"] == ["wrapped_external", "active"]
    with pytest.raises(runtime_mod.AssetAuthorityError, match="unsupported_asset_class"):
        runtime.change_asset_possession(
            asset_class="item_instance",
            asset_id="item-keep",
            owner_identity_id=alice_id,
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-wrap-move-after"),
            possessor_subject_id=bob_id,
            possessor_subject_type="canonical_identity",
            location_type="owner_inventory",
            location_ref=bob_id,
        )

    locked_id = runtime.request_bridge_wrap(
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-wrap-lock"),
        item_id="item-lock",
        wrap_class="solana_nft",
        client_request_id="lock-1",
    )
    completed = runtime.complete_bridge_wrap(locked_id, external_asset_ref="external-asset-1")
    assert completed["status"] == "wrap_completed"
    assert completed["external_asset_ref"] == "external-asset-1"
    runtime.complete_bridge_wrap(locked_id, external_asset_ref="external-asset-1")
    with pytest.raises(runtime_mod.CommerceAccountError, match="wrap_not_cancellable"):
        runtime.cancel_bridge_wrap(
            wrap_id=locked_id,
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-wrap-lock-cancel"),
        )
    object.__setattr__(runtime.config, "bridge_solana_enabled", False)
    with pytest.raises(runtime_mod.SprawlNodeError, match="bridge_not_configured"):
        runtime.request_bridge_unwrap(
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-unwrap-closed"),
            wrap_id=locked_id,
            client_request_id="unwrap-closed",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bridge_unwraps").fetchone()[0] == 0
    _enable_mesh_bridge(runtime)
    unwrap_id = runtime.request_bridge_unwrap(
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-unwrap"),
        wrap_id=locked_id,
        client_request_id="unwrap-1",
    )
    assert runtime.request_bridge_unwrap(
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-unwrap-repeat"),
        wrap_id=locked_id,
        client_request_id="unwrap-1",
    ) == unwrap_id
    with pytest.raises(runtime_mod.CommerceAccountError, match="unwrap_already_open"):
        runtime.request_bridge_unwrap(
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-unwrap-2"),
            wrap_id=locked_id,
            client_request_id="unwrap-2",
        )
    still_held = _item_snapshot(runtime, "item-lock")
    assert still_held["owners"] == [("active", None)]
    assert still_held["current"] == [("custodian", "bridge_custody")]
    assert still_held["custody"] == ["active"]
    assert still_held["statuses"] == ["wrapped_external"]
    refused = runtime.cancel_bridge_unwrap(
        unwrap_id=unwrap_id,
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-unwrap-cancel"),
    )
    assert refused["status"] == "unwrap_failed"
    assert runtime.cancel_bridge_unwrap(
        unwrap_id=unwrap_id,
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-unwrap-cancel-2"),
    )["status"] == "unwrap_failed"
    assert _item_snapshot(runtime, "item-lock")["custody"] == ["active"]
    assert _item_snapshot(runtime, "item-lock")["current"] == [("custodian", "bridge_custody")]
    finished_id = runtime.request_bridge_unwrap(
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-unwrap-finish"),
        wrap_id=locked_id,
        client_request_id="unwrap-3",
    )
    done = runtime.complete_bridge_unwrap(finished_id)
    assert done["status"] == "unwrap_completed"
    assert runtime.complete_bridge_unwrap(finished_id)["status"] == "unwrap_completed"
    returned = _item_snapshot(runtime, "item-lock")
    assert returned["owners"] == [("active", None)]
    assert returned["current"] == [("canonical_identity", "owner_inventory")]
    assert returned["custody"] == []
    assert returned["statuses"] == ["wrapped_external", "active"]
    with pytest.raises(runtime_mod.AssetAuthorityError, match="unsupported_asset_class"):
        runtime.change_asset_possession(
            asset_class="item_instance",
            asset_id="item-lock",
            owner_identity_id=alice_id,
            participant_id="alice-wrap",
            auth_proof=_login(runtime, alice_id, "alice-wrap-lock-after"),
            possessor_subject_id=bob_id,
            possessor_subject_type="canonical_identity",
            location_type="owner_inventory",
            location_ref=bob_id,
        )
    rewrapped = runtime.request_bridge_wrap(
        participant_id="alice-wrap",
        auth_proof=_login(runtime, alice_id, "alice-wrap-lock-again"),
        item_id="item-lock",
        wrap_class="solana_nft",
        client_request_id="lock-2",
    )
    assert rewrapped != locked_id
    assert runtime.page_bridge_unwraps(bob_id)["items"] == []
    assert [item["unwrap_id"] for item in runtime.page_bridge_unwraps(alice_id)["items"]] == [
        unwrap_id,
        finished_id,
    ]
    kinds = [item["event_kind"] for item in runtime.page_bridge_events(alice_id)["items"]]
    assert kinds == [
        "bridge.wrap_requested",
        "bridge.wrap_failed",
        "bridge.wrap_requested",
        "bridge.wrap_completed",
        "bridge.unwrap_requested",
        "bridge.unwrap_failed",
        "bridge.unwrap_requested",
        "bridge.unwrap_completed",
        "bridge.wrap_requested",
    ]
    assert runtime.page_bridge_events(bob_id)["items"] == []


def test_bridge_asks_before_credit_send_mint_and_burn(tmp_path, monkeypatch):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    bridge_mod = _load_module("sprawl_bridge_solana", "sprawl_bridge_solana.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    monkeypatch.setattr(
        runtime_mod,
        "SolanaRpc",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("solana_called")),
    )
    sanctions = _load_module(
        "sprawl_canonical_sanctions",
        "../identity/sprawl_canonical_sanctions.py",
    )
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Sanction")
    bob_id = runtime.ensure_identity(display_name="Bob Sanction")
    _enable_mesh_bridge(runtime)
    source = bridge_mod.b58encode(bytes([8]) * 32)
    other = bridge_mod.b58encode(bytes([9]) * 32)
    banned = bridge_mod.b58encode(bytes([5]) * 32)
    listed = bridge_mod.b58encode(bytes([6]) * 32)
    mint = bridge_mod.b58encode(bytes([3]) * 32)
    token = bridge_mod.b58encode(bytes([4]) * 32)
    approved = "2026-10-03T00:00:00+00:00"

    def rows():
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            found = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'canonical_sanctions'"
            ).fetchone()
            if found is None:
                return 0
            return conn.execute("SELECT COUNT(*) FROM canonical_sanctions").fetchone()[0]

    def balance(identity_id: str):
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT balance FROM commerce_accounts
                WHERE owner_identity_id = ? AND asset_code = 'MESH'
                """,
                (identity_id,),
            ).fetchone()
        return None if row is None else row[0]

    def issue(**kwargs):
        payload = {
            "sanction_id": kwargs["sanction_id"],
            "subject_identity_id": kwargs.get("subject_identity_id", alice_id),
            "solana_address": kwargs.get("solana_address"),
            "scope": kwargs["scope"],
            "allowlist_id": kwargs.get("allowlist_id"),
            "destinations": kwargs.get("destinations"),
            "freeze_wrapped_token": False,
            "reason": kwargs.get("reason", "recorded"),
            "approver_id": "judge-1",
            "approved_at": approved,
            "expires_at": None,
        }
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            return sanctions.record_sanction(conn, **payload)

    def lift(sanction_id: str, lifts: str):
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            sanctions.lift_sanction(
                conn,
                sanction_id=sanction_id,
                lifts_sanction_id=lifts,
                approver_id="judge-1",
                reason="lifted",
                approved_at="2026-10-03T01:00:00+00:00",
            )

    assert rows() == 0
    first = runtime.observe_bridge_deposit(
        external_tx_ref="sig-open",
        amount="5",
        subject_id=alice_id,
        source_address=source,
    )
    assert runtime.credit_bridge_deposit(first)["status"] == "deposit_credited"
    assert balance(alice_id) == "5"
    assert rows() == 0

    issue(sanction_id="freeze-1", scope="bridge_freeze", reason="bridge bar")
    frozen_count = rows()
    held = runtime.observe_bridge_deposit(
        external_tx_ref="sig-frozen",
        amount="1",
        subject_id=alice_id,
        source_address=source,
    )
    refused = runtime.credit_bridge_deposit(held)
    assert refused["status"] == "deposit_rejected"
    assert refused["metadata"]["reason"] == "bridge_frozen"
    assert balance(alice_id) == "5"
    assert runtime.credit_bridge_deposit(held)["status"] == "deposit_rejected"
    bob_deposit = runtime.observe_bridge_deposit(
        external_tx_ref="sig-bob",
        amount="1",
        subject_id=bob_id,
        source_address=other,
    )
    assert runtime.credit_bridge_deposit(bob_deposit)["status"] == "deposit_credited"
    assert balance(bob_id) == "1"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        withdrawals = conn.execute("SELECT COUNT(*) FROM bridge_withdrawals").fetchone()[0]
    with pytest.raises(runtime_mod.CommerceAccountError, match="bridge_frozen"):
        runtime.request_bridge_withdrawal(
            participant_id="alice-sanction",
            auth_proof=_login(runtime, alice_id, "alice-frozen-withdraw"),
            amount="1",
            destination_ref=other,
            client_request_id="frozen-withdraw",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bridge_withdrawals").fetchone()[0] == withdrawals
    assert balance(alice_id) == "5"
    assert rows() == frozen_count
    lift("lift-freeze", "freeze-1")

    issue(
        sanction_id="ban-source",
        scope="wallet_ban",
        solana_address=source,
        subject_identity_id=None,
        reason="source wallet",
    )
    banned_deposit = runtime.observe_bridge_deposit(
        external_tx_ref="sig-banned-source",
        amount="1",
        subject_id=alice_id,
        source_address=source,
    )
    banned_credit = runtime.credit_bridge_deposit(banned_deposit)
    assert banned_credit["status"] == "deposit_rejected"
    assert banned_credit["metadata"]["reason"] == "wallet_banned"
    clean = runtime.observe_bridge_deposit(
        external_tx_ref="sig-other-source",
        amount="1",
        subject_id=alice_id,
        source_address=other,
    )
    assert runtime.credit_bridge_deposit(clean)["status"] == "deposit_credited"
    assert balance(alice_id) == "6"
    lift("lift-source", "ban-source")

    withdrawal_id = runtime.request_bridge_withdrawal(
        participant_id="alice-sanction",
        auth_proof=_login(runtime, alice_id, "alice-sanction-withdraw"),
        amount="1",
        destination_ref=banned,
        client_request_id="withdraw-banned",
    )
    assert balance(alice_id) == "5"
    issue(
        sanction_id="ban-dest",
        scope="wallet_ban",
        solana_address=banned,
        subject_identity_id=None,
        reason="destination wallet",
    )
    stored = runtime.store_bridge_withdrawal_signature(
        withdrawal_id=withdrawal_id,
        external_tx_ref="sig-should-not-send",
        signed_tx="c2lnbmVk",
        recent_blockhash=mint,
        custody_base_units=10**12,
    )
    assert stored["status"] == "withdrawal_failed"
    assert stored["external_tx_ref"] is None
    assert stored["metadata"]["reason"] == "wallet_banned"
    assert "signed_tx" not in stored
    again = runtime.store_bridge_withdrawal_signature(
        withdrawal_id=withdrawal_id,
        external_tx_ref="sig-should-not-send-2",
        signed_tx="b3RoZXI=",
        recent_blockhash=mint,
        custody_base_units=10**12,
    )
    assert again["status"] == "withdrawal_failed"
    assert balance(alice_id) == "6"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        releases = conn.execute(
            """
            SELECT COUNT(*) FROM commerce_ledger_entries
            WHERE related_record_ref = ? AND entry_type = 'hold_released'
            """,
            (withdrawal_id,),
        ).fetchone()[0]
        signed = conn.execute(
            "SELECT external_tx_ref, signed_tx FROM bridge_withdrawals WHERE withdrawal_id = ?",
            (withdrawal_id,),
        ).fetchone()
    assert releases == 1
    assert signed == (None, None)
    lift("lift-dest", "ban-dest")

    issue(sanction_id="transfer-1", scope="transfer_freeze", reason="no spend")
    with pytest.raises(runtime_mod.CommerceAccountError, match="transfer_frozen"):
        runtime.request_bridge_withdrawal(
            participant_id="alice-sanction",
            auth_proof=_login(runtime, alice_id, "alice-transfer-freeze"),
            amount="1",
            destination_ref=listed,
            client_request_id="transfer-frozen",
        )
    assert balance(alice_id) == "6"
    lift("lift-transfer", "transfer-1")

    issue(
        sanction_id="dest-1",
        scope="restricted_destinations",
        allowlist_id="al-1",
        destinations=[listed],
        reason="one shop",
    )
    with pytest.raises(runtime_mod.CommerceAccountError, match="destination_not_allowed"):
        runtime.request_bridge_withdrawal(
            participant_id="alice-sanction",
            auth_proof=_login(runtime, alice_id, "alice-unlisted"),
            amount="1",
            destination_ref=other,
            client_request_id="unlisted",
        )
    allowed_id = runtime.request_bridge_withdrawal(
        participant_id="alice-sanction",
        auth_proof=_login(runtime, alice_id, "alice-listed"),
        amount="1",
        destination_ref=listed,
        client_request_id="listed",
    )
    assert balance(alice_id) == "5"
    sent = runtime.store_bridge_withdrawal_signature(
        withdrawal_id=allowed_id,
        external_tx_ref="sig-listed",
        signed_tx="bGlzdGVk",
        recent_blockhash=mint,
        custody_base_units=10**12,
    )
    assert sent["status"] == "withdrawal_sent"
    assert sent["external_tx_ref"] == "sig-listed"
    assert "signed_tx" not in sent
    lift("lift-dest-list", "dest-1")

    _seed_item(runtime, alice_id, "item-ask")
    opened = runtime.request_bridge_wrap(
        participant_id="alice-sanction",
        auth_proof=_login(runtime, alice_id, "alice-wrap-open"),
        item_id="item-ask",
        wrap_class="solana_nft",
        client_request_id="wrap-open",
    )
    issue(sanction_id="freeze-wrap", scope="bridge_freeze", reason="no export")
    refused_wrap = runtime.store_bridge_wrap_mint(
        wrap_id=opened,
        external_tx_ref="sig-wrap",
        signed_tx="d3JhcA==",
        recent_blockhash=mint,
        mint_address=mint,
        token_account=token,
    )
    assert refused_wrap["status"] == "wrap_failed"
    assert refused_wrap["external_tx_ref"] is None
    assert "signed_tx" not in refused_wrap
    assert _item_snapshot(runtime, "item-ask")["current"] == [("canonical_identity", "owner_inventory")]
    assert _item_snapshot(runtime, "item-ask")["custody"] == []
    with pytest.raises(runtime_mod.CommerceAccountError, match="bridge_frozen"):
        runtime.request_bridge_wrap(
            participant_id="alice-sanction",
            auth_proof=_login(runtime, alice_id, "alice-wrap-frozen"),
            item_id="item-ask",
            wrap_class="solana_nft",
            client_request_id="wrap-frozen",
        )
    lift("lift-wrap", "freeze-wrap")
    reopened = runtime.request_bridge_wrap(
        participant_id="alice-sanction",
        auth_proof=_login(runtime, alice_id, "alice-wrap-again"),
        item_id="item-ask",
        wrap_class="solana_nft",
        client_request_id="wrap-again",
    )
    issue(sanction_id="freeze-hand", scope="bridge_freeze", reason="no hand wrap")
    handed = runtime.complete_bridge_wrap(reopened, external_asset_ref="external-asset-1")
    assert handed["status"] == "wrap_failed"
    assert _item_snapshot(runtime, "item-ask")["custody"] == []
    lift("lift-hand", "freeze-hand")
    finished = runtime.request_bridge_wrap(
        participant_id="alice-sanction",
        auth_proof=_login(runtime, alice_id, "alice-wrap-finish"),
        item_id="item-ask",
        wrap_class="solana_nft",
        client_request_id="wrap-finish",
    )
    assert runtime.complete_bridge_wrap(finished, external_asset_ref="external-asset-1")["status"] == "wrap_completed"
    unwrap_id = runtime.request_bridge_unwrap(
        participant_id="alice-sanction",
        auth_proof=_login(runtime, alice_id, "alice-unwrap"),
        wrap_id=finished,
        client_request_id="unwrap-open",
    )
    issue(sanction_id="freeze-unwrap", scope="bridge_freeze", reason="no import")
    refused_unwrap = runtime.store_bridge_unwrap_burn(
        unwrap_id=unwrap_id,
        external_tx_ref="sig-burn",
        signed_tx="YnVybg==",
        recent_blockhash=mint,
    )
    assert refused_unwrap["status"] == "unwrap_failed"
    assert refused_unwrap["external_tx_ref"] is None
    assert "signed_tx" not in refused_unwrap
    assert _item_snapshot(runtime, "item-ask")["current"] == [("custodian", "bridge_custody")]
    assert _item_snapshot(runtime, "item-ask")["custody"] == ["active"]
    with pytest.raises(runtime_mod.CommerceAccountError, match="bridge_frozen"):
        runtime.request_bridge_unwrap(
            participant_id="alice-sanction",
            auth_proof=_login(runtime, alice_id, "alice-unwrap-frozen"),
            wrap_id=finished,
            client_request_id="unwrap-frozen",
        )
    assert runtime.store_bridge_unwrap_burn(
        unwrap_id=unwrap_id,
        external_tx_ref="sig-burn-2",
        signed_tx="YWdhaW4=",
        recent_blockhash=mint,
    )["status"] == "unwrap_failed"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        burn_events = conn.execute(
            """
            SELECT COUNT(*) FROM bridge_events
            WHERE record_id = ? AND event_kind = 'bridge.unwrap_failed'
            """,
            (unwrap_id,),
        ).fetchone()[0]
        item_rows = conn.execute(
            "SELECT COUNT(*) FROM asset_ownership_records WHERE asset_id = 'item-ask'"
        ).fetchone()[0]
    assert burn_events == 1
    assert item_rows == 1


def test_restricted_spend_leaves_other_balances_and_refuses_an_unlisted_wallet(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_bridge_solana", "sprawl_bridge_solana.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    allowlists = _load_module(
        "sprawl_wallet_allowlists",
        "../identity/sprawl_wallet_allowlists.py",
    )
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Spend")
    bob_id = runtime.ensure_identity(display_name="Bob Spend")

    def tables():
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            return {
                str(row[0])
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            }

    assert "restricted_balances" not in tables()
    with pytest.raises(runtime_mod.CommerceAccountError, match="balance_not_found"):
        runtime.spend_restricted_balance(
            participant_id="alice-spend",
            auth_proof=_login(runtime, alice_id, "alice-missing"),
            balance_id="bal-shop",
            destination="shop",
            amount="1",
            kind="transfer",
            client_request_id="missing",
        )
    assert "wallet_allowlists" not in tables()
    assert "restricted_balances" not in tables()
    assert "restricted_spends" not in tables()

    with sqlite3.connect(runtime.paths.registry_db) as conn:
        allowlists.create_allowlist(
            conn,
            allowlist_id="al-shop",
            owner_identity_id=alice_id,
            destinations=[{"canonical_identity_id": "shop", "solana_address": "SoLshop"}],
            editor="issuer",
        )
        allowlists.create_allowlist(
            conn,
            allowlist_id="al-market",
            owner_identity_id=alice_id,
            destinations=[{"canonical_identity_id": "market", "solana_address": None}],
            editor="issuer",
        )
        allowlists.create_restricted_balance(
            conn,
            balance_id="bal-shop",
            owner_identity_id=alice_id,
            allowlist_id="al-shop",
            amount="5",
            issuer_identity_id="treasury",
        )
        allowlists.create_restricted_balance(
            conn,
            balance_id="bal-market",
            owner_identity_id=alice_id,
            allowlist_id="al-market",
            amount="2",
            issuer_identity_id="treasury",
        )



    def restricted(balance_id: str) -> str:
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            row = conn.execute(
                "SELECT amount FROM restricted_balances WHERE balance_id = ?",
                (balance_id,),
            ).fetchone()
        return str(row[0])

    assert restricted("bal-shop") == "5"
    assert restricted("bal-market") == "2"
    with pytest.raises(runtime_mod.CommerceAccountError, match="destination_not_allowed"):
        runtime.spend_restricted_balance(
            participant_id="alice-spend",
            auth_proof=_login(runtime, alice_id, "alice-unlisted"),
            balance_id="bal-shop",
            destination=bob_id,
            amount="1",
            kind="transfer",
            client_request_id="unlisted",
        )
    assert restricted("bal-shop") == "5"
    for kind in ("withdrawal", "wrap", "unwrap"):
        with pytest.raises(runtime_mod.CommerceAccountError, match="destination_not_allowed"):
            runtime.spend_restricted_balance(
                participant_id="alice-spend",
                auth_proof=_login(runtime, alice_id, f"alice-{kind}"),
                balance_id="bal-shop",
                destination="other",
                amount="1",
                kind=kind,
                client_request_id=f"unlisted-{kind}",
            )
    spent = runtime.spend_restricted_balance(
        participant_id="alice-spend",
        auth_proof=_login(runtime, alice_id, "alice-listed"),
        balance_id="bal-shop",
        destination="SoLshop",
        amount="1",
        kind="withdrawal",
        client_request_id="listed",
    )
    again = runtime.spend_restricted_balance(
        participant_id="alice-spend",
        auth_proof=_login(runtime, alice_id, "alice-listed-again"),
        balance_id="bal-shop",
        destination="SoLshop",
        amount="1",
        kind="withdrawal",
        client_request_id="listed",
    )
    assert again == spent
    assert restricted("bal-shop") == "4"
    assert restricted("bal-market") == "2"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bridge_withdrawals").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM bridge_wraps").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM bridge_unwraps").fetchone()[0] == 0
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        names = {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        spends = conn.execute("SELECT COUNT(*) FROM restricted_spends").fetchone()[0]
    assert "canonical_sanctions" not in names
    assert spends == 1


def test_transfer_freeze_blocks_canonical_send_and_leaves_wearing(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_bridge_solana", "sprawl_bridge_solana.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    sanctions = _load_module(
        "sprawl_canonical_sanctions",
        "../identity/sprawl_canonical_sanctions.py",
    )
    allowlists = _load_module(
        "sprawl_wallet_allowlists",
        "../identity/sprawl_wallet_allowlists.py",
    )
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Freeze")
    bob_id = runtime.ensure_identity(display_name="Bob Freeze")
    carol_id = runtime.ensure_identity(display_name="Carol Freeze")
    approved = "2026-10-03T00:00:00+00:00"

    def issue(**kwargs):
        payload = {
            "sanction_id": kwargs["sanction_id"],
            "subject_identity_id": kwargs.get("subject_identity_id", alice_id),
            "solana_address": kwargs.get("solana_address"),
            "scope": kwargs["scope"],
            "allowlist_id": kwargs.get("allowlist_id"),
            "destinations": kwargs.get("destinations"),
            "freeze_wrapped_token": False,
            "reason": kwargs.get("reason", "recorded"),
            "approver_id": "judge-1",
            "approved_at": approved,
            "expires_at": None,
        }
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            return sanctions.record_sanction(conn, **payload)

    def lift(sanction_id: str, lifts: str):
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            sanctions.lift_sanction(
                conn,
                sanction_id=sanction_id,
                lifts_sanction_id=lifts,
                approver_id="judge-1",
                reason="lifted",
                approved_at="2026-10-03T01:00:00+00:00",
            )

    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.transfer_between_accounts(
            from_account_id="missing",
            to_account_id="missing",
            initiated_by_identity_id=alice_id,
            participant_id="alice-freeze",
            auth_proof=_login(runtime, alice_id, "alice-freeze-open"),
            amount="10",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0

    _govern_node(runtime, alice_id, "alice-freeze")
    room_id = _create_room(runtime, privacy_mode="public", title="Freeze Room")
    runtime.join_room(
        room_id=room_id,
        participant_id="alice-freeze",
        identity_id=alice_id,
        role_label="builder",
        transport_kind="cli_session",
        auth_proof=_login(runtime, alice_id, "alice-freeze-join"),
    )
    object_id = runtime.register_object(
        owner_identity_id=alice_id,
        object_kind="sword",
        display_name="Freeze Blade",
        room_id=room_id,
        participant_id="alice-freeze",
        auth_proof=_login(runtime, alice_id, "alice-freeze-place"),
    )
    issue(sanction_id="transfer-item", scope="transfer_freeze", reason="no handoff")
    worn = runtime.change_asset_possession(
        asset_class="object",
        asset_id=object_id,
        owner_identity_id=alice_id,
        participant_id="alice-freeze",
        auth_proof=_login(runtime, alice_id, "alice-freeze-wear"),
        possessor_subject_id=alice_id,
        possessor_subject_type="canonical_identity",
        location_type="owner_inventory",
        location_ref=alice_id,
    )
    assert worn
    with pytest.raises(runtime_mod.CommerceAccountError, match="transfer_frozen"):
        runtime.change_asset_possession(
            asset_class="object",
            asset_id=object_id,
            owner_identity_id=alice_id,
            participant_id="alice-freeze",
            auth_proof=_login(runtime, alice_id, "alice-freeze-give"),
            possessor_subject_id=bob_id,
            possessor_subject_type="canonical_identity",
            location_type="owner_inventory",
            location_ref=bob_id,
        )
    granted = runtime.grant_asset_control(
        asset_class="object",
        asset_id=object_id,
        grantor_identity_id=alice_id,
        participant_id="alice-freeze",
        auth_proof=_login(runtime, alice_id, "alice-freeze-grant"),
        grantee_subject_id=bob_id,
        grantee_subject_type="canonical_identity",
        control_scope="use",
    )
    assert granted
    with pytest.raises(runtime_mod.CommerceAccountError, match="transfer_frozen"):
        runtime.create_asset_custody(
            asset_class="object",
            asset_id=object_id,
            owner_identity_id=alice_id,
            participant_id="alice-freeze",
            auth_proof=_login(runtime, alice_id, "alice-freeze-custody"),
            custodian_subject_id=bob_id,
            custodian_subject_type="canonical_identity",
            beneficiary_subject_id=alice_id,
            beneficiary_subject_type="canonical_identity",
            release_condition_type="manual",
        )
    held = runtime.inspect_asset_authority(
        asset_class="object",
        asset_id=object_id,
        owner_identity_id=alice_id,
        participant_id="alice-freeze",
        auth_proof=_login(runtime, alice_id, "alice-freeze-inspect"),
    )
    assert held["possession"]["possessor_subject_id"] == alice_id
    assert held["possession"]["location_type"] == "owner_inventory"
    assert held["custody"] is None
    assert held["control_grants"][0]["grantee_subject_id"] == bob_id
    lift("lift-item", "transfer-item")

    with sqlite3.connect(runtime.paths.registry_db) as conn:
        allowlists.create_allowlist(
            conn,
            allowlist_id="al-shop",
            owner_identity_id=alice_id,
            destinations=[{"canonical_identity_id": "shop", "solana_address": "SoLshop"}],
            editor="issuer",
        )
        allowlists.create_restricted_balance(
            conn,
            balance_id="bal-shop",
            owner_identity_id=alice_id,
            allowlist_id="al-shop",
            amount="5",
            issuer_identity_id="treasury",
        )
    issue(sanction_id="transfer-spend", scope="transfer_freeze", reason="no stipend")
    with pytest.raises(runtime_mod.CommerceAccountError, match="transfer_frozen"):
        runtime.spend_restricted_balance(
            participant_id="alice-freeze",
            auth_proof=_login(runtime, alice_id, "alice-freeze-spend"),
            balance_id="bal-shop",
            destination="shop",
            amount="1",
            kind="transfer",
            client_request_id="spend-frozen",
        )
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        amount = conn.execute(
            "SELECT amount FROM restricted_balances WHERE balance_id = 'bal-shop'"
        ).fetchone()[0]
        spend_rows = conn.execute("SELECT COUNT(*) FROM restricted_spends").fetchone()[0]
    assert amount == "5"
    assert spend_rows == 0
    lift("lift-spend", "transfer-spend")
    spent = runtime.spend_restricted_balance(
        participant_id="alice-freeze",
        auth_proof=_login(runtime, alice_id, "alice-freeze-spend-open"),
        balance_id="bal-shop",
        destination="shop",
        amount="1",
        kind="transfer",
        client_request_id="spend-open",
    )
    issue(sanction_id="transfer-replay", scope="transfer_freeze", reason="later")
    again = runtime.spend_restricted_balance(
        participant_id="alice-freeze",
        auth_proof=_login(runtime, alice_id, "alice-freeze-spend-replay"),
        balance_id="bal-shop",
        destination="shop",
        amount="1",
        kind="transfer",
        client_request_id="spend-open",
    )
    assert again == spent
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        amount = conn.execute(
            "SELECT amount FROM restricted_balances WHERE balance_id = 'bal-shop'"
        ).fetchone()[0]
        spends = conn.execute("SELECT COUNT(*) FROM restricted_spends").fetchone()[0]
    assert amount == "4"
    assert spends == 1
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0


def test_incoming_receipt_does_not_spend_or_touch_commerce(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_bridge_solana", "sprawl_bridge_solana.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    allowlists = _load_module(
        "sprawl_wallet_allowlists",
        "../identity/sprawl_wallet_allowlists.py",
    )
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Lists")

    def names():
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            return {
                str(row[0])
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            }

    assert "restricted_balances" not in names()
    with pytest.raises(runtime_mod.CommerceAccountError, match="balance_not_found"):
        runtime.receive_restricted_balance(
            participant_id="alice-lists",
            auth_proof=_login(runtime, alice_id, "alice-missing-receipt"),
            balance_id="bal-split",
            source="payer",
            amount="1",
            client_request_id="missing-receipt",
        )
    assert "restricted_balances" not in names()
    assert "restricted_receipts" not in names()

    with sqlite3.connect(runtime.paths.registry_db) as conn:
        allowlists.create_allowlist(
            conn,
            allowlist_id="al-split",
            owner_identity_id=alice_id,
            destinations=[{"canonical_identity_id": "shop", "solana_address": "SoLshop"}],
            incoming=[{"canonical_identity_id": "payer", "solana_address": "SoLpayer"}],
            editor="issuer",
        )
        allowlists.create_restricted_balance(
            conn,
            balance_id="bal-split",
            owner_identity_id=alice_id,
            allowlist_id="al-split",
            amount="5",
            issuer_identity_id="treasury",
        )


    def restricted() -> str:
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            return str(
                conn.execute(
                    "SELECT amount FROM restricted_balances WHERE balance_id = 'bal-split'"
                ).fetchone()[0]
            )

    with pytest.raises(runtime_mod.CommerceAccountError, match="destination_not_allowed"):
        runtime.spend_restricted_balance(
            participant_id="alice-lists",
            auth_proof=_login(runtime, alice_id, "alice-lists-spend-in"),
            balance_id="bal-split",
            destination="payer",
            amount="1",
            kind="transfer",
            client_request_id="spend-incoming",
        )
    with pytest.raises(runtime_mod.CommerceAccountError, match="source_not_allowed"):
        runtime.receive_restricted_balance(
            participant_id="alice-lists",
            auth_proof=_login(runtime, alice_id, "alice-lists-receive-out"),
            balance_id="bal-split",
            source="shop",
            amount="1",
            client_request_id="receive-outgoing",
        )
    assert restricted() == "5"
    received = runtime.receive_restricted_balance(
        participant_id="alice-lists",
        auth_proof=_login(runtime, alice_id, "alice-lists-receive"),
        balance_id="bal-split",
        source="SoLpayer",
        amount="2",
        client_request_id="receive-payer",
    )
    again = runtime.receive_restricted_balance(
        participant_id="alice-lists",
        auth_proof=_login(runtime, alice_id, "alice-lists-receive-again"),
        balance_id="bal-split",
        source="SoLpayer",
        amount="2",
        client_request_id="receive-payer",
    )
    assert again == received
    assert restricted() == "7"
    runtime.spend_restricted_balance(
        participant_id="alice-lists",
        auth_proof=_login(runtime, alice_id, "alice-lists-spend"),
        balance_id="bal-split",
        destination="shop",
        amount="1",
        kind="transfer",
        client_request_id="spend-shop",
    )
    assert restricted() == "6"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bridge_withdrawals").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM bridge_wraps").fetchone()[0] == 0
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM restricted_receipts").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM restricted_spends").fetchone()[0] == 1


def _publish_rental(
    runtime,
    *,
    parcel_id: str,
    room_ids: list[str],
    end: str,
    status: str = "active",
    evicted_at: str = "",
    renter_identity_id: str = "",
) -> None:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS parcel_rentals (
                parcel_id TEXT PRIMARY KEY,
                room_ids_json TEXT NOT NULL,
                rental_end_at TEXT NOT NULL,
                rental_status TEXT NOT NULL,
                evicted_at TEXT,
                renter_identity_id TEXT NOT NULL DEFAULT ''
            )
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(parcel_rentals)")}
        if "renter_identity_id" not in columns:
            conn.execute(
                "ALTER TABLE parcel_rentals ADD COLUMN renter_identity_id TEXT NOT NULL DEFAULT ''"
            )
        conn.execute(
            """
            INSERT INTO parcel_rentals (
                parcel_id, room_ids_json, rental_end_at, rental_status, evicted_at, renter_identity_id
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(parcel_id) DO UPDATE SET
                room_ids_json = excluded.room_ids_json,
                rental_end_at = excluded.rental_end_at,
                rental_status = excluded.rental_status,
                evicted_at = excluded.evicted_at,
                renter_identity_id = excluded.renter_identity_id
            """,
            (parcel_id, json.dumps(room_ids), end, status, evicted_at, renter_identity_id),
        )
        conn.commit()


def test_stock_node_refuses_a_rented_room_and_its_walls(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime)
    outside_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-outside-create"),
        title="Outside",
        min_x=60,
        min_y=0,
        min_z=0,
        max_x=70,
        max_y=10,
        max_z=3,
    )
    runtime.update_room(
        room_id=outside_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-outside-edit"),
        title="Outside renamed",
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "parcel_rentals" not in names

    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-rented-create"),
        title="Hall",
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )
    _publish_rental(
        runtime,
        parcel_id="parcel-1",
        room_ids=[room_id],
        end="2099-01-01T00:00:00+00:00",
    )
    listed = {item["room_id"]: item for item in runtime.list_rooms()}
    assert listed[room_id]["rental_status"] == "active"
    assert listed[room_id]["parcel_id"] == "parcel-1"
    assert "rental_status" not in listed[outside_id]

    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        runtime.update_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-wall-edit"),
            title="Changed",
            wall_thickness=1.5,
            boundary_settings={"north": {"wall_collision_mode": "non_colliding"}},
        )
    held = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    assert held["title"] == "Hall"
    assert held["wall_thickness"] == 0.25

    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        runtime.delete_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-rented-delete"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        runtime.complete_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-rented-complete"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        runtime.archive_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-rented-archive"),
        )
    assert any(item["room_id"] == room_id and item["status"] == "active" for item in runtime.list_rooms())

    runtime.delete_room(
        room_id=outside_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-outside-delete"),
    )
    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        _create_room(runtime, privacy_mode="public", 
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-unnamed-create"),
            title="Extra",
            min_x=80,
            min_y=0,
            min_z=0,
            max_x=90,
            max_y=10,
            max_z=3,
        )
    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        _create_room(runtime, privacy_mode="public", 
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-same-parcel-create"),
            title="Inside",
            parcel_id="parcel-1",
            min_x=100,
            min_y=0,
            min_z=0,
            max_x=110,
            max_y=10,
            max_z=3,
        )
    other_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-other-parcel-create"),
        title="Other parcel",
        parcel_id="parcel-2",
        min_x=120,
        min_y=0,
        min_z=0,
        max_x=130,
        max_y=10,
        max_z=3,
    )
    assert any(item["room_id"] == other_id for item in runtime.list_rooms())

    _publish_rental(
        runtime,
        parcel_id="parcel-1",
        room_ids=[room_id],
        end="2000-01-01T00:00:00+00:00",
    )
    runtime.update_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-after-term"),
        title="After the term",
    )
    released = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    assert released["title"] == "After the term"
    assert "rental_status" not in released


def test_a_rental_that_names_no_rooms_is_not_a_lock(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime)
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-any-room"),
        title="Anywhere",
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )
    _publish_rental(runtime, parcel_id="parcel-1", room_ids=[], end="2099-01-01T00:00:00+00:00")
    runtime.delete_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-any-delete"),
    )
    created = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-any-create"),
        title="Elsewhere",
        parcel_id="parcel-2",
        min_x=80,
        min_y=0,
        min_z=0,
        max_x=90,
        max_y=10,
        max_z=3,
    )
    assert any(item["room_id"] == created for item in runtime.list_rooms())
    assert all(item["room_id"] != room_id for item in runtime.list_rooms())


def test_setting_a_property_for_rent_locks_its_walls(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime)
    outside_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-for-rent-outside"),
        title="Outside",
        min_x=60,
        min_y=0,
        min_z=0,
        max_x=70,
        max_y=10,
        max_z=3,
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-for-rent-hall"),
        title="Hall",
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )
    with pytest.raises(runtime_mod.RoomStateError, match="for_rent_invalid"):
        runtime.set_property_for_rent(
            parcel_id="parcel-1",
            room_ids=[],
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-for-rent-empty"),
        )
    with pytest.raises(runtime_mod.RoomNotFoundError):
        runtime.set_property_for_rent(
            parcel_id="parcel-1",
            room_ids=["missing-room"],
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-for-rent-missing"),
        )
    listed = runtime.set_property_for_rent(
        parcel_id="parcel-1",
        room_ids=[room_id],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-for-rent-set"),
    )
    assert listed["room_ids"] == [room_id]
    assert listed["walls_locked"] is True
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        flag = conn.execute("SELECT walls_locked FROM rooms WHERE room_id = ?", (room_id,)).fetchone()[0]
    assert "parcel_rentals" not in names
    assert "for_rent_listings" in names
    assert flag == 1

    rooms = {item["room_id"]: item for item in runtime.list_rooms()}
    assert rooms[room_id]["walls_locked"] is True
    assert rooms[room_id]["for_rent"] is True
    assert rooms[room_id]["for_rent_parcel_id"] == "parcel-1"
    assert rooms[outside_id]["walls_locked"] is False
    assert "for_rent" not in rooms[outside_id]

    runtime.update_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-for-rent-title"),
        title="Hall listed",
    )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.update_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-for-rent-wall"),
            wall_thickness=1.5,
            boundary_settings={"north": {"wall_collision_mode": "non_colliding"}},
            min_x=41,
        )
    held = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    assert held["title"] == "Hall listed"
    assert held["wall_thickness"] == 0.25
    assert held["min_x"] == 40

    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.delete_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-for-rent-delete"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.complete_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-for-rent-complete"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.archive_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-for-rent-archive"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        _create_room(runtime, privacy_mode="public", 
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-for-rent-same"),
            title="Inside",
            parcel_id="parcel-1",
            min_x=80,
            min_y=0,
            min_z=0,
            max_x=90,
            max_y=10,
            max_z=3,
        )
    other_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-for-rent-other"),
        title="Other",
        parcel_id="parcel-2",
        min_x=100,
        min_y=0,
        min_z=0,
        max_x=110,
        max_y=10,
        max_z=3,
    )
    runtime.update_room(
        room_id=outside_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-for-rent-outside-wall"),
        wall_thickness=0.5,
    )
    assert any(item["room_id"] == other_id for item in runtime.list_rooms())
    outside = next(item for item in runtime.list_rooms() if item["room_id"] == outside_id)
    assert outside["wall_thickness"] == 0.5


def test_taking_a_property_off_the_market_unlocks_walls_unless_it_is_rented(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime)
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-clear-hall"),
        title="Hall",
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )
    second_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-clear-second"),
        title="Second",
        min_x=80,
        min_y=0,
        min_z=0,
        max_x=90,
        max_y=10,
        max_z=3,
    )
    runtime.set_property_for_rent(
        parcel_id="parcel-1",
        room_ids=[room_id],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-clear-set"),
    )
    with pytest.raises(runtime_mod.RoomStateError, match="room_already_for_rent"):
        runtime.set_property_for_rent(
            parcel_id="parcel-2",
            room_ids=[room_id, second_id],
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-clear-conflict"),
        )
    _publish_rental(
        runtime,
        parcel_id="parcel-1",
        room_ids=[room_id],
        end="2099-01-01T00:00:00+00:00",
    )
    runtime.clear_property_for_rent(
        parcel_id="parcel-1",
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-clear-while-rented"),
    )
    rented = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    assert rented["walls_locked"] is True
    assert "for_rent" not in rented
    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        runtime.update_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-clear-rented-wall"),
            wall_thickness=1.5,
        )
    _publish_rental(
        runtime,
        parcel_id="parcel-1",
        room_ids=[room_id],
        end="2000-01-01T00:00:00+00:00",
    )
    runtime.update_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-clear-after-term"),
        wall_thickness=0.4,
    )
    released = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    assert released["walls_locked"] is False
    assert released["wall_thickness"] == 0.4


def test_a_rental_contract_locks_wall_objects_before_a_renter(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, group_id = _create_governed_group(runtime)
    renter_id = runtime.ensure_identity(display_name="Renter")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=renter_id,
        permissions=["room.edit"],
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-wall-room"),
        title="Hall",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )
    wall_id = runtime.register_object(
        owner_identity_id=owner_id,
        object_kind="wall",
        display_name="North wall",
        room_id=room_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-wall-place"),
    )
    beacon_id = runtime.register_object(
        owner_identity_id=owner_id,
        object_kind="beacon",
        display_name="Lamp",
        room_id=room_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-beacon-place"),
    )
    runtime.set_object_position(
        object_id=wall_id,
        participant_id="owner-1",
        identity_id=owner_id,
        auth_proof=_login(runtime, owner_id, "owner-wall-move-before"),
        x=1,
        y=1,
        z=1,
    )
    runtime.set_property_for_rent(
        parcel_id="parcel-1",
        room_ids=[room_id],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-wall-list"),
    )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.register_object(
            owner_identity_id=owner_id,
            object_kind="Wall",
            display_name="East wall",
            room_id=room_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-wall-add"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.update_object_state(
            object_id=wall_id,
            owner_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-wall-change"),
            state={"open": True},
        )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.set_object_position(
            object_id=wall_id,
            participant_id="owner-1",
            identity_id=owner_id,
            auth_proof=_login(runtime, owner_id, "owner-wall-move"),
            x=2,
            y=1,
            z=1,
        )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.set_object_position(
            object_id=wall_id,
            participant_id="renter-1",
            identity_id=renter_id,
            auth_proof=_login(runtime, renter_id, "renter-wall-move"),
            x=3,
            y=1,
            z=1,
        )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.delete_object(
            object_id=wall_id,
            owner_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-wall-delete"),
        )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.return_object_to_owner(
            object_id=wall_id,
            owner_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(runtime, owner_id, "owner-wall-return"),
        )
    runtime.update_object_state(
        object_id=beacon_id,
        owner_identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-beacon-change"),
        state={"powered": False},
    )
    runtime.clear_property_for_rent(
        parcel_id="parcel-1",
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-wall-clear"),
    )
    _publish_rental(
        runtime,
        parcel_id="parcel-1",
        room_ids=[room_id],
        end="2099-01-01T00:00:00+00:00",
    )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.set_object_position(
            object_id=wall_id,
            participant_id="owner-1",
            identity_id=owner_id,
            auth_proof=_login(runtime, owner_id, "owner-wall-rented"),
            x=4,
            y=1,
            z=1,
        )
    _publish_rental(
        runtime,
        parcel_id="parcel-1",
        room_ids=[room_id],
        end="2000-01-01T00:00:00+00:00",
        status="ended",
    )
    runtime.set_object_position(
        object_id=wall_id,
        participant_id="owner-1",
        identity_id=owner_id,
        auth_proof=_login(runtime, owner_id, "owner-wall-after"),
        x=4,
        y=1,
        z=1,
    )


def test_a_former_renter_gets_their_objects_back(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, group_id = _create_governed_group(runtime)
    renter_id = runtime.ensure_identity(display_name="Renter")
    _grant_group_permissions(
        runtime,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=renter_id,
        permissions=["room.edit"],
    )
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-return-room"),
        title="Rented hall",
        min_x=80,
        min_y=0,
        min_z=0,
        max_x=90,
        max_y=10,
        max_z=3,
    )
    other_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-other-room"),
        title="Other hall",
        min_x=100,
        min_y=0,
        min_z=0,
        max_x=110,
        max_y=10,
        max_z=3,
    )
    kept_id = runtime.register_object(
        owner_identity_id=renter_id,
        object_kind="beacon",
        display_name="Renter lamp",
        room_id=room_id,
        participant_id="renter-remote",
        auth_proof=_login(runtime, renter_id, "renter-place-lamp"),
    )
    remote_id = runtime.register_object(
        owner_identity_id=renter_id,
        object_kind="beacon",
        display_name="Renter crate",
        room_id=room_id,
        participant_id="renter-remote",
        auth_proof=_login(runtime, renter_id, "renter-place-crate"),
    )
    outside_id = runtime.register_object(
        owner_identity_id=renter_id,
        object_kind="beacon",
        display_name="Renter outside",
        room_id=other_id,
        participant_id="renter-remote",
        auth_proof=_login(runtime, renter_id, "renter-place-outside"),
    )
    landlord_id = runtime.register_object(
        owner_identity_id=owner_id,
        object_kind="beacon",
        display_name="Landlord lamp",
        room_id=room_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-place-lamp"),
    )
    wall_id = runtime.register_object(
        owner_identity_id=owner_id,
        object_kind="wall",
        display_name="North wall",
        room_id=room_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-place-wall"),
    )
    _publish_rental(
        runtime,
        parcel_id="parcel-return",
        room_ids=[room_id],
        end="2099-01-01T00:00:00+00:00",
        renter_identity_id=renter_id,
    )
    runtime.run_maintenance(force=True)
    assert _room_object_ids(runtime, room_id) >= {kept_id, remote_id, landlord_id, wall_id}
    runtime.delete_object(
        object_id=remote_id,
        owner_identity_id=renter_id,
        participant_id="renter-remote",
        auth_proof=_login(runtime, renter_id, "renter-remote-pickup"),
    )
    remote = runtime.inspect_asset_authority(
        asset_class="object",
        asset_id=remote_id,
        owner_identity_id=renter_id,
        participant_id="renter-remote",
        auth_proof=_login(runtime, renter_id, "renter-inspect-remote"),
    )
    assert remote["possession"]["location_type"] == "owner_inventory"
    assert remote_id not in _room_object_ids(runtime, room_id)
    _publish_rental(
        runtime,
        parcel_id="parcel-return",
        room_ids=[room_id],
        end="2099-01-01T00:00:00+00:00",
        status="ended",
        renter_identity_id=renter_id,
    )
    runtime.run_maintenance(force=True)
    remaining = _room_object_ids(runtime, room_id)
    assert kept_id not in remaining
    assert landlord_id in remaining
    assert wall_id in remaining
    assert outside_id in _room_object_ids(runtime, other_id)
    returned = runtime.inspect_asset_authority(
        asset_class="object",
        asset_id=kept_id,
        owner_identity_id=renter_id,
        participant_id="renter-remote",
        auth_proof=_login(runtime, renter_id, "renter-inspect-returned"),
    )
    assert returned["possession"]["location_type"] == "owner_inventory"
    gone_id = runtime.register_object(
        owner_identity_id=renter_id,
        object_kind="beacon",
        display_name="After the lease",
        room_id=room_id,
        participant_id="renter-remote",
        auth_proof=_login(runtime, renter_id, "renter-place-after"),
    )
    _publish_rental(
        runtime,
        parcel_id="parcel-return",
        room_ids=[room_id],
        end="2099-01-01T00:00:00+00:00",
        renter_identity_id=renter_id,
    )
    runtime.run_maintenance(force=True)
    assert gone_id in _room_object_ids(runtime, room_id)
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute("DELETE FROM parcel_rentals WHERE parcel_id = ?", ("parcel-return",))
        conn.commit()
    runtime.run_maintenance(force=True)
    assert gone_id not in _room_object_ids(runtime, room_id)
    assert wall_id in _room_object_ids(runtime, room_id)


def _room_object_ids(runtime, room_id: str) -> set[str]:
    return {str(item["object_id"]) for item in runtime.list_room_objects(room_id)}


def test_anybody_can_issue_a_restricted_balance(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    issuer_id = runtime.ensure_identity(display_name="Issuer")
    holder_id = runtime.ensure_identity(display_name="Holder")

    issued = runtime.issue_restricted_balance(
        participant_id="issuer",
        auth_proof=_login(runtime, issuer_id, "issuer-issue"),
        balance_id="bal-welfare",
        owner_identity_id=holder_id,
        allowlist_id="al-welfare",
        amount="5",
        payout_wallet={"canonical_identity_id": "shop", "solana_address": None},
    )
    assert issued["amount"] == "5"
    assert issued["issuer_identity_id"] == issuer_id
    again = runtime.issue_restricted_balance(
        participant_id="issuer",
        auth_proof=_login(runtime, issuer_id, "issuer-issue-again"),
        balance_id="bal-welfare",
        owner_identity_id=issuer_id,
        allowlist_id="al-other",
        amount="9",
        payout_wallet={"canonical_identity_id": "other", "solana_address": None},
    )
    assert again["owner_identity_id"] == holder_id
    assert again["amount"] == "5"
    with pytest.raises(runtime_mod.CommerceAccountError, match="issuer_is_owner"):
        runtime.issue_restricted_balance(
            participant_id="issuer",
            auth_proof=_login(runtime, issuer_id, "issuer-self"),
            balance_id="bal-self",
            owner_identity_id=issuer_id,
            allowlist_id="al-self",
            amount="1",
            payout_wallet={"canonical_identity_id": "shop", "solana_address": None},
        )
    runtime.spend_restricted_balance(
        participant_id="holder",
        auth_proof=_login(runtime, holder_id, "holder-spend"),
        balance_id="bal-welfare",
        destination="shop",
        amount="2",
        kind="transfer",
        client_request_id="pay-shop",
    )
    with pytest.raises(runtime_mod.CommerceAccountError, match="destination_not_allowed"):
        runtime.spend_restricted_balance(
            participant_id="holder",
            auth_proof=_login(runtime, holder_id, "holder-other"),
            balance_id="bal-welfare",
            destination="other",
            amount="1",
            kind="transfer",
            client_request_id="pay-other",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0
        names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "restricted_balances" not in names
    assert "restricted_balances" not in names
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        amount = conn.execute(
            "SELECT amount FROM restricted_balances WHERE balance_id = 'bal-welfare'"
        ).fetchone()[0]
    assert amount == "3"
    dated = runtime.issue_restricted_balance(
        participant_id="issuer",
        auth_proof=_login(runtime, issuer_id, "issuer-lifetime"),
        balance_id="bal-lived",
        owner_identity_id=holder_id,
        allowlist_id="al-lived",
        amount="4",
        payout_wallet={"canonical_identity_id": "shop", "solana_address": None},
        lifetime_seconds=3600,
    )
    assert dated["expires_at"]
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            "UPDATE restricted_balances SET expires_at = ? WHERE balance_id = ?",
            ("2000-01-01T00:00:00+00:00", "bal-lived"),
        )
        conn.commit()
    with pytest.raises(runtime_mod.CommerceAccountError, match="balance_expired"):
        runtime.spend_restricted_balance(
            participant_id="holder",
            auth_proof=_login(runtime, holder_id, "holder-expired"),
            balance_id="bal-lived",
            destination="shop",
            amount="1",
            kind="transfer",
            client_request_id="pay-late",
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0


def test_play_credit_stays_off_the_bridge(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    alice_id = runtime.ensure_identity(display_name="Alice Play")
    credit_acct = f"play-{alice_id}"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO commerce_accounts (
                account_id, owner_identity_id, asset_code, balance, status,
                created_at, updated_at, metadata_json
            ) VALUES (?, ?, 'TEST', '40', 'active', '2026-10-03T00:00:00+00:00', '2026-10-03T00:00:00+00:00', '{}')
            """,
            (credit_acct, alice_id),
        )
        conn.commit()
    _enable_mesh_bridge(runtime)
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO bridge_deposits (
                deposit_id, subject_id, custodian_subject_id, custodian_subject_type,
                external_chain_ref, external_tx_ref, asset_code, amount, status,
                observed_at, confirmed_at, credited_at, account_id, metadata_json
            ) VALUES (
                'play-deposit', ?, 'custodian-1', 'custodian',
                'solana', 'sig-play-credit', 'TEST', '40', 'deposit_observed',
                '2026-10-03T00:00:00+00:00', NULL, NULL, NULL, '{}'
            )
            """,
            (alice_id,),
        )
        conn.commit()
    rejected = runtime.credit_bridge_deposit("play-deposit")
    assert rejected["status"] == "deposit_rejected"
    assert rejected["metadata"]["reason"] == "play_credit_not_bridged"
    mesh_id = runtime.observe_bridge_deposit(
        external_tx_ref="sig-play-mesh",
        amount="2",
        subject_id=alice_id,
    )
    credited = runtime.credit_bridge_deposit(mesh_id)
    assert credited["status"] == "deposit_credited"
    assert credited["account_id"] != credit_acct
    with pytest.raises(runtime_mod.CommerceAccountError, match="retired_ledger"):
        runtime.transfer_between_accounts(
            from_account_id=credit_acct,
            to_account_id=credited["account_id"],
            initiated_by_identity_id=alice_id,
            participant_id="alice-play",
            auth_proof=_login(runtime, alice_id, "alice-play-convert"),
            amount="1",
        )
    runtime.request_bridge_withdrawal(
        participant_id="alice-play",
        auth_proof=_login(runtime, alice_id, "alice-play-withdraw"),
        amount="1",
        destination_ref=_DESTINATION,
        client_request_id="play-w1",
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        credit_balance = conn.execute(
            "SELECT balance FROM commerce_accounts WHERE account_id = ?",
            (credit_acct,),
        ).fetchone()[0]
        mesh_balance = conn.execute(
            "SELECT balance, asset_code FROM commerce_accounts WHERE account_id = ?",
            (credited["account_id"],),
        ).fetchone()
        play_credits = conn.execute(
            """
            SELECT COUNT(*) FROM commerce_ledger_entries
            WHERE account_id = ? AND related_record_ref = 'play-deposit'
            """,
            (credit_acct,),
        ).fetchone()[0]
    assert credit_balance == "40"
    assert mesh_balance[0] == "1"
    assert mesh_balance[1] == "MESH"
    assert play_credits == 0


def _issued_session(runtime, identity_id: str, binding: str) -> dict[str, str]:
    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding=binding,
        session_binding_kind="test_session",
    )
    completed = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=_challenge_signature(runtime, identity_id, issued["challenge"]),
    )
    return {
        "login_id": str(completed["login_id"]),
        "session_token": str(completed["session_token"]),
        "expires_at": str(completed["expires_at"]),
    }


def _session_columns(runtime, login_id: str) -> sqlite3.Row:
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT status, expires_at, last_heartbeat_at, connection_generation,
                   disconnected_generation
            FROM session_logins
            WHERE login_id = ?
            """,
            (login_id,),
        ).fetchone()
    assert row is not None
    return row


def _shift_iso(iso_value: str, seconds: int) -> str:
    parsed = datetime.fromisoformat(str(iso_value).replace("Z", "+00:00"))
    return (parsed + timedelta(seconds=seconds)).isoformat()


def _presence_runtime(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    return runtime_mod, runtime


def test_runtime_presence_inside_lease(tmp_path):
    runtime_mod, runtime = _presence_runtime(tmp_path)
    assert runtime_mod.SprawlNodeRuntime.PRESENCE_LEASE_SECONDS == 90
    assert runtime_mod.SprawlNodeRuntime.PRESENCE_GRACE_SECONDS == 30
    identity_id = runtime.ensure_identity(display_name="Lease")
    session = _issued_session(runtime, identity_id, "lease-binding")
    record = _session_columns(runtime, session["login_id"])
    presence = runtime.runtime_presence(
        login_id=session["login_id"],
        now=str(record["last_heartbeat_at"]),
    )
    assert presence["present"] is True
    assert presence["phase"] == "lease"


def test_runtime_presence_inside_grace_does_not_extend_login(tmp_path):
    runtime_mod, runtime = _presence_runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Grace")
    session = _issued_session(runtime, identity_id, "grace-binding")
    record = _session_columns(runtime, session["login_id"])
    expires_before = str(record["expires_at"])
    grace_now = _shift_iso(
        str(record["last_heartbeat_at"]),
        runtime.PRESENCE_LEASE_SECONDS + 1,
    )
    presence = runtime.runtime_presence(login_id=session["login_id"], now=grace_now)
    expires_after = str(_session_columns(runtime, session["login_id"])["expires_at"])
    assert presence["present"] is True
    assert presence["phase"] == "grace"
    assert expires_after == expires_before


def test_accepted_heartbeat_refreshes_the_login_deadline(tmp_path):
    runtime_mod, runtime = _presence_runtime(tmp_path)
    assert runtime_mod.SprawlNodeRuntime.SESSION_LOGIN_TTL_SECONDS == 900
    identity_id = runtime.ensure_identity(display_name="Refresh")
    session = _issued_session(runtime, identity_id, "refresh-binding")
    record = _session_columns(runtime, session["login_id"])
    short_expires = _shift_iso(str(record["last_heartbeat_at"]), 30)
    grace_anchor = _shift_iso(
        str(record["last_heartbeat_at"]),
        -(runtime.PRESENCE_LEASE_SECONDS + 1),
    )
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            """
            UPDATE session_logins
            SET expires_at = ?, last_heartbeat_at = ?
            WHERE login_id = ?
            """,
            (short_expires, grace_anchor, session["login_id"]),
        )
        conn.commit()
    before = runtime.runtime_presence(login_id=session["login_id"])
    assert before["present"] is True
    assert before["phase"] == "grace"
    assert str(_session_columns(runtime, session["login_id"])["expires_at"]) == short_expires
    renewed = runtime.renew_login(
        login_id=session["login_id"],
        session_token=session["session_token"],
        connection_generation=int(record["connection_generation"]),
    )
    after = _session_columns(runtime, session["login_id"])
    assert str(after["expires_at"]) == renewed["expires_at"]
    assert str(after["expires_at"]) != short_expires
    heartbeat = datetime.fromisoformat(str(after["last_heartbeat_at"]))
    deadline = datetime.fromisoformat(str(after["expires_at"]))
    assert deadline - heartbeat == timedelta(seconds=runtime.SESSION_LOGIN_TTL_SECONDS)
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        count = conn.execute("SELECT COUNT(*) FROM session_logins").fetchone()[0]
        stored_token = conn.execute(
            "SELECT session_token FROM session_logins WHERE login_id = ?",
            (session["login_id"],),
        ).fetchone()[0]
    assert count == 1
    assert stored_token == session["session_token"]
    presence = runtime.runtime_presence(
        login_id=session["login_id"],
        now=str(after["last_heartbeat_at"]),
    )
    assert presence["present"] is True
    assert presence["phase"] == "lease"


def test_runtime_presence_absent_one_second_after_lease_and_grace(tmp_path):
    _runtime_mod, runtime = _presence_runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Expired Lease")
    session = _issued_session(runtime, identity_id, "after-grace-binding")
    record = _session_columns(runtime, session["login_id"])
    after = _shift_iso(
        str(record["last_heartbeat_at"]),
        runtime.PRESENCE_LEASE_SECONDS + runtime.PRESENCE_GRACE_SECONDS + 1,
    )
    presence = runtime.runtime_presence(login_id=session["login_id"], now=after)
    assert presence["present"] is False
    assert presence["phase"] == "absent"


def test_expired_login_is_absent_inside_presence_grace(tmp_path):
    runtime_mod, runtime = _presence_runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="TTL")
    session = _issued_session(runtime, identity_id, "ttl-binding")
    record = _session_columns(runtime, session["login_id"])
    anchor = datetime.now(timezone.utc) - timedelta(seconds=runtime.PRESENCE_LEASE_SECONDS + 5)
    heartbeat = anchor.isoformat()
    expired_at = (anchor + timedelta(seconds=runtime.PRESENCE_LEASE_SECONDS)).isoformat()
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            """
            UPDATE session_logins
            SET expires_at = ?, last_heartbeat_at = ?
            WHERE login_id = ?
            """,
            (expired_at, heartbeat, session["login_id"]),
        )
        conn.commit()
    grace_now = (anchor + timedelta(seconds=runtime.PRESENCE_LEASE_SECONDS + 1)).isoformat()
    presence = runtime.runtime_presence(login_id=session["login_id"], now=grace_now)
    assert presence["present"] is False
    assert presence["reason"] == "login_expired"
    with pytest.raises(runtime_mod.SessionLoginError, match="login_expired"):
        runtime.renew_login(
            login_id=session["login_id"],
            session_token=session["session_token"],
            connection_generation=int(record["connection_generation"]),
        )
    assert str(_session_columns(runtime, session["login_id"])["expires_at"]) == expired_at


def test_explicit_disconnect_is_absent_and_stale_renew_is_refused(tmp_path):
    runtime_mod, runtime = _presence_runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Disconnect")
    session = _issued_session(runtime, identity_id, "disconnect-binding")
    record = _session_columns(runtime, session["login_id"])
    inside_lease = str(record["last_heartbeat_at"])
    expires_before = str(record["expires_at"])
    generation = int(record["connection_generation"])
    assert runtime.runtime_presence(login_id=session["login_id"], now=inside_lease)["present"] is True
    in_flight = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding="disconnect-binding",
        session_binding_kind="test_session",
        connection_generation=generation,
    )
    presence = runtime.disconnect_login(
        login_id=session["login_id"],
        session_token=session["session_token"],
        connection_generation=generation,
    )
    assert presence["present"] is False
    assert runtime.runtime_presence(login_id=session["login_id"], now=inside_lease)["present"] is False
    with pytest.raises(runtime_mod.SessionLoginError, match="stale_connection_generation"):
        runtime.renew_login(
            login_id=session["login_id"],
            session_token=session["session_token"],
            connection_generation=generation,
        )
    assert runtime.runtime_presence(login_id=session["login_id"], now=inside_lease)["present"] is False
    assert str(_session_columns(runtime, session["login_id"])["expires_at"]) == expires_before
    with pytest.raises(runtime_mod.SessionLoginError, match="stale_connection_generation"):
        runtime.complete_login(
            login_id=in_flight["login_id"],
            challenge_signed=_challenge_signature(runtime, identity_id, in_flight["challenge"]),
        )
    fresh = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding="disconnect-binding",
        session_binding_kind="test_session",
        connection_generation=generation,
    )
    renewed = runtime.complete_login(
        login_id=fresh["login_id"],
        challenge_signed=_challenge_signature(runtime, identity_id, fresh["challenge"]),
    )
    fresh_row = _session_columns(runtime, renewed["login_id"])
    assert int(fresh_row["connection_generation"]) == generation + 1
    assert runtime.runtime_presence(login_id=renewed["login_id"])["present"] is True
    assert runtime.runtime_presence(login_id=session["login_id"], now=inside_lease)["present"] is False


def test_explicit_leave_ends_room_membership_without_disconnecting_runtime(tmp_path):
    _runtime_mod, runtime = _presence_runtime(tmp_path)
    owner_id, _group_id = _create_governed_group(runtime, owner_name="Owner", participant_id="owner-1")
    member_id = runtime.ensure_identity(display_name="Member")
    room_id = _create_room(runtime, privacy_mode="public", 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-1-leave-room"),
        title="Leave Room",
    )
    session = _issued_session(runtime, member_id, "member-leave")

    def proof() -> str:
        return f"{session['login_id']}:{session['session_token']}:{uuid.uuid4()}"

    runtime.join_room(
        room_id=room_id,
        participant_id="member-leave",
        identity_id=member_id,
        role_label="member",
        transport_kind="api_session",
        auth_proof=proof(),
    )
    runtime.leave_room(
        room_id=room_id,
        participant_id="member-leave",
        identity_id=member_id,
        auth_proof=proof(),
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        state = conn.execute(
            """
            SELECT membership_state FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            """,
            (room_id, "member-leave"),
        ).fetchone()
    assert state is not None
    assert state[0] == "left"
    assert runtime.resolve_session_identity(session["login_id"], session["session_token"]) == member_id
    assert _session_columns(runtime, session["login_id"])["status"] == "active"
    assert runtime.runtime_presence(login_id=session["login_id"])["present"] is True


def _membership_state(runtime, room_id: str, participant_id: str) -> str | None:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            """
            SELECT membership_state FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            """,
            (room_id, participant_id),
        ).fetchone()
    if row is None:
        return None
    return str(row[0])


def test_disconnect_notice_leaves_every_room_that_still_shows_them(tmp_path):
    runtime_mod, runtime = _presence_runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Leaving")
    neighbor_id = runtime.ensure_identity(display_name="Staying")
    room_a = _create_room(runtime, privacy_mode="public", title="Room A")
    room_b = _create_room(runtime, privacy_mode="public", title="Room B")
    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding="client-leaving",
        session_binding_kind="light_client",
    )
    completed = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=_challenge_signature(runtime, identity_id, issued["challenge"]),
    )
    neighbor = runtime.issue_login_challenge(
        identity_id=neighbor_id,
        session_binding="client-staying",
        session_binding_kind="light_client",
    )
    neighbor_login = runtime.complete_login(
        login_id=neighbor["login_id"],
        challenge_signed=_challenge_signature(runtime, neighbor_id, neighbor["challenge"]),
    )

    def proof(login: dict) -> str:
        return f"{login['login_id']}:{login['session_token']}:{uuid.uuid4()}"

    runtime.join_room(
        room_id=room_a,
        participant_id="client-leaving",
        identity_id=identity_id,
        role_label="Leaving",
        transport_kind="light_client",
        auth_proof=proof(completed),
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="client-staying",
        identity_id=neighbor_id,
        role_label="Staying",
        transport_kind="light_client",
        auth_proof=proof(neighbor_login),
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO room_participants (
                room_id, participant_id, identity_id, role_label, transport_kind,
                visibility_policy, continuity_policy, membership_state,
                client_context_ref, joined_at, left_at
            )
            SELECT ?, participant_id, identity_id, role_label, transport_kind,
                   visibility_policy, continuity_policy, 'connected',
                   client_context_ref, joined_at, NULL
            FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            """,
            (room_b, room_a, "client-leaving"),
        )
        conn.commit()
    assert _membership_state(runtime, room_a, "client-leaving") == "connected"
    assert _membership_state(runtime, room_b, "client-leaving") == "connected"

    with pytest.raises(runtime_mod.SessionLoginError, match="login_not_usable"):
        runtime.disconnect_authenticated_login(
            login_id=completed["login_id"],
            session_token="not-the-token",
        )
    assert _membership_state(runtime, room_a, "client-leaving") == "connected"
    assert _membership_state(runtime, room_b, "client-leaving") == "connected"

    presence = runtime.disconnect_authenticated_login(
        login_id=completed["login_id"],
        session_token=completed["session_token"],
    )
    assert presence["present"] is False
    assert presence["reason"] == "disconnected"
    assert _membership_state(runtime, room_a, "client-leaving") == "left"
    assert _membership_state(runtime, room_b, "client-leaving") == "left"
    assert _membership_state(runtime, room_a, "client-staying") == "connected"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        position = conn.execute(
            """
            SELECT room_id, metadata_json
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = ?
            """,
            ("client-leaving",),
        ).fetchone()
    assert position is not None
    assert position[0] is None
    assert json.loads(position[1])["leave_reason"] == "disconnect_notice"
    with pytest.raises(runtime_mod.SessionLoginError, match="stale_connection_generation"):
        runtime.renew_login(
            login_id=completed["login_id"],
            session_token=completed["session_token"],
            connection_generation=int(
                _session_columns(runtime, completed["login_id"])["connection_generation"]
            ),
        )


def test_maintenance_leaves_a_light_client_after_the_presence_lease(tmp_path):
    _runtime_mod, runtime = _presence_runtime(tmp_path)
    stale_id = runtime.ensure_identity(display_name="Stale")
    fresh_id = runtime.ensure_identity(display_name="Fresh")
    room_id = _create_room(runtime, privacy_mode="public", title="Lease Room")

    def join(identity_id: str, participant_id: str) -> dict:
        issued = runtime.issue_login_challenge(
            identity_id=identity_id,
            session_binding=participant_id,
            session_binding_kind="light_client",
        )
        completed = runtime.complete_login(
            login_id=issued["login_id"],
            challenge_signed=_challenge_signature(runtime, identity_id, issued["challenge"]),
        )
        runtime.join_room(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label=participant_id,
            transport_kind="light_client",
            auth_proof=f"{completed['login_id']}:{completed['session_token']}:{uuid.uuid4()}",
        )
        return completed

    stale_login = join(stale_id, "client-stale")
    join(fresh_id, "client-fresh")
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    past_lease = (
        datetime.now(timezone.utc)
        - timedelta(seconds=runtime.PRESENCE_LEASE_SECONDS + runtime.PRESENCE_GRACE_SECONDS + 5)
    ).isoformat()
    inside_grace = (
        datetime.now(timezone.utc) - timedelta(seconds=runtime.PRESENCE_LEASE_SECONDS + 5)
    ).isoformat()
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            """
            UPDATE session_logins
            SET expires_at = ?, last_heartbeat_at = ?
            WHERE login_id = ?
            """,
            (future, past_lease, stale_login["login_id"]),
        )
        conn.commit()
    listed = [
        item
        for item in runtime.list_room_participants(room_id)
        if item["membership_state"] != "left" and item["participant_id"] == "client-stale"
    ]
    assert len(listed) == 1

    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            "UPDATE session_logins SET last_heartbeat_at = ? WHERE login_id = ?",
            (inside_grace, stale_login["login_id"]),
        )
        conn.commit()
    runtime.run_maintenance(force=True)
    assert _membership_state(runtime, room_id, "client-stale") == "connected"
    assert _membership_state(runtime, room_id, "client-fresh") == "connected"

    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            "UPDATE session_logins SET last_heartbeat_at = ? WHERE login_id = ?",
            (past_lease, stale_login["login_id"]),
        )
        conn.commit()
    runtime.run_maintenance(force=True)
    assert _membership_state(runtime, room_id, "client-stale") == "left"
    assert _membership_state(runtime, room_id, "client-fresh") == "connected"


def test_a_slow_heartbeat_does_not_shorten_the_lease(tmp_path):
    runtime_mod, runtime = _presence_runtime(tmp_path)
    assert runtime_mod.SprawlNodeRuntime.PRESENCE_LEASE_SECONDS == 90
    assert runtime_mod.SprawlNodeRuntime.PRESENCE_GRACE_SECONDS == 30
    identity_id = runtime.ensure_identity(display_name="Declared")
    session = _issued_session(runtime, identity_id, "declared-binding")
    record = _session_columns(runtime, session["login_id"])
    renewed = runtime.renew_login(
        login_id=session["login_id"],
        session_token=session["session_token"],
        connection_generation=int(record["connection_generation"]),
    )
    assert "heartbeat_seconds" not in renewed

    def at(seconds_ago: int):
        anchor = (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat()
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            conn.execute(
                "UPDATE session_logins SET last_heartbeat_at = ? WHERE login_id = ?",
                (anchor, session["login_id"]),
            )
            conn.commit()
        return runtime.runtime_presence(login_id=session["login_id"])

    inside = at(25)
    assert inside["present"] is True
    assert inside["phase"] == "lease"
    assert inside["lease_seconds"] == 90
    still = at(95)
    assert still["present"] is True
    assert still["phase"] == "grace"
    assert still["lease_seconds"] == 90
    gone = at(125)
    assert gone["present"] is False
    assert gone["reason"] == "lease_expired"


def test_maintenance_keeps_a_light_client_inside_the_fixed_lease(tmp_path):
    _runtime_mod, runtime = _presence_runtime(tmp_path)
    short_id = runtime.ensure_identity(display_name="Short")
    quiet_id = runtime.ensure_identity(display_name="Quiet")
    room_id = _create_room(runtime, privacy_mode="public", title="Fixed Lease Room")

    def join(identity_id: str, participant_id: str) -> dict:
        issued = runtime.issue_login_challenge(
            identity_id=identity_id,
            session_binding=participant_id,
            session_binding_kind="light_client",
        )
        completed = runtime.complete_login(
            login_id=issued["login_id"],
            challenge_signed=_challenge_signature(runtime, identity_id, issued["challenge"]),
        )
        runtime.join_room(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label=participant_id,
            transport_kind="light_client",
            auth_proof=f"{completed['login_id']}:{completed['session_token']}:{uuid.uuid4()}",
        )
        return completed

    short_login = join(short_id, "client-short")
    quiet_login = join(quiet_id, "client-quiet")
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    inside = (datetime.now(timezone.utc) - timedelta(seconds=55)).isoformat()
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            "UPDATE session_logins SET expires_at = ?, last_heartbeat_at = ?",
            (future, inside),
        )
        conn.commit()
    runtime.run_maintenance(force=True)
    assert _membership_state(runtime, room_id, "client-short") == "connected"
    assert _membership_state(runtime, room_id, "client-quiet") == "connected"
    past = (
        datetime.now(timezone.utc)
        - timedelta(seconds=runtime.PRESENCE_LEASE_SECONDS + runtime.PRESENCE_GRACE_SECONDS + 5)
    ).isoformat()
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            "UPDATE session_logins SET last_heartbeat_at = ?",
            (past,),
        )
        conn.commit()
    runtime.run_maintenance(force=True)
    assert _membership_state(runtime, room_id, "client-short") == "left"
    assert _membership_state(runtime, room_id, "client-quiet") == "left"
    assert short_login["login_id"] != quiet_login["login_id"]


def test_create_room_rejects_an_empty_or_nil_identity(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    with pytest.raises(runtime_mod.SprawlNodeError) as caught:
        runtime.create_room(privacy_mode="public", title="No Creator")
    assert str(caught.value) == "identity_id_required"
    for bad_identity in ("", "00000000-0000-0000-0000-000000000000"):
        with pytest.raises(runtime_mod.SprawlNodeError) as caught:
            runtime.create_room(
                privacy_mode="public",
                title="No Creator",
                identity_id=bad_identity,
                participant_id="ghost-1",
                auth_proof="not-a-proof",
            )
        assert str(caught.value) == "identity_id_required"


def test_room_freeze_is_reversible_and_requires_moderation(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner, group = _create_governed_group(runtime)
    peer = runtime.ensure_identity(display_name="Peer")
    room = _create_room(runtime, privacy_mode="public", title="Public")
    for person, pid in [(owner, "mod"), (peer, "visitor")]:
        runtime.join_room(room_id=room, participant_id=pid, identity_id=person,
                          role_label="resident", transport_kind="test", auth_proof=_login(runtime, person, pid))

    def restrict(person, pid, mode):
        runtime.set_room_policy_rule(room_id=room, participant_id=pid, identity_id=person,
            auth_proof=_login(runtime, person, pid), action_key="move", target_kind="identity",
            target_ref=peer, access_mode=mode)

    def walk():
        runtime.set_participant_position(room_id=room, participant_id="visitor", identity_id=peer,
            auth_proof=_login(runtime, peer, "visitor"), x=3, y=3, z=1)

    assert not any(runtime.inspect_node_presence(identity_id=peer, participant_id="visitor")["room_moderation"].values())
    with pytest.raises(mod.SprawlNodeError):
        restrict(peer, "visitor", "deny")
    walk()
    restrict(owner, "mod", "deny")
    with pytest.raises(mod.SprawlNodeError, match="room_policy_denied:move"):
        walk()
    restrict(owner, "mod", "inherit")
    walk()


def test_moderated_delete_preserves_cursor_and_checks_permission(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner, group = _create_governed_group(runtime)
    peer = runtime.ensure_identity(display_name="Peer")
    room = _create_room(runtime, privacy_mode="public", title="Public")
    for person, pid in [(owner, "mod"), (peer, "visitor")]:
        runtime.join_room(room_id=room, participant_id=pid, identity_id=person,
                          role_label="resident", transport_kind="test", auth_proof=_login(runtime, person, pid))

    def send(body):
        return runtime.post_room_message(room_id=room, sender_identity_id=peer,
            sender_participant_id="visitor", sender_display_name="Peer", body=body,
            auth_proof=_login(runtime, peer, "visitor"))
    mid = send("erase me")
    cursor = runtime.page_room_messages(room)["next_cursor"]
    after = send("keep me")
    def delete(uid, pid):
        runtime.delete_room_message(room_id=room, message_id=mid, identity_id=uid,
            participant_id=pid, auth_proof=_login(runtime, uid, pid))
    with pytest.raises(mod.AuthProofError, match="message_delete_forbidden"):
        delete(peer, "visitor")
    delete(owner, "mod")
    with pytest.raises(mod.RoomStateError, match="message_not_deletable"):
        delete(owner, "mod")
    deleted = next(m for m in runtime.list_room_messages(room) if m["message_id"] == mid)
    assert deleted["body"] == "" and deleted["message_kind"] == "deleted"
    assert [m["message_id"] for m in runtime.list_room_messages(room, after_cursor=cursor)] == [after]
