from __future__ import annotations

import importlib.util
from pathlib import Path
import sqlite3
import sys
import uuid

import pytest

from test_sprawl_node_runtime import _create_room  # noqa: E402
from fastapi import HTTPException


REPO_ROOT = Path(__file__).resolve().parents[1]
OWNER_ID = "00000000-0000-0000-0000-0000000000c1"


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / "src" / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_config(tmp_path: Path, *, owner_id: str = OWNER_ID) -> Path:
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
                "",
                "[registry]",
                'mode = "local_only"',
                'canonical_registry_url = "http://127.0.0.1:9002"',
                f'owner_identity_id = "{owner_id}"',
                "",
            ]
        )
        + "\n",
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


def _join(runtime, *, room_id: str, identity_id: str, participant_id: str) -> None:
    runtime.join_room(
        room_id=room_id,
        participant_id=participant_id,
        identity_id=identity_id,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, identity_id, f"{participant_id}-join-{room_id[:8]}"),
    )


def _runtime(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    runtime.ensure_identity(identity_id=OWNER_ID, display_name="Node Owner")
    return runtime_mod, runtime


def test_legacy_room_artifact_and_its_lock_survive_the_scope_migration(tmp_path: Path):
    bootstrap = _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    db_path = tmp_path / "runtime.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE rooms (room_id TEXT PRIMARY KEY)")
        conn.execute("INSERT INTO rooms (room_id) VALUES ('room-1')")
        conn.execute("CREATE TABLE identities (identity_id TEXT PRIMARY KEY)")
        conn.execute("INSERT INTO identities (identity_id) VALUES ('ident-1')")
        conn.execute(
            """
            CREATE TABLE artifacts (
                artifact_id TEXT PRIMARY KEY,
                room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
                artifact_kind TEXT NOT NULL,
                title TEXT NOT NULL,
                path TEXT,
                content_hash TEXT,
                created_by_identity_id TEXT NOT NULL REFERENCES identities(identity_id) ON DELETE RESTRICT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO artifacts (
                artifact_id, room_id, artifact_kind, title, path, content_hash,
                created_by_identity_id, created_at, updated_at, metadata_json
            ) VALUES ('art-1', 'room-1', 'document', 'Old Spec', NULL, NULL, 'ident-1',
                      '2026-03-11T00:00:00+00:00', '2026-03-11T00:00:00+00:00', '{}')
            """
        )
        conn.execute(
            """
            CREATE TABLE artifact_locks (
                artifact_id TEXT PRIMARY KEY REFERENCES artifacts(artifact_id) ON DELETE CASCADE,
                locked_by_identity_id TEXT NOT NULL,
                locked_by_participant_id TEXT NOT NULL,
                locked_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO artifact_locks (
                artifact_id, locked_by_identity_id, locked_by_participant_id, locked_at, expires_at
            ) VALUES ('art-1', 'ident-1', 'part-1', '2026-03-11T00:00:00+00:00', '2026-03-11T01:00:00+00:00')
            """
        )
        conn.commit()

    bootstrap.initialize_sqlite(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        row = conn.execute(
            "SELECT scope, room_id, parcel_id, title FROM artifacts WHERE artifact_id = 'art-1'"
        ).fetchone()
        lock_sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'artifact_locks'"
        ).fetchone()[0]
        lock = conn.execute("SELECT artifact_id FROM artifact_locks").fetchone()
        broken = conn.execute("PRAGMA foreign_key_check").fetchall()
        fks = conn.execute("PRAGMA foreign_key_list(artifacts)").fetchall()
    assert row == ("room", "room-1", "", "Old Spec")
    assert 'REFERENCES "artifacts_legacy"' not in lock_sql
    assert "REFERENCES artifacts(artifact_id)" in lock_sql
    assert lock == ("art-1",)
    assert broken == []
    assert not any(str(item[2]) == "identities" for item in fks)


def test_node_rules_and_a_parcel_schedule_stay_in_their_own_scope(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    reader_id = runtime.ensure_identity(display_name="Reader")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    room_id = _create_room(runtime, title="Studio")
    _join(runtime, room_id=room_id, identity_id=OWNER_ID, participant_id="owner-1")
    _join(runtime, room_id=room_id, identity_id=reader_id, participant_id="reader-1")

    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:create"):
        runtime.register_artifact(
            scope="node",
            created_by_identity_id=reader_id,
            participant_id="reader-1",
            auth_proof=_login(runtime, reader_id, "reader-node-closed"),
            artifact_kind="document",
            title="Stolen Rules",
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_not_found"):
        runtime.register_artifact(
            scope="parcel",
            parcel_id="club",
            created_by_identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-missing-parcel"),
            artifact_kind="document",
            title="Nowhere",
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_scope_mismatch"):
        runtime.register_artifact(
            scope="node",
            room_id=room_id,
            created_by_identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-mixed-node"),
            artifact_kind="document",
            title="Mixed",
        )

    rules_id = runtime.register_artifact(
        scope="node",
        created_by_identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-rules"),
        artifact_kind="document",
        title="Node Rules",
        relative_path="rules.md",
    )
    club = runtime.register_parcel(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-club"),
        title="Club",
        parcel_id="club",
    )
    other = runtime.register_parcel(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-yard"),
        title="Yard",
        parcel_id="yard",
    )
    schedule_id = runtime.register_artifact(
        scope="parcel",
        parcel_id=club["parcel_id"],
        created_by_identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-schedule"),
        artifact_kind="document",
        title="DJ Schedule",
    )
    room_doc = runtime.register_artifact(
        room_id=room_id,
        created_by_identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-room-doc"),
        artifact_kind="document",
        title="Room Note",
    )

    rules = runtime.read_artifact(
        artifact_id=rules_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-read-rules"),
    )
    schedule = runtime.read_artifact(
        artifact_id=schedule_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-read-schedule"),
    )
    assert rules["scope"] == "node"
    assert rules["room_id"] is None
    assert rules["parcel_id"] is None
    assert schedule["scope"] == "parcel"
    assert schedule["parcel_id"] == "club"
    assert schedule["room_id"] is None
    assert (runtime.paths.sprawl_home / "artifacts" / "node").is_dir()
    assert (runtime.paths.sprawl_home / "artifacts" / "parcels" / "club").is_dir()

    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-read-rules"),
        action="read",
        subject_kind="identity",
        subject_id=reader_id,
        artifact_id=rules_id,
    )
    node_items = runtime.list_node_artifacts(
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-list-node"),
    )
    parcel_items = runtime.list_parcel_artifacts(
        parcel_id="club",
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-list-club"),
    )
    yard_items = runtime.list_parcel_artifacts(
        parcel_id="yard",
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-list-yard"),
    )
    room_items = runtime.list_room_artifacts(
        room_id=room_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-list-room"),
    )
    assert [item["title"] for item in node_items] == ["Node Rules"]
    assert parcel_items == []
    assert [item["title"] for item in yard_items] == []
    assert [item["title"] for item in room_items] == ["Room Note"]
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:read"):
        runtime.read_artifact(
            artifact_id=schedule_id,
            identity_id=reader_id,
            participant_id="reader-1",
            auth_proof=_login(runtime, reader_id, "reader-read-schedule"),
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:read"):
        runtime.read_artifact(
            artifact_id=rules_id,
            identity_id=stranger_id,
            participant_id="stranger-1",
            auth_proof=_login(runtime, stranger_id, "stranger-read-rules"),
        )

    runtime.update_artifact(
        artifact_id=schedule_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-copyable"),
        copyable=True,
    )
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-copy"),
        action="copy",
        subject_kind="identity",
        subject_id=reader_id,
        artifact_id=schedule_id,
    )
    copied = runtime.copy_artifact(
        artifact_id=schedule_id,
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-copy-schedule"),
    )
    assert copied["copied"] is True
    assert copied["source_artifact_id"] == schedule_id
    assert copied["parcel_id"] == "club"
    held = runtime.list_owner_inventory(
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-inventory-copy"),
    )
    assert [item["metadata"]["intake_reason"] for item in held] == ["taken_copy"]
    assert held[0]["metadata"]["artifact_id"] != schedule_id
    club_after_copy = runtime.list_parcel_artifacts(
        parcel_id="club",
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-list-club-copy"),
    )
    assert club_after_copy == []
    owner_club = runtime.list_parcel_artifacts(
        parcel_id="club",
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-list-club-after-copy"),
    )
    assert [item["artifact_id"] for item in owner_club] == [schedule_id]
    assert other["title"] == "Yard"
    assert room_doc

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM rooms WHERE room_id = ?", (room_id,))
        conn.commit()
        remaining = {
            row[0]
            for row in conn.execute("SELECT title FROM artifacts").fetchall()
        }
    assert "Room Note" not in remaining
    assert remaining == {"Node Rules", "DJ Schedule"}


def test_a_create_grant_can_file_node_and_parcel_documents(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    member_id = runtime.ensure_identity(display_name="Member")
    runtime.register_parcel(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-parcel"),
        title="Club",
        parcel_id="club",
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:grant"):
        runtime.register_parcel(
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-parcel"),
            title="Side Lot",
            parcel_id="side-lot",
        )
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-create"),
        action="create",
        subject_kind="identity",
        subject_id=member_id,
    )
    rules_id = runtime.register_artifact(
        scope="node",
        created_by_identity_id=member_id,
        participant_id="member-1",
        auth_proof=_login(runtime, member_id, "member-rules"),
        artifact_kind="document",
        title="House Rules",
    )
    schedule_id = runtime.register_artifact(
        scope="parcel",
        parcel_id="club",
        created_by_identity_id=member_id,
        participant_id="member-1",
        auth_proof=_login(runtime, member_id, "member-schedule"),
        artifact_kind="document",
        title="Friday",
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:read"):
        runtime.read_artifact(
            artifact_id=rules_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-read-own-rules"),
        )
    assert schedule_id
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        stored = conn.execute(
            "SELECT scope, parcel_id FROM artifacts WHERE artifact_id = ?",
            (schedule_id,),
        ).fetchone()
    assert stored == ("parcel", "club")


def test_node_and_parcel_routes_use_the_same_permission(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    runtime = app.state.runtime
    runtime.ensure_identity(identity_id=OWNER_ID, display_name="Node Owner")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    routes = {
        route.path: route.endpoint
        for route in app.routes
        if getattr(route, "path", None)
    }
    parcel = routes["/parcels"](
        api_mod.RegisterParcelRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-parcel"),
            title="Club",
            parcel_id="club",
        )
    )
    assert parcel["parcel"]["parcel_id"] == "club"
    created = routes["/artifacts/node"](
        api_mod.RegisterScopedArtifactRequest(
            created_by_identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-rules"),
            artifact_kind="document",
            title="Node Rules",
        )
    )
    listed = routes["/artifacts/node/list"](
        api_mod.ArtifactRoomListRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-list"),
        )
    )
    assert listed["items"][0]["artifact_id"] == created["artifact_id"]
    schedule = routes["/parcels/{parcel_id}/artifacts"](
        "club",
        api_mod.RegisterScopedArtifactRequest(
            created_by_identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-schedule"),
            artifact_kind="document",
            title="DJ Schedule",
        ),
    )
    hidden = routes["/parcels/{parcel_id}/artifacts/list"](
        "club",
        api_mod.ArtifactRoomListRequest(
            identity_id=stranger_id,
            participant_id="stranger-1",
            auth_proof=_login(runtime, stranger_id, "stranger-route-list"),
        ),
    )
    assert hidden["items"] == []
    with pytest.raises(HTTPException) as denied:
        routes["/artifacts/{artifact_id}/read"](
            schedule["artifact_id"],
            api_mod.ArtifactReadRequest(
                identity_id=stranger_id,
                participant_id="stranger-1",
                auth_proof=_login(runtime, stranger_id, "stranger-route-read"),
            ),
        )
    assert denied.value.status_code == 400
    assert denied.value.detail == "artifact_permission_denied:read"
