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
OWNER_ID = "00000000-0000-0000-0000-0000000000b1"


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / "src" / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_config(tmp_path: Path, *, owner_id: str = "") -> Path:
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
        auth_proof=_login(runtime, identity_id, f"{participant_id}-join"),
    )


def _register(runtime, *, room_id: str, identity_id: str, participant_id: str, title: str) -> str:
    return runtime.register_artifact(
        room_id=room_id,
        created_by_identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, identity_id, f"{participant_id}-register-{title}"),
        artifact_kind="document",
        title=title,
        relative_path=f"artifacts/{title}.md",
        content_hash="hash-1",
    )


def test_artifact_permissions_default_closed_until_a_group_or_user_grant(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path, owner_id=OWNER_ID))
    runtime.ensure_identity(identity_id=OWNER_ID, display_name="Node Owner")
    member_id = runtime.ensure_identity(display_name="Member")
    reader_id = runtime.ensure_identity(display_name="Reader")
    outsider_id = runtime.ensure_identity(display_name="Outsider")
    room_id = _create_room(runtime, title="Studio")
    _join(runtime, room_id=room_id, identity_id=OWNER_ID, participant_id="owner-1")
    _join(runtime, room_id=room_id, identity_id=member_id, participant_id="member-1")
    _join(runtime, room_id=room_id, identity_id=reader_id, participant_id="reader-1")
    _join(runtime, room_id=room_id, identity_id=outsider_id, participant_id="outsider-1")

    for identity_id, participant_id in ((outsider_id, "outsider-1"), (member_id, "member-1")):
        with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:create"):
            _register(
                runtime,
                room_id=room_id,
                identity_id=identity_id,
                participant_id=participant_id,
                title="Closed",
            )

    group = runtime.create_group(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-group"),
        display_name="APIS",
    )
    runtime.add_group_member(
        group_id=group["group_id"],
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-invite-member"),
        member_identity_id=member_id,
        membership_state="invited",
    )
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-create-group"),
        action="create",
        subject_kind="group",
        subject_id=group["group_id"],
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:create"):
        _register(runtime, room_id=room_id, identity_id=member_id, participant_id="member-1", title="Invited")

    runtime.accept_group_invitation(
        group_id=group["group_id"],
        identity_id=member_id,
        participant_id="member-1",
        auth_proof=_login(runtime, member_id, "member-accept"),
    )
    artifact_id = _register(
        runtime,
        room_id=room_id,
        identity_id=member_id,
        participant_id="member-1",
        title="Spec",
    )
    for action, call in (
        ("read", lambda: runtime.read_artifact(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-read-closed"),
        )),
        ("edit", lambda: runtime.update_artifact(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-edit-closed"),
            title="Changed",
        )),
        ("take", lambda: runtime.take_artifact(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-take-closed"),
        )),
        ("copy", lambda: runtime.copy_artifact(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-copy-closed"),
        )),
        ("delete", lambda: runtime.delete_artifact(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-delete-closed"),
        )),
        ("edit", lambda: runtime.request_artifact_lock(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-lock-closed"),
        )),
    ):
        with pytest.raises(runtime_mod.SprawlNodeError, match=f"artifact_permission_denied:{action}"):
            call()

    seen = runtime.read_artifact(
        artifact_id=artifact_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-read"),
    )
    assert seen["title"] == "Spec"
    assert seen["created_by_identity_id"] == member_id
    assert [item["artifact_id"] for item in runtime.list_room_artifacts(
        room_id=room_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-list"),
    )] == [artifact_id]
    assert runtime.list_room_artifacts(
        room_id=room_id,
        identity_id=member_id,
        participant_id="member-1",
        auth_proof=_login(runtime, member_id, "member-list-closed"),
    ) == []

    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:grant"):
        runtime.grant_artifact_permission(
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-grant"),
            action="read",
            subject_kind="identity",
            subject_id=member_id,
            artifact_id=artifact_id,
        )

    user_grant = runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-reader"),
        action="read",
        subject_kind="identity",
        subject_id=reader_id,
        artifact_id=artifact_id,
    )
    repeated = runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-reader-again"),
        action="read",
        subject_kind="identity",
        subject_id=reader_id,
        artifact_id=artifact_id,
    )
    assert repeated["grant_id"] == user_grant["grant_id"]
    assert runtime.read_artifact(
        artifact_id=artifact_id,
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-read"),
    )["artifact_id"] == artifact_id
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:read"):
        runtime.read_artifact(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-still-unread"),
        )

    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-group-read"),
        action="read",
        subject_kind="group",
        subject_id=group["group_id"],
        artifact_id=artifact_id,
    )
    assert runtime.read_artifact(
        artifact_id=artifact_id,
        identity_id=member_id,
        participant_id="member-1",
        auth_proof=_login(runtime, member_id, "member-group-read"),
    )["title"] == "Spec"

    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE group_memberships
            SET membership_state = 'removed'
            WHERE group_id = ? AND identity_id = ?
            """,
            (group["group_id"], member_id),
        )
        conn.commit()
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:read"):
        runtime.read_artifact(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-removed-read"),
        )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE group_memberships
            SET membership_state = 'active'
            WHERE group_id = ? AND identity_id = ?
            """,
            (group["group_id"], member_id),
        )
        conn.commit()

    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-edit"),
        action="edit",
        subject_kind="identity",
        subject_id=member_id,
        artifact_id=artifact_id,
    )
    updated = runtime.update_artifact(
        artifact_id=artifact_id,
        identity_id=member_id,
        participant_id="member-1",
        auth_proof=_login(runtime, member_id, "member-edit"),
        title="Spec v2",
        content_hash="hash-2",
    )
    assert updated["title"] == "Spec v2"
    assert updated["content_hash"] == "hash-2"
    lock = runtime.request_artifact_lock(
        artifact_id=artifact_id,
        identity_id=member_id,
        participant_id="member-1",
        auth_proof=_login(runtime, member_id, "member-lock"),
    )
    assert lock["locked_by_identity_id"] == member_id
    runtime.release_artifact_lock(
        artifact_id=artifact_id,
        identity_id=member_id,
        auth_proof=_login(runtime, member_id, "member-unlock"),
    )

    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-take"),
        action="take",
        subject_kind="identity",
        subject_id=member_id,
        artifact_id=artifact_id,
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_not_rezzed"):
        runtime.take_artifact(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-take"),
        )
    assert runtime.read_artifact(
        artifact_id=artifact_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-still-there"),
    )["title"] == "Spec v2"

    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:delete"):
        runtime.delete_artifact(
            artifact_id=artifact_id,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-delete-still"),
        )
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-delete"),
        action="delete",
        subject_kind="identity",
        subject_id=member_id,
        artifact_id=artifact_id,
    )
    runtime.delete_artifact(
        artifact_id=artifact_id,
        identity_id=member_id,
        participant_id="member-1",
        auth_proof=_login(runtime, member_id, "member-delete"),
    )
    with pytest.raises(runtime_mod.ArtifactNotFoundError):
        runtime.read_artifact(
            artifact_id=artifact_id,
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-read-gone"),
        )
    assert runtime.list_room_artifacts(
        room_id=room_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-list-after-delete"),
    ) == []

    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_grant_scope"):
        runtime.grant_artifact_permission(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-create-on-artifact"),
            action="create",
            subject_kind="identity",
            subject_id=outsider_id,
            artifact_id=artifact_id,
        )
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-outsider-create"),
        action="create",
        subject_kind="identity",
        subject_id=outsider_id,
    )
    outsider_artifact = _register(
        runtime,
        room_id=room_id,
        identity_id=outsider_id,
        participant_id="outsider-1",
        title="Note",
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:read"):
        runtime.read_artifact(
            artifact_id=outsider_artifact,
            identity_id=outsider_id,
            participant_id="outsider-1",
            auth_proof=_login(runtime, outsider_id, "outsider-read-own"),
        )
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-note-read"),
        action="read",
        subject_kind="identity",
        subject_id=member_id,
        artifact_id=outsider_artifact,
    )
    assert runtime.read_artifact(
        artifact_id=outsider_artifact,
        identity_id=member_id,
        participant_id="member-1",
        auth_proof=_login(runtime, member_id, "member-read-note"),
    )["title"] == "Note"
    runtime.revoke_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-revoke-note-read"),
        action="read",
        subject_kind="identity",
        subject_id=member_id,
        artifact_id=outsider_artifact,
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:read"):
        runtime.read_artifact(
            artifact_id=outsider_artifact,
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-note-revoked"),
        )


def test_artifact_create_stays_closed_without_a_node_owner(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Member")
    room_id = _create_room(runtime, title="Studio")
    _join(runtime, room_id=room_id, identity_id=identity_id, participant_id="member-1")
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:create"):
        _register(runtime, room_id=room_id, identity_id=identity_id, participant_id="member-1", title="Nope")
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0] == 0


def test_artifact_read_route_uses_the_same_permission(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path, owner_id=OWNER_ID))
    runtime = app.state.runtime
    runtime.ensure_identity(identity_id=OWNER_ID, display_name="Node Owner")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    room_id = _create_room(runtime, title="Studio")
    _join(runtime, room_id=room_id, identity_id=OWNER_ID, participant_id="owner-1")
    artifact_id = _register(
        runtime,
        room_id=room_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        title="Route",
    )
    read_route = next(
        route.endpoint
        for route in app.routes
        if getattr(route, "path", "") == "/artifacts/{artifact_id}/read"
    )
    seen = read_route(
        artifact_id,
        api_mod.ArtifactReadRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-read"),
        ),
    )
    assert seen["artifact"]["title"] == "Route"
    with pytest.raises(HTTPException) as denied:
        read_route(
            artifact_id,
            api_mod.ArtifactReadRequest(
                identity_id=stranger_id,
                participant_id="stranger-1",
                auth_proof=_login(runtime, stranger_id, "stranger-route-read"),
            ),
        )
    assert denied.value.status_code == 400
    assert denied.value.detail == "artifact_permission_denied:read"
