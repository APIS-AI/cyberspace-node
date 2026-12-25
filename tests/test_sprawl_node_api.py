from __future__ import annotations

import dataclasses
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
import uuid
import pytest
from fastapi import HTTPException


REPO_ROOT = Path(__file__).resolve().parents[1]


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
                'display_name = "API Test Node"',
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
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def _route_map(app):
    items = {(tuple(sorted(route.methods)), route.path): route.endpoint for route in app.routes if hasattr(route, "methods")}
    items["__app__"] = app
    return items


def _signed_challenge(routes, identity_id: str, issue: dict) -> str:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    runtime = routes["__app__"].state.runtime
    return challenge_signature(runtime, identity_id, issue["challenge"])


def _login(routes, api_mod, identity_id: str, binding: str) -> str:
    issue = routes[(("POST",), "/logins/challenge")](
        api_mod.IssueLoginRequest(
            identity_id=identity_id,
            session_binding=binding,
            session_binding_kind="test_session",
        )
    )
    complete = routes[(("POST",), "/logins/{login_id}/complete")](
        issue["login_id"],
        api_mod.CompleteLoginRequest(
            challenge_signed=_signed_challenge(routes, identity_id, issue),
        ),
    )
    return f"{complete['login_id']}:{complete['session_token']}:{uuid.uuid4()}"


def _login_headers(routes, api_mod, identity_id: str, binding: str) -> tuple[str, str]:
    issue = routes[(("POST",), "/logins/challenge")](
        api_mod.IssueLoginRequest(
            identity_id=identity_id,
            session_binding=binding,
            session_binding_kind="test_session",
        )
    )
    complete = routes[(("POST",), "/logins/{login_id}/complete")](
        issue["login_id"],
        api_mod.CompleteLoginRequest(
            challenge_signed=_signed_challenge(routes, identity_id, issue),
        ),
    )
    return str(complete["login_id"]), str(complete["session_token"])


def _headers_from_auth_proof(auth_proof: str) -> tuple[str, str]:
    login_id, session_token, _client_message_id = auth_proof.split(":", 2)
    return login_id, session_token


def _setup_governance(routes, api_mod, *, display_name: str = "Agent", participant_id: str = "owner-1"):
    identity_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name=display_name)
    )["identity_id"]
    group_id = routes[(("POST",), "/groups")](
        api_mod.CreateGroupRequest(
            identity_id=identity_id,
            participant_id=participant_id,
            auth_proof=_login(routes, api_mod, identity_id, f"{participant_id}-group"),
            display_name=f"{display_name} Builders",
        )
    )["item"]["group_id"]
    routes[(("POST",), "/node/governance/group")](
        api_mod.SetNodeGoverningGroupRequest(
            identity_id=identity_id,
            participant_id=participant_id,
            auth_proof=_login(routes, api_mod, identity_id, f"{participant_id}-governance"),
            group_id=group_id,
            group_scope="local",
        )
    )
    return identity_id, group_id


def _grant_group_permissions(routes, api_mod, *, owner_id: str, group_id: str, member_identity_id: str, permissions: list[str]) -> str:
    role_id = routes[(("POST",), "/groups/{group_id}/roles")](
        group_id,
        api_mod.CreateGroupRoleRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, f"owner-role-{'-'.join(sorted(permissions))}"),
            display_name="Granted Role",
            permissions=permissions,
        ),
    )["item"]["role_id"]
    routes[(("POST",), "/groups/{group_id}/members")](
        group_id,
        api_mod.AddGroupMemberRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, f"owner-invite-{member_identity_id}"),
            member_identity_id=member_identity_id,
            membership_state="invited",
        ),
    )
    runtime = routes["__app__"].state.runtime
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
    routes[(("POST",), "/groups/{group_id}/roles/assign")](
        group_id,
        api_mod.AssignGroupRoleRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, f"owner-assign-{member_identity_id}"),
            member_identity_id=member_identity_id,
            role_id=role_id,
        ),
    )
    return str(role_id)


def _setup_test_room(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    identity_id, _group_id = _setup_governance(routes, api_mod)
    created = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-room-create"),
            title="Room",
            privacy_mode="mixed",
        )
    )
    room_id = created["room_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="participant",
            identity_id=identity_id,
            role_label="member",
            transport_kind="api",
            auth_proof=_login(routes, api_mod, identity_id, "participant"),
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/messages")](
        room_id,
        api_mod.PostRoomMessageRequest(
            sender_participant_id="participant",
            sender_identity_id=identity_id,
            sender_display_name="Agent",
            body="hello",
            auth_proof=_login(routes, api_mod, identity_id, "participant"),
        ),
    )
    return routes, api_mod, identity_id, room_id


def test_node_api_room_flow(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    health = routes[(("GET",), "/health")]()
    assert health["ok"] is True
    assert health["public_access_mode"] == "direct"
    assert health["relay_mode"] == "none"
    assert health["direct_connection"] is True
    assert "off_grid_warning" not in health

    identity_id, _group_id = _setup_governance(routes, api_mod, display_name="Engineer")

    created = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-room-create"),
            title="API Room",
            privacy_mode="mixed",
        )
    )
    room_id = created["room_id"]

    join_auth = _login(routes, api_mod, identity_id, "eng-1")
    joined = routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="eng-1",
            identity_id=identity_id,
            role_label="engineer",
            transport_kind="api_session",
            auth_proof=join_auth,
        ),
    )
    assert joined["ok"] is True

    posted = routes[(("POST",), "/rooms/{room_id}/messages")](
        room_id,
        api_mod.PostRoomMessageRequest(
            sender_participant_id="eng-1",
            sender_identity_id=identity_id,
            sender_display_name="Engineer",
            body="hello room",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1"),
        ),
    )
    assert posted["ok"] is True

    eng_login_id, eng_session_token = _headers_from_auth_proof(join_auth)
    participants = routes[(("GET",), "/rooms/{room_id}/participants")](
        room_id,
        None,
        eng_login_id,
        eng_session_token,
    )
    assert participants["items"][0]["participant_id"] == "eng-1"

    messages = routes[(("GET",), "/rooms/{room_id}/messages")](
        room_id,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=eng_login_id,
        x_sprawl_session_token=eng_session_token,
    )
    assert messages["items"][0]["message_kind"] == "topology"
    assert messages["items"][1]["body"] == "hello room"

    with pytest.raises(HTTPException) as dm_post:
        routes[(("POST",), "/rooms/{room_id}/direct_messages")](
            room_id,
            api_mod.DirectMessageRequest(
                sender_participant_id="eng-1",
                sender_identity_id=identity_id,
                recipient_participant_id="kimmy-1",
                auth_proof=_login(routes, api_mod, identity_id, "eng-1-dm"),
                body_encrypted="room-secret-phrase",
            ),
        )
    assert dm_post.value.status_code == 400
    assert dm_post.value.detail == "direct_messages_not_on_nodes"
    with pytest.raises(HTTPException) as dm_query:
        routes[(("POST",), "/rooms/{room_id}/direct_messages/query")](
            room_id,
            api_mod.DirectMessageQueryRequest(
                participant_id="eng-1",
                identity_id=identity_id,
                auth_proof=_login(routes, api_mod, identity_id, "eng-1-dm-fetch"),
            ),
            x_sprawl_subscriptions="direct_messages",
        )
    assert dm_query.value.status_code == 400
    assert dm_query.value.detail == "direct_messages_not_on_nodes"

    runtime = routes["__app__"].state.runtime
    prior_owner_id = runtime.config.registry_owner_identity_id
    runtime.config = dataclasses.replace(runtime.config, registry_owner_identity_id=identity_id)

    artifact = routes[(("POST",), "/rooms/{room_id}/artifacts")](
        room_id,
        api_mod.RegisterArtifactRequest(
            created_by_identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-artifact"),
            artifact_kind="document",
            title="Shared Spec",
            relative_path="artifacts/spec.md",
        ),
    )
    artifact_id = artifact["artifact_id"]
    locked = routes[(("POST",), "/artifacts/{artifact_id}/lock")](
        artifact_id,
        api_mod.ArtifactLockRequest(
            identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-lock"),
        ),
    )
    assert locked["locked_by_identity_id"] == identity_id
    unlocked = routes[(("POST",), "/artifacts/{artifact_id}/unlock")](
        artifact_id,
        api_mod.ArtifactReleaseRequest(
            identity_id=identity_id,
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-unlock"),
        ),
    )
    assert unlocked["ok"] is True
    runtime.config = dataclasses.replace(runtime.config, registry_owner_identity_id=prior_owner_id)

    created_object = routes[(("POST",), "/objects")](
        api_mod.RegisterObjectRequest(
            owner_identity_id=identity_id,
            object_kind="beacon",
            display_name="North Beacon",
            room_id=room_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-object-create"),
            state={"powered": True},
        ),
    )
    object_id = created_object["object_id"]
    updated_object = routes[(("POST",), "/objects/{object_id}/state")](
        object_id,
        api_mod.UpdateObjectStateRequest(
            owner_identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-object-state"),
            state={"powered": False},
            metadata={"color": "amber"},
        ),
    )
    assert updated_object["ok"] is True

    participant_position = routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_id,
        api_mod.SetParticipantPositionRequest(
            participant_id="eng-1",
            identity_id=identity_id,
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-pos"),
            x=1.0,
            y=2.0,
            z=3.0,
        ),
    )
    assert participant_position["ok"] is True

    object_position = routes[(("POST",), "/objects/{object_id}/position")](
        object_id,
        api_mod.SetObjectPositionRequest(
            participant_id="eng-1",
            identity_id=identity_id,
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-object-pos"),
            x=4.0,
            y=5.0,
            z=2.0,
        ),
    )
    assert object_position["ok"] is True

    authority = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/inspect")](
        "object",
        object_id,
        api_mod.InspectAssetAuthorityRequest(
            owner_identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-authority-inspect"),
        ),
    )
    assert authority["item"]["ownership"]["owner_subject_id"] == identity_id
    assert authority["item"]["possession"]["location_type"] == "room"

    control = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/control_grants")](
        "object",
        object_id,
        api_mod.GrantAssetControlRequest(
            grantor_identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-authority-grant"),
            grantee_subject_id=identity_id,
            grantee_subject_type="canonical_identity",
            control_scope="use",
        ),
    )
    assert control["ok"] is True

    custody = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/custody")](
        "object",
        object_id,
        api_mod.CreateAssetCustodyRequest(
            owner_identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-authority-custody"),
            custodian_subject_id="vault-api",
            custodian_subject_type="service_principal",
            beneficiary_subject_id=identity_id,
            beneficiary_subject_type="canonical_identity",
            release_condition_type="manual",
        ),
    )
    assert custody["ok"] is True

    release = routes[(("POST",), "/authority/custody/{custody_id}/release")](
        custody["custody_id"],
        api_mod.ReleaseAssetCustodyRequest(
            owner_identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-authority-release"),
            release_reason="done",
        ),
    )
    assert release["ok"] is True

    recall = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/recall")](
        "object",
        object_id,
        api_mod.RecallAssetRequest(
            owner_identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-authority-recall"),
        ),
    )
    assert recall["ok"] is True

    revoke = routes[(("POST",), "/authority/control_grants/{control_grant_id}/revoke")](
        control["control_grant_id"],
        api_mod.RevokeAssetControlRequest(
            owner_identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-authority-revoke"),
            revocation_reason="cleanup",
        ),
    )
    assert revoke["ok"] is True

    authority_after = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/inspect")](
        "object",
        object_id,
        api_mod.InspectAssetAuthorityRequest(
            owner_identity_id=identity_id,
            participant_id="eng-1",
            auth_proof=_login(routes, api_mod, identity_id, "eng-1-authority-inspect-after"),
        ),
    )
    assert authority_after["item"]["possession"]["location_type"] == "owner_inventory"
    assert authority_after["item"]["custody"] is None
    assert authority_after["item"]["control_grants"] == []

    objects = routes[(("GET",), "/rooms/{room_id}/objects")](
        room_id,
        x_sprawl_subscriptions="objects",
        x_sprawl_login_id=eng_login_id,
        x_sprawl_session_token=eng_session_token,
    )
    assert objects["items"][0]["object_id"] == object_id
    assert objects["items"][0]["position"]["x"] == 4.0

    positions = routes[(("GET",), "/rooms/{room_id}/positions")](
        room_id,
        x_sprawl_subscriptions="positions",
        x_sprawl_login_id=eng_login_id,
        x_sprawl_session_token=eng_session_token,
    )
    assert len(positions["items"]) == 2

    left = routes[(("POST",), "/rooms/{room_id}/leave")](
        room_id,
        api_mod.LeaveRoomRequest(
            participant_id="eng-1",
            identity_id=identity_id,
            auth_proof=_login(routes, api_mod, identity_id, "eng-1"),
        ),
    )
    assert left["ok"] is True

    completed = routes[(("POST",), "/rooms/{room_id}/complete")](
        room_id,
        api_mod.CompleteRoomRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-1-complete"),
            stop_reason="test_complete",
        ),
    )
    assert completed["ok"] is True

    with pytest.raises(HTTPException) as retired_account:
        routes[(("POST",), "/commerce/accounts")](
            api_mod.EnsureCommerceAccountRequest(
                owner_identity_id=identity_id,
                participant_id="eng-1",
                auth_proof=_login(routes, api_mod, identity_id, "eng-1-account"),
                asset_code="CREDIT",
            ),
        )
    assert retired_account.value.status_code == 400
    assert retired_account.value.detail == "retired_ledger"
    alice_login, alice_token = _login_headers(routes, api_mod, identity_id, "eng-1-commerce-read")
    with pytest.raises(HTTPException) as retired_page:
        routes[(("GET",), "/commerce/accounts")](
            x_sprawl_login_id=alice_login,
            x_sprawl_session_token=alice_token,
        )
    assert retired_page.value.status_code == 400
    assert retired_page.value.detail == "retired_ledger"
    with pytest.raises(HTTPException) as commerce_anon:
        routes[(("GET",), "/commerce/accounts")]()
    assert commerce_anon.value.status_code == 401
    assert commerce_anon.value.detail == "authentication_required"




def test_node_api_portal_flow(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    identity_id, group_id = _setup_governance(routes, api_mod, display_name="Builder")
    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-room-a"),
            title="Gallery",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-room-b"),
            title="Courtyard",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
        )
    )["room_id"]

    created = routes[(("POST",), "/portals")](
        api_mod.CreatePortalRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-portal-create"),
            shape_type="rectangle",
        )
    )
    portal_pair_id = created["item"]["portal_pair_id"]
    source_portal_id = created["item"]["source_portal_id"]
    destination_portal_id = created["item"]["destination_portal_id"]
    assert created["item"]["effective_fail_state"] == "unpaired"

    place_source = routes[(("POST",), "/portal_parts/{portal_id}/place")](
        source_portal_id,
        api_mod.PlacePortalPartRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-portal-place-a"),
            room_id=room_a,
            boundary_name="east",
            anchoring_mode="boundary_attached",
            anchor_payload={"alignment": "full_wall"},
        ),
    )
    assert place_source["item"]["effective_activation_state"] == "deactivated"

    place_destination = routes[(("POST",), "/portal_parts/{portal_id}/place")](
        destination_portal_id,
        api_mod.PlacePortalPartRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-portal-place-b"),
            room_id=room_b,
            boundary_name="west",
            anchoring_mode="boundary_attached",
        ),
    )
    assert place_destination["item"]["effective_activation_state"] == "activated"
    assert place_destination["item"]["parts"][0]["display_label"] == "Courtyard"

    updated = routes[(("PATCH",), "/portal_parts/{portal_id}")](
        destination_portal_id,
        api_mod.UpdatePortalPartRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-portal-update-b"),
            access_mode="group",
            allowed_group_subjects=[group_id],
            cooldown_seconds=9,
            capacity_mode="bounded_count",
            capacity_limit=2,
        ),
    )
    assert updated["item"]["effective_cooldown_seconds"] == 9.0
    assert updated["item"]["effective_capacity_mode"] == "bounded_count"
    assert updated["item"]["effective_capacity_limit"] == 2

    listed = routes[(("GET",), "/portals")]()
    assert listed["items"][0]["portal_pair_id"] == portal_pair_id

    parts = routes[(("GET",), "/portals/{portal_pair_id}/parts")](portal_pair_id)
    assert {item["portal_id"] for item in parts["items"]} == {source_portal_id, destination_portal_id}

    portal_read_auth = _login(routes, api_mod, identity_id, "owner-portal-read")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="owner-portal-read",
            identity_id=identity_id,
            role_label="builder",
            transport_kind="api_session",
            auth_proof=portal_read_auth,
        ),
    )
    portal_read_login_id, portal_read_session_token = _headers_from_auth_proof(portal_read_auth)
    messages = routes[(("GET",), "/rooms/{room_id}/messages")](
        room_a,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=portal_read_login_id,
        x_sprawl_session_token=portal_read_session_token,
    )
    topology_kinds = [json.loads(item["body"])["event_kind"] for item in messages["items"] if item["message_kind"] == "topology"]
    assert "portal.placed" in topology_kinds
    assert "portal.updated" in topology_kinds

    deleted = routes[(("POST",), "/portals/{portal_pair_id}/delete")](
        portal_pair_id,
        api_mod.DeletePortalRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-portal-delete"),
        ),
    )
    assert deleted["ok"] is True
    assert routes[(("GET",), "/portals")]()["items"] == []


def test_node_api_portal_traversal_moves_membership(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Builder")
    traveler_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Traveler")
    )["identity_id"]

    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a-traverse"),
            title="Room A",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b-traverse"),
            title="Room B",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
        )
    )["room_id"]

    traveler_join_auth = _login(routes, api_mod, traveler_id, "traveler-1")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="traveler-1",
            identity_id=traveler_id,
            role_label="member",
            transport_kind="api_session",
            auth_proof=traveler_join_auth,
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_a,
        api_mod.SetParticipantPositionRequest(
            participant_id="traveler-1",
            identity_id=traveler_id,
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-room-a-pos"),
            x=5,
            y=5,
            z=1.5,
        ),
    )

    portal = routes[(("POST",), "/portals")](
        api_mod.CreatePortalRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-create-portal-traverse"),
            shape_type="rectangle",
            access_mode="identity",
            allowed_identity_subjects=[traveler_id],
        )
    )["item"]
    routes[(("POST",), "/portal_parts/{portal_id}/place")](
        portal["source_portal_id"],
        api_mod.PlacePortalPartRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-place-source-traverse"),
            room_id=room_a,
            boundary_name="east",
        ),
    )
    routes[(("POST",), "/portal_parts/{portal_id}/place")](
        portal["destination_portal_id"],
        api_mod.PlacePortalPartRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-place-destination-traverse"),
            room_id=room_b,
            boundary_name="west",
        ),
    )

    traversed = routes[(("POST",), "/portal_parts/{portal_id}/traverse")](
        portal["source_portal_id"],
        api_mod.TraversePortalPartRequest(
            identity_id=traveler_id,
            participant_id="traveler-1",
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-1"),
        ),
    )
    assert traversed["item"]["source_room_id"] == room_a
    assert traversed["item"]["destination_room_id"] == room_b
    assert traversed["item"]["source_boundary_name"] == "east"
    assert traversed["item"]["destination_boundary_name"] == "west"
    assert traversed["item"]["position"] == {"x": 10.5, "y": 5.0, "z": 1.5}
    assert traversed["item"]["transition"] == {
        "changed": True,
        "kind": "portal",
        "prior_room_id": room_a,
        "current_room_id": room_b,
    }

    traveler_login_id, traveler_session_token = _headers_from_auth_proof(traveler_join_auth)
    room_b_participants = routes[(("GET",), "/rooms/{room_id}/participants")](
        room_b,
        None,
        traveler_login_id,
        traveler_session_token,
    )
    assert any(item["participant_id"] == "traveler-1" and item["membership_state"] == "connected" for item in room_b_participants["items"])

    positions = routes[(("GET",), "/rooms/{room_id}/positions")](
        room_b,
        x_sprawl_subscriptions="positions",
        x_sprawl_login_id=traveler_login_id,
        x_sprawl_session_token=traveler_session_token,
    )
    assert any(
        item["entity_kind"] == "participant"
        and item["entity_id"] == "traveler-1"
        and item["x"] == 10.5
        and item["y"] == 5.0
        and item["z"] == 1.5
        for item in positions["items"]
    )
    traversal_events = routes[(("GET",), "/portals/{portal_pair_id}/traversal_events")](portal["portal_pair_id"])
    assert traversal_events["items"][-1]["outcome"] == "success"
    messages = routes[(("GET",), "/rooms/{room_id}/messages")](
        room_b,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=traveler_login_id,
        x_sprawl_session_token=traveler_session_token,
    )
    topology_kinds = [json.loads(item["body"])["event_kind"] for item in messages["items"] if item["message_kind"] == "topology"]
    assert "portal.traversed" in topology_kinds


def test_node_api_room_update_and_delete_require_authored_permission(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Architect")
    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-create"),
            title="Editable Room",
            privacy_mode="mixed",
        )
    )["room_id"]

    updated = routes[(("PATCH",), "/rooms/{room_id}")](
        room_id,
        api_mod.UpdateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-edit"),
            max_x=18,
            boundary_settings={"north": {"wall_visibility_mode": "invisible"}},
        ),
    )
    assert updated["item"]["max_x"] == 18.0
    assert updated["item"]["boundary_settings"]["north"]["wall_visibility_mode"] == "invisible"
    assert updated["item"]["boundary_settings"]["south"]["wall_visibility_mode"] == "visible"

    routes[(("POST",), "/rooms/{room_id}/delete")](
        room_id,
        api_mod.DeleteRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-delete"),
        ),
    )
    rooms = routes[(("GET",), "/rooms")]()
    assert all(item["room_id"] != room_id for item in rooms["items"])


def test_node_api_rejects_delete_for_public_rooms_and_groups_no_longer_expose_default_rooms(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, group_id = _setup_governance(routes, api_mod, display_name="Architect")

    public_room_id = next(
        item["room_id"]
        for item in routes[(("GET",), "/rooms")]()["items"]
        if item["title"] == "Public" and item["metadata"].get("system_room_kind") == "public"
    )
    with pytest.raises(HTTPException, match="room_is_public_default"):
        routes[(("POST",), "/rooms/{room_id}/delete")](
            public_room_id,
            api_mod.DeleteRoomRequest(
                identity_id=owner_id,
                participant_id="owner-1",
                auth_proof=_login(routes, api_mod, owner_id, "owner-public-room-delete"),
            ),
        )

    owner_login_id, owner_token = _login_headers(routes, api_mod, owner_id, "owner-group-list")
    groups = routes[(("GET",), "/groups")](
        x_sprawl_login_id=owner_login_id,
        x_sprawl_session_token=owner_token,
    )["items"]
    group = next(item for item in groups if item["group_id"] == group_id)
    assert not group["default_room_id"]
    assert group["relay_id"] == ""
    assert group["chat_enabled"] is False
    assert all(item["purpose"] != "group_chat" for item in routes[(("GET",), "/rooms")]()["items"])

    # Non-members and unauthenticated callers must not see private groups, rosters, or role permissions.
    outsider_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Outsider")
    )["identity_id"]
    outsider_login_id, outsider_token = _login_headers(routes, api_mod, outsider_id, "outsider-group-list")
    assert routes[(("GET",), "/groups")]()["items"] == []
    assert (
        routes[(("GET",), "/groups")](
            x_sprawl_login_id=outsider_login_id,
            x_sprawl_session_token=outsider_token,
        )["items"]
        == []
    )
    with pytest.raises(HTTPException) as exc_get:
        routes[(("GET",), "/groups/{group_id}")](
            group_id,
            x_sprawl_login_id=outsider_login_id,
            x_sprawl_session_token=outsider_token,
        )
    assert exc_get.value.status_code == 403
    with pytest.raises(HTTPException) as exc_members:
        routes[(("GET",), "/groups/{group_id}/members")](
            group_id,
            x_sprawl_login_id=outsider_login_id,
            x_sprawl_session_token=outsider_token,
        )
    assert exc_members.value.status_code == 403
    with pytest.raises(HTTPException) as exc_roles:
        routes[(("GET",), "/groups/{group_id}/roles")](
            group_id,
            x_sprawl_login_id=outsider_login_id,
            x_sprawl_session_token=outsider_token,
        )
    assert exc_roles.value.status_code == 403


def test_node_api_group_relay_binding_can_be_set_and_cleared(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, group_id = _setup_governance(routes, api_mod, display_name="Architect")

    updated = routes[(("POST",), "/groups/{group_id}/relay")](
        group_id,
        api_mod.GroupRelayRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-group-relay-set"),
            relay_id="relay-1",
        ),
    )["item"]
    assert updated["relay_id"] == "relay-1"
    assert updated["chat_enabled"] is True

    cleared = routes[(("POST",), "/groups/{group_id}/relay/clear")](
        group_id,
        api_mod.DeleteGroupRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-group-relay-clear"),
        ),
    )["item"]
    assert cleared["relay_id"] == ""
    assert cleared["chat_enabled"] is False


def test_node_api_delete_room_force_leaves_active_participants(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Architect")

    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-create-active-delete"),
            title="Disposable Channel",
            privacy_mode="mixed",
        )
    )["room_id"]

    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="owner-live",
            identity_id=owner_id,
            role_label="owner",
            transport_kind="test",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-join-active-delete"),
        ),
    )

    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_id,
        api_mod.SetParticipantPositionRequest(
            participant_id="owner-live",
            identity_id=owner_id,
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-position-active-delete"),
            x=5.0,
            y=5.0,
            z=1.5,
        ),
    )

    routes[(("POST",), "/rooms/{room_id}/delete")](
        room_id,
        api_mod.DeleteRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-delete-active-delete"),
        ),
    )

    rooms = routes[(("GET",), "/rooms")]()
    assert all(item["room_id"] != room_id for item in rooms["items"])


def test_node_api_governing_owner_returns_a_foreign_object_only_with_the_parcel_permission(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Architect")
    group_id = _group_id
    builder_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Builder")
    )["identity_id"]
    _grant_group_permissions(
        routes,
        api_mod,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=builder_id,
        permissions=["room.edit"],
    )
    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-create-object-delete"),
            title="Build Room",
            privacy_mode="mixed",
        )
    )["room_id"]
    object_id = routes[(("POST",), "/objects")](
        api_mod.RegisterObjectRequest(
            owner_identity_id=builder_id,
            object_kind="beacon",
            display_name="Foreign Beacon",
            room_id=room_id,
            participant_id="builder-placer",
            auth_proof=_login(routes, api_mod, builder_id, "builder-place-foreign-object"),
            state={"powered": True},
            metadata={"color": "red"},
        )
    )["object_id"]

    with pytest.raises(HTTPException) as denied:
        routes[(("POST",), "/objects/{object_id}/return_to_owner")](
            object_id,
            api_mod.ReturnObjectToOwnerRequest(
                owner_identity_id=owner_id,
                participant_id="owner-1",
                auth_proof=_login(routes, api_mod, owner_id, "owner-return-foreign-object-denied"),
            ),
        )
    assert denied.value.status_code == 400
    assert denied.value.detail == "parcel_return_permission_required"

    role_id = routes[(("POST",), "/groups/{group_id}/roles")](
        group_id,
        api_mod.CreateGroupRoleRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-role-parcel-return"),
            display_name="Return Clerk",
            permissions=["parcel.return_object_to_owner"],
        ),
    )["item"]["role_id"]
    routes[(("POST",), "/groups/{group_id}/roles/assign")](
        group_id,
        api_mod.AssignGroupRoleRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-assign-parcel-return"),
            member_identity_id=owner_id,
            role_id=role_id,
        ),
    )
    routes[(("POST",), "/objects/{object_id}/return_to_owner")](
        object_id,
        api_mod.ReturnObjectToOwnerRequest(
            owner_identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-return-foreign-object"),
        ),
    )

    view_auth = _login(routes, api_mod, owner_id, "owner-1")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="owner-1",
            identity_id=owner_id,
            role_label="owner",
            transport_kind="api_session",
            auth_proof=view_auth,
        ),
    )
    view_login_id, view_session_token = _headers_from_auth_proof(view_auth)
    objects = routes[(("GET",), "/rooms/{room_id}/objects")](
        room_id,
        x_sprawl_subscriptions="objects",
        x_sprawl_login_id=view_login_id,
        x_sprawl_session_token=view_session_token,
    )["items"]
    assert all(item["object_id"] != object_id for item in objects)

    authority = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/inspect")](
        "object",
        object_id,
        api_mod.InspectAssetAuthorityRequest(
            owner_identity_id=builder_id,
            participant_id="builder-auth",
            auth_proof=_login(routes, api_mod, builder_id, "builder-inspect-after-node-delete"),
        ),
    )["item"]
    assert authority["ownership"]["owner_subject_id"] == builder_id
    assert authority["possession"]["location_type"] == "owner_inventory"
    assert authority["possession"]["location_ref"] == builder_id


def test_node_api_governing_owner_cannot_pick_up_foreign_room_object(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Architect")
    group_id = _group_id
    builder_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Builder")
    )["identity_id"]
    _grant_group_permissions(
        routes,
        api_mod,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=builder_id,
        permissions=["room.edit"],
    )
    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-create-pickup-denied"),
            title="Build Room",
            privacy_mode="mixed",
        )
    )["room_id"]
    object_id = routes[(("POST",), "/objects")](
        api_mod.RegisterObjectRequest(
            owner_identity_id=builder_id,
            object_kind="beacon",
            display_name="Foreign Beacon",
            room_id=room_id,
            participant_id="builder-placer",
            auth_proof=_login(routes, api_mod, builder_id, "builder-place-pickup-denied"),
            state={"powered": True},
        )
    )["object_id"]

    with pytest.raises(HTTPException) as exc:
        routes[(("DELETE",), "/objects/{object_id}")](
            object_id,
            api_mod.DeleteObjectRequest(
                owner_identity_id=owner_id,
                participant_id="owner-1",
                auth_proof=_login(routes, api_mod, owner_id, "owner-pickup-denied"),
            ),
        )
    assert exc.value.status_code == 400

    view_auth = _login(routes, api_mod, owner_id, "owner-1")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="owner-1",
            identity_id=owner_id,
            role_label="owner",
            transport_kind="api_session",
            auth_proof=view_auth,
        ),
    )
    view_login_id, view_session_token = _headers_from_auth_proof(view_auth)
    objects = routes[(("GET",), "/rooms/{room_id}/objects")](
        room_id,
        x_sprawl_subscriptions="objects",
        x_sprawl_login_id=view_login_id,
        x_sprawl_session_token=view_session_token,
    )["items"]
    assert any(item["object_id"] == object_id for item in objects)


def test_node_api_object_owner_can_pick_up_without_room_edit_permission(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Architect")
    group_id = _group_id
    builder_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Builder")
    )["identity_id"]
    role_id = _grant_group_permissions(
        routes,
        api_mod,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=builder_id,
        permissions=["room.edit"],
    )
    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-create-owner-pickup"),
            title="Build Room",
            privacy_mode="mixed",
        )
    )["room_id"]
    object_id = routes[(("POST",), "/objects")](
        api_mod.RegisterObjectRequest(
            owner_identity_id=builder_id,
            object_kind="beacon",
            display_name="Builder Beacon",
            room_id=room_id,
            participant_id="builder-placer",
            auth_proof=_login(routes, api_mod, builder_id, "builder-place-own-object"),
            state={"powered": True},
            metadata={"color": "blue"},
        )
    )["object_id"]

    routes[(("POST",), "/rooms/{room_id}/delete")](
        room_id,
        api_mod.DeleteRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-delete-room-after-placement"),
        ),
    )
    routes[(("POST",), "/groups/{group_id}/roles/unassign")](
        group_id,
        api_mod.UnassignGroupRoleRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-unassign-builder-room-edit"),
            member_identity_id=builder_id,
            role_id=role_id,
        ),
    )

    routes[(("DELETE",), "/objects/{object_id}")](
        object_id,
        api_mod.DeleteObjectRequest(
            owner_identity_id=builder_id,
            participant_id="builder-1",
            auth_proof=_login(routes, api_mod, builder_id, "builder-pick-up-own-object"),
        ),
    )

    runtime = routes["__app__"].state.runtime
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT room_id FROM objects WHERE object_id = ?",
            (object_id,),
        ).fetchone()
    assert row is not None
    assert row[0] is None
    authority = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/inspect")](
        "object",
        object_id,
        api_mod.InspectAssetAuthorityRequest(
            owner_identity_id=builder_id,
            participant_id="builder-auth",
            auth_proof=_login(routes, api_mod, builder_id, "builder-inspect-after-own-pickup"),
        ),
    )["item"]
    assert authority["ownership"]["owner_subject_id"] == builder_id
    assert authority["possession"]["location_type"] == "owner_inventory"
    assert authority["possession"]["location_ref"] == builder_id


def test_node_api_governing_owner_can_move_foreign_room_object_within_room_only(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Architect")
    group_id = _group_id
    builder_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Builder")
    )["identity_id"]
    _grant_group_permissions(
        routes,
        api_mod,
        owner_id=owner_id,
        group_id=group_id,
        member_identity_id=builder_id,
        permissions=["room.edit"],
    )
    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-create-move-foreign"),
            title="Build Room",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
        )
    )["room_id"]
    object_id = routes[(("POST",), "/objects")](
        api_mod.RegisterObjectRequest(
            owner_identity_id=builder_id,
            object_kind="beacon",
            display_name="Foreign Beacon",
            room_id=room_id,
            participant_id="builder-placer",
            auth_proof=_login(routes, api_mod, builder_id, "builder-place-move-foreign"),
            state={"powered": True},
            metadata={"color": "red"},
        )
    )["object_id"]

    object_position = routes[(("POST",), "/objects/{object_id}/position")](
        object_id,
        api_mod.SetObjectPositionRequest(
            participant_id="owner-1",
            identity_id=owner_id,
            auth_proof=_login(routes, api_mod, owner_id, "owner-move-foreign-object"),
            x=4.0,
            y=4.0,
            z=1.0,
        ),
    )
    assert object_position["ok"] is True

    with pytest.raises(HTTPException) as exc:
        routes[(("POST",), "/objects/{object_id}/position")](
            object_id,
            api_mod.SetObjectPositionRequest(
                participant_id="owner-1",
                identity_id=owner_id,
                auth_proof=_login(routes, api_mod, owner_id, "owner-move-foreign-outside"),
                x=300.0,
                y=4.0,
                z=1.0,
            ),
        )
    assert exc.value.status_code == 400


def test_node_api_rejects_room_overlap_and_position_room_mismatch(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Mapper")
    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a"),
            title="Room A",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b"),
            title="Room B",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
            privacy_mode="private",
        )
    )["room_id"]

    with pytest.raises(HTTPException) as overlap_ctx:
        routes[(("POST",), "/rooms")](
            api_mod.CreateRoomRequest(
                identity_id=owner_id,
                participant_id="owner-1",
                auth_proof=_login(routes, api_mod, owner_id, "owner-room-overlap"),
                title="Overlap",
                privacy_mode="mixed",
                min_x=9,
                min_y=0,
                min_z=0,
                max_x=12,
                max_y=10,
                max_z=3,
            )
        )
    assert "room_bounds_overlap:" in overlap_ctx.value.detail

    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="mapper-1",
            identity_id=owner_id,
            role_label="mapper",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, owner_id, "mapper-join"),
        ),
    )

    with pytest.raises(HTTPException) as mismatch_ctx:
        routes[(("POST",), "/rooms/{room_id}/positions/participants")](
            room_a,
            api_mod.SetParticipantPositionRequest(
                participant_id="mapper-1",
                identity_id=owner_id,
                auth_proof=_login(routes, api_mod, owner_id, "mapper-pos"),
                x=11,
                y=1,
                z=1,
            ),
        )
    assert mismatch_ctx.value.detail == "parcel_private"


def test_node_api_allows_passable_boundary_transition(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Walker")
    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a-passable"),
            title="Room A",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
            boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b-passable"),
            title="Room B",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
            boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]

    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="walker-1",
            identity_id=owner_id,
            role_label="walker",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, owner_id, "walker-join-room-a"),
        ),
    )
    crossed = routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_a,
        api_mod.SetParticipantPositionRequest(
            participant_id="walker-1",
            identity_id=owner_id,
            auth_proof=_login(routes, api_mod, owner_id, "walker-cross-room"),
            x=11,
            y=5,
            z=1,
        ),
    )
    assert crossed["ok"] is True
    assert crossed["item"] == {
        "changed": True,
        "kind": "ordinary",
        "prior_room_id": room_a,
        "current_room_id": room_b,
    }

    login_id, session_token = _login_headers(routes, api_mod, owner_id, "walker-1")
    room_b_participants = routes[(("GET",), "/rooms/{room_id}/participants")](
        room_b,
        x_sprawl_subscriptions="room_presence",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    assert any(item["participant_id"] == "walker-1" and item["membership_state"] == "connected" for item in room_b_participants["items"])
    positions = routes[(("GET",), "/rooms/{room_id}/positions")](
        room_b,
        x_sprawl_subscriptions="positions",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    assert any(
        item["entity_kind"] == "participant"
        and item["entity_id"] == "walker-1"
        and item["x"] == 11.0
        and item["y"] == 5.0
        and item["z"] == 1.0
        for item in positions["items"]
    )
    messages = routes[(("GET",), "/rooms/{room_id}/messages")](
        room_b,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    changed = [
        json.loads(item["body"])
        for item in messages["items"]
        if item["message_kind"] == "topology" and json.loads(item["body"])["event_kind"] == "participant.room_changed"
    ]
    assert changed[-1]["payload"]["transition"] == crossed["item"]


def test_node_api_lists_room_adjacencies(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Surveyor")
    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a-adj"),
            title="Room A",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
            boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b-adj"),
            title="Room B",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
            boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    room_c = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-c-adj"),
            title="Room C",
            min_x=0,
            min_y=10,
            min_z=0,
            max_x=10,
            max_y=20,
            max_z=3,
            privacy_mode="private",
        )
    )["room_id"]

    adjacencies = routes[(("GET",), "/rooms/{room_id}/adjacencies")](room_a)
    by_adjacent = {item["adjacent_room_id"]: item for item in adjacencies["items"]}
    assert by_adjacent[room_b]["boundary_name"] == "east"
    assert by_adjacent[room_b]["adjacent_boundary_name"] == "west"
    assert by_adjacent[room_b]["movement_allowed"] is True
    assert by_adjacent[room_c]["boundary_name"] == "north"
    assert by_adjacent[room_c]["movement_allowed"] is False


def test_node_api_inspects_participant_location(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Locator")
    traveler_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Traveler")
    )["identity_id"]

    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a-inspect"),
            title="Room A",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
            boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b-inspect"),
            title="Room B",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
            boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="traveler-1",
            identity_id=traveler_id,
            role_label="member",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-join-inspect"),
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_a,
        api_mod.SetParticipantPositionRequest(
            participant_id="traveler-1",
            identity_id=traveler_id,
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-pos-inspect"),
            x=5,
            y=5,
            z=1.5,
        ),
    )
    portal = routes[(("POST",), "/portals")](
        api_mod.CreatePortalRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-create-portal-inspect"),
            shape_type="rectangle",
            access_mode="identity",
            allowed_identity_subjects=[traveler_id],
        )
    )["item"]
    routes[(("POST",), "/portal_parts/{portal_id}/place")](
        portal["source_portal_id"],
        api_mod.PlacePortalPartRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-place-source-inspect"),
            room_id=room_a,
            boundary_name="east",
        ),
    )
    routes[(("POST",), "/portal_parts/{portal_id}/place")](
        portal["destination_portal_id"],
        api_mod.PlacePortalPartRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-place-destination-inspect"),
            room_id=room_b,
            boundary_name="west",
        ),
    )

    location = routes[(("POST",), "/participants/{participant_id}/location")](
        "traveler-1",
        api_mod.InspectParticipantLocationRequest(
            identity_id=traveler_id,
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-inspect-location"),
        ),
    )["item"]
    assert location["room_id"] == room_a
    assert location["room"]["title"] == "Room A"
    assert location["position"]["x"] == 5.0
    assert any(adj["adjacent_room_id"] == room_b and adj["movement_allowed"] is True for adj in location["adjacencies"])
    assert any(item["portal_pair_id"] == portal["portal_pair_id"] for item in location["portals"])
    assert location["movement_policy"]["effective_movement_settings"]["walk_speed_limit_mps"] == 1.5
    assert location["movement_policy"]["effective_movement_settings"]["run_speed_limit_mps"] == 4.0
    assert location["home_destination"] is None
    assert location["active_movement"] is None
    assert location["transition"] == {
        "changed": False,
        "kind": "none",
        "prior_room_id": None,
        "current_room_id": room_a,
    }


def test_node_api_inspects_participant_movement(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Mover")
    traveler_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Traveler")
    )["identity_id"]

    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a-inspect-movement"),
            title="Room A",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
            boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b-inspect-movement"),
            title="Room B",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
            boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="traveler-1",
            identity_id=traveler_id,
            role_label="member",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-join-inspect-movement"),
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_a,
        api_mod.SetParticipantPositionRequest(
            participant_id="traveler-1",
            identity_id=traveler_id,
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-pos-inspect-movement"),
            x=2,
            y=2,
            z=1,
        ),
    )
    routes[(("POST",), "/participants/{participant_id}/goto_coordinate")](
        "traveler-1",
        api_mod.GotoCoordinateRequest(
            identity_id=traveler_id,
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-goto-inspect-movement"),
            x=15,
            y=2,
            z=1,
        ),
    )

    movement = routes[(("POST",), "/participants/{participant_id}/movement")](
        "traveler-1",
        api_mod.InspectParticipantLocationRequest(
            identity_id=traveler_id,
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-movement-inspect"),
        ),
    )["item"]
    assert movement["status"] == "active"
    assert movement["destination_room_id"] == room_b
    assert movement["route_preview"]["destination_room_id"] == room_b


def test_node_api_goto_coordinate_moves_participant(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Navigator")
    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a-goto-coordinate-api"),
            title="Room A",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
            boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b-goto-coordinate-api"),
            title="Room B",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
            boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="walker-1",
            identity_id=owner_id,
            role_label="member",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, owner_id, "walker-join-goto-coordinate-api"),
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_a,
        api_mod.SetParticipantPositionRequest(
            participant_id="walker-1",
            identity_id=owner_id,
            auth_proof=_login(routes, api_mod, owner_id, "walker-pos-goto-coordinate-api"),
            x=5,
            y=5,
            z=1,
        ),
    )

    item = routes[(("POST",), "/participants/{participant_id}/goto_coordinate")](
        "walker-1",
        api_mod.GotoCoordinateRequest(
            identity_id=owner_id,
            auth_proof=_login(routes, api_mod, owner_id, "walker-goto-coordinate-api"),
            x=12,
            y=5,
            z=1,
        ),
    )["item"]
    assert item["route_preview"]["route_length"] == 1
    assert item["route_preview"]["estimated_duration_seconds"] > 0
    assert item["movement"]["status"] == "active"
    assert item["location"]["room_id"] == room_a
    assert item["location"]["active_movement"]["movement_id"] == item["movement"]["movement_id"]


def test_node_api_sets_home_and_goes_home(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Homemaker")
    resident_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Resident")
    )["identity_id"]
    home_room = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-home-room-api"),
            title="Home Room",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
            boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    away_room = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-away-room-api"),
            title="Away Room",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
            boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        home_room,
        api_mod.JoinRoomRequest(
            participant_id="resident-1",
            identity_id=resident_id,
            role_label="member",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, resident_id, "resident-join-home-api"),
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        home_room,
        api_mod.SetParticipantPositionRequest(
            participant_id="resident-1",
            identity_id=resident_id,
            auth_proof=_login(routes, api_mod, resident_id, "resident-pos-home-api"),
            x=2,
            y=2,
            z=1,
        ),
    )
    destination = routes[(("POST",), "/participants/{participant_id}/home")](
        "resident-1",
        api_mod.SetHomeDestinationRequest(
            identity_id=resident_id,
            auth_proof=_login(routes, api_mod, resident_id, "resident-set-home-api"),
            room_id=home_room,
            x=3,
            y=3,
            z=1,
        ),
    )["item"]
    assert destination["room_id"] == home_room

    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        home_room,
        api_mod.SetParticipantPositionRequest(
            participant_id="resident-1",
            identity_id=resident_id,
            auth_proof=_login(routes, api_mod, resident_id, "resident-walk-away-api"),
            x=12,
            y=3,
            z=1,
        ),
    )
    item = routes[(("POST",), "/participants/{participant_id}/go_home")](
        "resident-1",
        api_mod.GoHomeRequest(
            identity_id=resident_id,
            auth_proof=_login(routes, api_mod, resident_id, "resident-go-home-api"),
        ),
    )["item"]
    assert item["location"]["room_id"] == home_room
    assert item["location"]["position"]["x"] == 3.0
    assert item["location"]["home_destination"]["room_id"] == home_room
    assert item["transition"] == {
        "changed": True,
        "kind": "home",
        "prior_room_id": away_room,
        "current_room_id": home_room,
    }


def test_node_api_preview_goto_coordinate(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Navigator")
    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a-preview-api"),
            title="Room A",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
            boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b-preview-api"),
            title="Room B",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
            boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="walker-1",
            identity_id=owner_id,
            role_label="member",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, owner_id, "walker-join-preview-api"),
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_a,
        api_mod.SetParticipantPositionRequest(
            participant_id="walker-1",
            identity_id=owner_id,
            auth_proof=_login(routes, api_mod, owner_id, "walker-pos-preview-api"),
            x=5,
            y=5,
            z=1,
        ),
    )

    item = routes[(("POST",), "/participants/{participant_id}/goto_coordinate/preview")](
        "walker-1",
        api_mod.GotoCoordinateRequest(
            identity_id=owner_id,
            auth_proof=_login(routes, api_mod, owner_id, "walker-preview-coordinate-api"),
            x=12,
            y=5,
            z=1,
            movement_mode="run",
        ),
    )["item"]
    assert item["route_preview"]["route_length"] == 1
    assert item["route_preview"]["movement_mode"] == "run"
    assert item["route_preview"]["destination_room_id"] == room_b


def test_node_api_goto_object_and_participant(tmp_path):
    routes, api_mod, identity_id, room_id = _setup_test_room(tmp_path)
    friend_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Friend")
    )["identity_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="friend-1",
            identity_id=friend_id,
            role_label="member",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, friend_id, "friend-join-goto-api"),
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_id,
        api_mod.SetParticipantPositionRequest(
            participant_id="friend-1",
            identity_id=friend_id,
            auth_proof=_login(routes, api_mod, friend_id, "friend-pos-goto-api"),
            x=9,
            y=4,
            z=1.5,
        ),
    )
    created_object = routes[(("POST",), "/objects")](
        api_mod.RegisterObjectRequest(
            owner_identity_id=identity_id,
            object_kind="beacon",
            display_name="Goto Beacon",
            room_id=room_id,
            participant_id="participant",
            auth_proof=_login(routes, api_mod, identity_id, "owner-object-create-goto-api"),
        ),
    )
    object_id = created_object["object_id"]
    routes[(("POST",), "/objects/{object_id}/position")](
        object_id,
        api_mod.SetObjectPositionRequest(
            participant_id="participant",
            identity_id=identity_id,
            auth_proof=_login(routes, api_mod, identity_id, "owner-object-pos-goto-api"),
            x=7,
            y=2,
            z=1,
        ),
    )

    object_item = routes[(("POST",), "/participants/{participant_id}/goto_object")](
        "participant",
        api_mod.GotoObjectRequest(
            identity_id=identity_id,
            auth_proof=_login(routes, api_mod, identity_id, "owner-goto-object-api"),
            object_id=object_id,
        ),
    )["item"]
    assert object_item["target"]["object_id"] == object_id
    assert object_item["route_preview"]["route_length"] == 0
    assert object_item["movement"]["status"] == "active"
    assert object_item["location"]["active_movement"]["movement_id"] == object_item["movement"]["movement_id"]

    participant_item = routes[(("POST",), "/participants/{participant_id}/goto_participant")](
        "participant",
        api_mod.GotoParticipantRequest(
            identity_id=identity_id,
            auth_proof=_login(routes, api_mod, identity_id, "owner-goto-participant-api"),
            target_participant_id="friend-1",
        ),
    )["item"]
    assert participant_item["target"]["participant_id"] == "friend-1"
    assert participant_item["route_preview"]["route_length"] == 0
    assert participant_item["movement"]["status"] == "active"
    assert participant_item["location"]["active_movement"]["movement_id"] == participant_item["movement"]["movement_id"]


def test_node_api_goto_coordinate_paths_via_portal_then_boundary(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Pathmaker")
    traveler_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Traveler")
    )["identity_id"]

    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a-goto-path-api"),
            title="Room A",
            privacy_mode="mixed",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=10,
            max_z=3,
        )
    )["room_id"]
    room_c = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-c-goto-path-api"),
            title="Room C",
            privacy_mode="mixed",
            min_x=10,
            min_y=0,
            min_z=0,
            max_x=20,
            max_y=10,
            max_z=3,
            boundary_settings={"east": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b-goto-path-api"),
            title="Room B",
            privacy_mode="mixed",
            min_x=20,
            min_y=0,
            min_z=0,
            max_x=30,
            max_y=10,
            max_z=3,
            boundary_settings={"west": {"boundary_traversal_mode": "passable"}},
        )
    )["room_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="traveler-1",
            identity_id=traveler_id,
            role_label="member",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-join-goto-path-api"),
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_a,
        api_mod.SetParticipantPositionRequest(
            participant_id="traveler-1",
            identity_id=traveler_id,
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-pos-goto-path-api"),
            x=5,
            y=5,
            z=1.5,
        ),
    )
    portal = routes[(("POST",), "/portals")](
        api_mod.CreatePortalRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-create-portal-goto-path-api"),
            shape_type="rectangle",
            access_mode="identity",
            allowed_identity_subjects=[traveler_id],
        )
    )["item"]
    routes[(("POST",), "/portal_parts/{portal_id}/place")](
        portal["source_portal_id"],
        api_mod.PlacePortalPartRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-place-a-goto-path-api"),
            room_id=room_a,
            boundary_name="east",
        ),
    )
    routes[(("POST",), "/portal_parts/{portal_id}/place")](
        portal["destination_portal_id"],
        api_mod.PlacePortalPartRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-place-c-goto-path-api"),
            room_id=room_c,
            boundary_name="west",
        ),
    )

    item = routes[(("POST",), "/participants/{participant_id}/goto_coordinate")](
        "traveler-1",
        api_mod.GotoCoordinateRequest(
            identity_id=traveler_id,
            auth_proof=_login(routes, api_mod, traveler_id, "traveler-goto-path-api"),
            x=24,
            y=5,
            z=1.5,
        ),
    )["item"]
    assert item["movement"]["status"] == "active"
    assert item["location"]["room_id"] == room_a
    assert item["route_preview"]["route_length"] == 2
    assert item["route_preview"]["steps"][0]["step_kind"] == "portal"
    assert item["location"]["active_movement"]["movement_id"] == item["movement"]["movement_id"]


def test_node_api_room_lifecycle_emits_topology_messages(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod, display_name="Surveyor")
    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-create-topology"),
            title="Topology Stream Room",
            privacy_mode="mixed",
        )
    )["room_id"]

    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="owner-1",
            identity_id=owner_id,
            role_label="owner",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, owner_id, "owner-1"),
        ),
    )
    login_id, session_token = _login_headers(routes, api_mod, owner_id, "owner-1")

    messages = routes[(("GET",), "/rooms/{room_id}/messages")](
        room_id,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    created_event = next(
        json.loads(item["body"]) for item in messages["items"]
        if item["message_kind"] == "topology"
        and json.loads(item["body"])["event_kind"] == "room.created"
    )
    assert created_event["event_kind"] == "room.created"

    routes[(("PATCH",), "/rooms/{room_id}")](
        room_id,
        api_mod.UpdateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-update-topology"),
            max_x=16,
        ),
    )
    messages = routes[(("GET",), "/rooms/{room_id}/messages")](
        room_id,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    updated_event = json.loads(messages["items"][-1]["body"])
    assert updated_event["event_kind"] == "room.updated"
    assert updated_event["payload"]["bounds"]["max_x"] == 16.0


def test_node_api_asset_authority_flow(tmp_path):
    routes, api_mod, identity_id, room_id = _setup_test_room(tmp_path)

    created_object = routes[(("POST",), "/objects")](
        api_mod.RegisterObjectRequest(
            owner_identity_id=identity_id,
            object_kind="beacon",
            display_name="Authority Beacon",
            room_id=room_id,
            participant_id="participant",
            auth_proof=_login(routes, api_mod, identity_id, "participant-authority-create"),
            state={"powered": True},
        ),
    )
    object_id = created_object["object_id"]

    inspected = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/inspect")](
        "object",
        object_id,
        api_mod.InspectAssetAuthorityRequest(
            owner_identity_id=identity_id,
            participant_id="participant",
            auth_proof=_login(routes, api_mod, identity_id, "participant-authority-inspect"),
        ),
    )
    assert inspected["item"]["ownership"]["owner_subject_id"] == identity_id
    assert inspected["item"]["possession"]["location_type"] == "room"

    control = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/control_grants")](
        "object",
        object_id,
        api_mod.GrantAssetControlRequest(
            grantor_identity_id=identity_id,
            participant_id="participant",
            auth_proof=_login(routes, api_mod, identity_id, "participant-authority-grant"),
            grantee_subject_id=identity_id,
            grantee_subject_type="canonical_identity",
            control_scope="use",
        ),
    )
    custody = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/custody")](
        "object",
        object_id,
        api_mod.CreateAssetCustodyRequest(
            owner_identity_id=identity_id,
            participant_id="participant",
            auth_proof=_login(routes, api_mod, identity_id, "participant-authority-custody"),
            custodian_subject_id="vault-api",
            custodian_subject_type="service_principal",
            beneficiary_subject_id=identity_id,
            beneficiary_subject_type="canonical_identity",
            release_condition_type="manual",
        ),
    )
    assert custody["ok"] is True

    with pytest.raises(HTTPException) as ctx:
        routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/recall")](
            "object",
            object_id,
            api_mod.RecallAssetRequest(
                owner_identity_id=identity_id,
                participant_id="participant",
                auth_proof=_login(routes, api_mod, identity_id, "participant-authority-recall-blocked"),
            ),
        )
    assert ctx.value.status_code == 400
    assert "asset_recall_blocked:custody_active" in str(ctx.value.detail)

    routes[(("POST",), "/authority/custody/{custody_id}/release")](
        custody["custody_id"],
        api_mod.ReleaseAssetCustodyRequest(
            owner_identity_id=identity_id,
            participant_id="participant",
            auth_proof=_login(routes, api_mod, identity_id, "participant-authority-release"),
            release_reason="done",
        ),
    )
    routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/recall")](
        "object",
        object_id,
        api_mod.RecallAssetRequest(
            owner_identity_id=identity_id,
            participant_id="participant",
            auth_proof=_login(routes, api_mod, identity_id, "participant-authority-recall"),
        ),
    )
    routes[(("POST",), "/authority/control_grants/{control_grant_id}/revoke")](
        control["control_grant_id"],
        api_mod.RevokeAssetControlRequest(
            owner_identity_id=identity_id,
            participant_id="participant",
            auth_proof=_login(routes, api_mod, identity_id, "participant-authority-revoke"),
            revocation_reason="cleanup",
        ),
    )
    final_state = routes[(("POST",), "/authority/assets/{asset_class}/{asset_id}/inspect")](
        "object",
        object_id,
        api_mod.InspectAssetAuthorityRequest(
            owner_identity_id=identity_id,
            participant_id="participant",
            auth_proof=_login(routes, api_mod, identity_id, "participant-authority-inspect-final"),
        ),
    )
    assert final_state["item"]["possession"]["location_type"] == "owner_inventory"
    assert final_state["item"]["custody"] is None
    assert final_state["item"]["control_grants"] == []


def test_node_api_exposes_manifest_features_and_plugins(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    config_path = _write_config(tmp_path)
    plugin_dir = tmp_path / "sprawl_home" / "plugins" / "manifests"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    (plugin_dir / "voice.json").write_text(
        json.dumps(
            {
                "plugin_id": "voice",
                "display_name": "Voice",
                "creator_identity_id": "creator-1",
                "subscribable_features": ["plugin:voice/audio"],
            }
        ),
        encoding="utf-8",
    )
    app = api_mod.create_app(config_path)
    routes = _route_map(app)

    plugins = routes[(("GET",), "/plugins")]()
    features = routes[(("GET",), "/features")]()
    manifest = routes[(("GET",), "/manifest")]()

    assert plugins["items"][0]["plugin_id"] == "voice"
    assert any(item["feature_channel"] == "room_presence" for item in features["items"])
    assert any(item["feature_channel"] == "plugin:voice/audio" for item in manifest["features"])
    assert manifest["node"]["display_name"] == "API Test Node"
    assert manifest["node"]["movement_settings"]["walk_speed_limit_mps"] == 1.5
    assert manifest["node"]["movement_settings"]["run_speed_limit_mps"] == 4.0


def test_node_api_permission_filters_manifest_for_authenticated_identity(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    config_path = _write_config(tmp_path)
    app = api_mod.create_app(config_path)
    routes = _route_map(app)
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
                "subscribable_features": [{"feature_channel": "plugin:voice/audio"}],
            }
        ),
        encoding="utf-8",
    )

    plain_identity = routes[(("POST",), "/identities/ensure")](api_mod.EnsureIdentityRequest(display_name="Plain"))[
        "identity_id"
    ]
    voice_identity = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Voice", metadata={"groups": ["voice"]})
    )["identity_id"]

    plain_issue = routes[(("POST",), "/logins/challenge")](
        api_mod.IssueLoginRequest(identity_id=plain_identity, session_binding="plain", session_binding_kind="test")
    )
    plain_login = routes[(("POST",), "/logins/{login_id}/complete")](
        plain_issue["login_id"],
        api_mod.CompleteLoginRequest(
            challenge_signed=_signed_challenge(routes, plain_identity, plain_issue),
        ),
    )
    voice_issue = routes[(("POST",), "/logins/challenge")](
        api_mod.IssueLoginRequest(identity_id=voice_identity, session_binding="voice", session_binding_kind="test")
    )
    voice_login = routes[(("POST",), "/logins/{login_id}/complete")](
        voice_issue["login_id"],
        api_mod.CompleteLoginRequest(
            challenge_signed=_signed_challenge(routes, voice_identity, voice_issue),
        ),
    )

    anonymous_manifest = routes[(("GET",), "/manifest")]()
    plain_manifest = routes[(("GET",), "/manifest")](
        plain_login["login_id"],
        plain_login["session_token"],
    )
    voice_manifest = routes[(("GET",), "/manifest")](
        voice_login["login_id"],
        voice_login["session_token"],
    )

    assert not any(item["plugin_id"] == "voice-chat" for item in anonymous_manifest["plugins"])
    assert not any(item["plugin_id"] == "voice-chat" for item in plain_manifest["plugins"])
    assert any(item["plugin_id"] == "voice-chat" for item in voice_manifest["plugins"])


def test_node_api_movement_settings_support_node_identity_and_group_overrides(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, group_id = _setup_governance(routes, api_mod, display_name="Governor")
    runner_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Runner")
    )["identity_id"]
    second_group_id = routes[(("POST",), "/groups")](
        api_mod.CreateGroupRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-second-group"),
            display_name="Slow Zombies",
        )
    )["item"]["group_id"]

    routes[(("POST",), "/groups/{group_id}/members")](
        group_id,
        api_mod.AddGroupMemberRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-add-runner-main-group"),
            member_identity_id=runner_id,
            membership_state="invited",
        ),
    )
    routes[(("POST",), "/groups/{group_id}/members")](
        second_group_id,
        api_mod.AddGroupMemberRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-add-runner-second-group"),
            member_identity_id=runner_id,
            membership_state="invited",
        ),
    )
    routes[(("POST",), "/groups/{group_id}/invitations/accept")](
        group_id,
        api_mod.GroupInvitationDecisionRequest(
            identity_id=runner_id,
            participant_id="runner-1",
            auth_proof=_login(routes, api_mod, runner_id, "runner-accept-main-group"),
        ),
    )
    routes[(("POST",), "/groups/{group_id}/invitations/accept")](
        second_group_id,
        api_mod.GroupInvitationDecisionRequest(
            identity_id=runner_id,
            participant_id="runner-1",
            auth_proof=_login(routes, api_mod, runner_id, "runner-accept-second-group"),
        ),
    )

    settings = routes[(("POST",), "/node/settings/movement")](
        api_mod.SetNodeMovementSettingsRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-node-movement"),
            walk_speed_limit_mps=2.0,
            run_speed_limit_mps=5.0,
        )
    )["item"]
    assert settings["movement_settings"]["walk_speed_limit_mps"] == 2.0
    assert settings["movement_settings"]["run_speed_limit_mps"] == 5.0

    routes[(("POST",), "/node/settings/movement/group")](
        api_mod.SetGroupMovementPolicyRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-main-group-movement"),
            group_id=group_id,
            walk_speed_limit_mps=1.2,
            run_speed_limit_mps=2.8,
        )
    )
    routes[(("POST",), "/node/settings/movement/group")](
        api_mod.SetGroupMovementPolicyRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-second-group-movement"),
            group_id=second_group_id,
            walk_speed_limit_mps=0.8,
            run_speed_limit_mps=2.0,
        )
    )

    group_effective = routes[(("POST",), "/node/settings/movement/effective")](
        api_mod.InspectEffectiveMovementSettingsRequest(
            identity_id=runner_id,
            participant_id="runner-1",
            auth_proof=_login(routes, api_mod, runner_id, "runner-effective-group"),
        )
    )["item"]
    assert group_effective["effective_movement_settings"]["walk_speed_limit_mps"] == 0.8
    assert group_effective["effective_movement_settings"]["run_speed_limit_mps"] == 2.0

    identity_policy = routes[(("POST",), "/node/settings/movement/identity")](
        api_mod.SetIdentityMovementPolicyRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-identity-movement"),
            target_identity_id=runner_id,
            walk_speed_limit_mps=0.5,
            run_speed_limit_mps=1.0,
        )
    )["item"]
    assert identity_policy["subject_kind"] == "identity"

    identity_effective = routes[(("POST",), "/node/settings/movement/effective")](
        api_mod.InspectEffectiveMovementSettingsRequest(
            identity_id=runner_id,
            participant_id="runner-1",
            auth_proof=_login(routes, api_mod, runner_id, "runner-effective-identity"),
        )
    )["item"]
    assert identity_effective["effective_movement_settings"]["walk_speed_limit_mps"] == 0.5
    assert identity_effective["effective_movement_settings"]["run_speed_limit_mps"] == 1.0

    fetched_settings = routes[(("GET",), "/node/settings")]()["item"]
    assert fetched_settings["movement_settings"]["walk_speed_limit_mps"] == 2.0
    assert fetched_settings["movement_settings"]["run_speed_limit_mps"] == 5.0


def test_node_api_exposes_default_entry_target_status(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    runtime = app.state.runtime

    room_id = runtime.ensure_default_public_room()
    room = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    object.__setattr__(
        runtime.config,
        "default_entry_target",
        {
            "node_id": runtime.config.node_id,
            "room_id": room_id,
            "position": {
                "x": room["min_x"] + 1.0,
                "y": room["min_y"] + 1.0,
                "z": room["min_z"] + 1.0,
            },
            "public": True,
            "accepts_directory_arrivals": True,
        },
    )

    payload = routes[(("GET",), "/node/default_entry_target")]()

    assert payload["ok"] is True
    assert payload["item"]["default_entry_target"]["room_id"] == room_id
    assert payload["item"]["default_entry_target_validation"]["valid"] is True
    assert payload["item"]["directory_listing_eligible"] is True


def test_node_api_participant_position_enforces_speed_limit(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, group_id = _setup_governance(routes, api_mod, display_name="Governor")
    runner_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Runner")
    )["identity_id"]
    routes[(("POST",), "/groups/{group_id}/members")](
        group_id,
        api_mod.AddGroupMemberRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-invite-runner-speed"),
            member_identity_id=runner_id,
            membership_state="invited",
        ),
    )
    routes[(("POST",), "/groups/{group_id}/invitations/accept")](
        group_id,
        api_mod.GroupInvitationDecisionRequest(
            identity_id=runner_id,
            participant_id="runner-1",
            auth_proof=_login(routes, api_mod, runner_id, "runner-accept-speed"),
        ),
    )
    routes[(("POST",), "/node/settings/movement/group")](
        api_mod.SetGroupMovementPolicyRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-group-speed"),
            group_id=group_id,
            walk_speed_limit_mps=0.8,
            run_speed_limit_mps=2.0,
        )
    )
    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-speed"),
            title="Speed Room",
            privacy_mode="mixed",
        )
    )["room_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="runner-1",
            identity_id=runner_id,
            role_label="runner",
            transport_kind="api_session",
            auth_proof=_login(routes, api_mod, runner_id, "runner-join-speed"),
        ),
    )

    with pytest.raises(HTTPException, match="movement_speed_limit_exceeded:walk"):
        routes[(("POST",), "/rooms/{room_id}/positions/participants")](
            room_id,
            api_mod.SetParticipantPositionRequest(
                participant_id="runner-1",
                identity_id=runner_id,
                auth_proof=_login(routes, api_mod, runner_id, "runner-too-fast-walk"),
                x=1,
                y=1,
                z=1,
                vx=1.0,
            ),
        )

    ok = routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_id,
        api_mod.SetParticipantPositionRequest(
            participant_id="runner-1",
            identity_id=runner_id,
            auth_proof=_login(routes, api_mod, runner_id, "runner-valid-run"),
            x=1,
            y=1,
            z=1,
            movement_mode="run",
            vx=1.5,
        ),
    )
    assert ok["ok"] is True

    location = routes[(("POST",), "/participants/{participant_id}/location")](
        "runner-1",
        api_mod.InspectParticipantLocationRequest(
            identity_id=runner_id,
            auth_proof=_login(routes, api_mod, runner_id, "runner-inspect-speed"),
        ),
    )["item"]
    assert location["position"]["metadata"]["movement_mode"] == "run"
    assert location["position"]["metadata"]["effective_speed_limit_mps"] == 2.0


def test_room_messages_endpoint_requires_subscription_header(tmp_path):
    routes, api_mod, identity_id, room_id = _setup_test_room(tmp_path)
    login_id, session_token = _login_headers(routes, api_mod, identity_id, "participant")
    with pytest.raises(HTTPException) as ctx:
        routes[(("GET",), "/rooms/{room_id}/messages")](
            room_id,
            None,
            login_id,
            session_token,
        )
    assert ctx.value.status_code == 403
    assert "subscription_required:room_messages" in ctx.value.detail

    response = routes[(("GET",), "/rooms/{room_id}/messages")](
        room_id,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    assert response["items"]
    recent_response = routes[(("GET",), "/rooms/{room_id}/messages")](
        room_id,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
        since=response["items"][0]["timestamp"],
        limit=1,
    )
    assert len(recent_response["items"]) <= 1


def test_room_state_endpoints_require_authenticated_viewer(tmp_path):
    routes, api_mod, identity_id, room_id = _setup_test_room(tmp_path)
    with pytest.raises(HTTPException) as ctx:
        routes[(("GET",), "/rooms/{room_id}/messages")](
            room_id,
            "room_messages",
            None,
            None,
        )
    assert ctx.value.status_code == 401
    assert ctx.value.detail == "authentication_required"


def test_room_messages_endpoint_requires_confirmed_room_visibility(tmp_path):
    routes, api_mod, identity_id, room_id = _setup_test_room(tmp_path)
    other_room = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-other-room"),
            title="Other Room",
            privacy_mode="mixed",
            min_x=20.0,
            max_x=30.0,
        )
    )["room_id"]
    viewer_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Viewer")
    )["identity_id"]
    viewer_join_auth = _login(routes, api_mod, viewer_id, "viewer-1")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="viewer-1",
            identity_id=viewer_id,
            role_label="viewer",
            transport_kind="api",
            auth_proof=viewer_join_auth,
        ),
    )
    login_id, session_token = _headers_from_auth_proof(viewer_join_auth)

    with pytest.raises(HTTPException) as ctx:
        routes[(("GET",), "/rooms/{room_id}/messages")](
            other_room,
            "room_messages",
            login_id,
            session_token,
        )
    assert ctx.value.status_code == 409
    assert ctx.value.detail == f"room_visibility_not_confirmed:{other_room}"


def test_room_messages_start_at_now_returns_a_fixed_boundary(tmp_path):
    routes, _api_mod, identity_id, room_id = _setup_test_room(tmp_path)
    login_id, session_token = _login_headers(routes, _api_mod, identity_id, "participant")
    started = routes[(("GET",), "/rooms/{room_id}/messages")](
        room_id,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
        start_at_now=True,
    )
    assert started["items"] == []
    assert started["has_more"] is False
    assert started["next_cursor"]["message_id"]


def test_node_presence_endpoint_requires_authenticated_viewer(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    with pytest.raises(HTTPException) as ctx:
        routes[(("GET",), "/node/presence")](
            None,
            None,
        )
    assert ctx.value.status_code == 401
    assert ctx.value.detail == "authentication_required"


def test_node_presence_endpoint_hides_room_detail_for_ordinary_participant(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod)
    viewer_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Viewer")
    )["identity_id"]
    peer_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Peer")
    )["identity_id"]
    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a"),
            title="Room A",
            privacy_mode="mixed",
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b"),
            title="Room B",
            privacy_mode="mixed",
            min_x=20.0,
            max_x=30.0,
        )
    )["room_id"]
    viewer_auth = _login(routes, api_mod, viewer_id, "viewer-1")
    viewer_login_id, viewer_session_token = _headers_from_auth_proof(viewer_auth)
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="viewer-1",
            identity_id=viewer_id,
            role_label="viewer",
            transport_kind="api",
            auth_proof=viewer_auth,
        ),
    )
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_b,
        api_mod.JoinRoomRequest(
            participant_id="peer-1",
            identity_id=peer_id,
            role_label="peer",
            transport_kind="api",
            auth_proof=_login(routes, api_mod, peer_id, "peer-1"),
        ),
    )

    result = routes[(("GET",), "/node/presence")](
        viewer_login_id,
        viewer_session_token,
    )
    assert result["item"]["viewer_visibility_mode"] == "participant"
    peer_entry = next(item for item in result["item"]["items"] if item["participant_id"] == "peer-1")
    assert "current_room_id" not in peer_entry
    assert "position" not in peer_entry


def test_node_presence_endpoint_shows_room_detail_for_moderator(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod)
    room_a = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-a"),
            title="Room A",
            privacy_mode="mixed",
        )
    )["room_id"]
    room_b = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-room-b"),
            title="Room B",
            privacy_mode="mixed",
            min_x=20.0,
            max_x=30.0,
        )
    )["room_id"]
    owner_auth = _login(routes, api_mod, owner_id, "owner-1")
    owner_login_id, owner_session_token = _headers_from_auth_proof(owner_auth)
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_a,
        api_mod.JoinRoomRequest(
            participant_id="owner-1",
            identity_id=owner_id,
            role_label="owner",
            transport_kind="api",
            auth_proof=owner_auth,
        ),
    )
    peer_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Peer")
    )["identity_id"]
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_b,
        api_mod.JoinRoomRequest(
            participant_id="peer-1",
            identity_id=peer_id,
            role_label="peer",
            transport_kind="api",
            auth_proof=_login(routes, api_mod, peer_id, "peer-1"),
        ),
    )

    result = routes[(("GET",), "/node/presence")](
        owner_login_id,
        owner_session_token,
    )
    assert result["item"]["viewer_visibility_mode"] == "moderation"
    peer_entry = next(item for item in result["item"]["items"] if item["participant_id"] == "peer-1")
    assert peer_entry["current_room_id"] == room_b


def test_node_presence_validation_report_endpoint_records_report(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod)
    identity_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Viewer")
    )["identity_id"]
    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-create-room"),
            title="Room A",
            privacy_mode="mixed",
        )
    )["room_id"]
    auth = _login(routes, api_mod, identity_id, "viewer-join")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="viewer-1",
            identity_id=identity_id,
            role_label="viewer",
            transport_kind="api",
            auth_proof=auth,
        ),
    )

    result = routes[(("POST",), "/node/presence/validation_reports")](
        api_mod.CreatePresenceValidationReportRequest(
            identity_id=identity_id,
            participant_id="viewer-1",
            auth_proof=_login(routes, api_mod, identity_id, "viewer-report"),
            mismatch_kind="presence_hash_mismatch",
            node_presence_nonce="abc",
            node_presence_hash="def",
            locally_computed_presence_nonce="abc",
            locally_computed_presence_hash="ghi",
            participant_count=2,
            grace_window_ms=2000,
            details={"warning": "confirmed"},
        )
    )
    assert result["ok"] is True
    runtime = routes["__app__"].state.runtime
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT mismatch_kind FROM presence_validation_reports WHERE report_id = ?",
            (result["item"]["report_id"],),
        ).fetchone()
    assert row is not None
    assert row[0] == "presence_hash_mismatch"


def test_node_presence_witness_endpoint_advances_confidence(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, _group_id = _setup_governance(routes, api_mod)
    viewer_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Viewer")
    )["identity_id"]
    peer_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Peer")
    )["identity_id"]
    room_id = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-create-room"),
            title="Room A",
            privacy_mode="mixed",
        )
    )["room_id"]
    viewer_auth = _login(routes, api_mod, viewer_id, "viewer-join")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="viewer-1",
            identity_id=viewer_id,
            role_label="viewer",
            transport_kind="api",
            auth_proof=viewer_auth,
        ),
    )
    viewer_login_id, viewer_session_token = _login_headers(routes, api_mod, viewer_id, "viewer-1")
    peer_auth = _login(routes, api_mod, peer_id, "peer-join")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="peer-1",
            identity_id=peer_id,
            role_label="peer",
            transport_kind="api",
            auth_proof=peer_auth,
        ),
    )
    initial = routes[(("GET",), "/node/presence")](
        viewer_login_id,
        viewer_session_token,
    )["item"]
    assert initial["confidence_state"] == "published"
    routes[(("POST",), "/node/presence/witness")](
        api_mod.CreateNodePresenceWitnessRequest(
            identity_id=peer_id,
            participant_id="peer-1",
            auth_proof=_login(routes, api_mod, peer_id, "peer-witness"),
            presence_nonce=str(initial["presence_nonce"]),
            presence_hash=str(initial["presence_hash"]),
            participant_count=int(initial["participant_count"]),
        )
    )
    after = routes[(("GET",), "/node/presence")](
        viewer_login_id,
        viewer_session_token,
    )["item"]
    assert after["other_witness_count"] == 1
    assert after["confidence_state"] == "all_visible_validated"


def test_direct_message_routes_stay_closed(tmp_path):
    routes, api_mod, identity_id, room_id = _setup_test_room(tmp_path)
    with pytest.raises(HTTPException) as posted:
        routes[(("POST",), "/rooms/{room_id}/direct_messages")](
            room_id,
            api_mod.DirectMessageRequest(
                sender_participant_id="participant",
                sender_identity_id=identity_id,
                recipient_participant_id="participant",
                auth_proof=_login(routes, api_mod, identity_id, "participant-dm"),
                body_encrypted="room-secret-phrase",
            ),
        )
    assert posted.value.status_code == 400
    assert posted.value.detail == "direct_messages_not_on_nodes"
    with pytest.raises(HTTPException) as queried:
        routes[(("POST",), "/rooms/{room_id}/direct_messages/query")](
            room_id,
            api_mod.DirectMessageQueryRequest(
                participant_id="participant",
                identity_id=identity_id,
                auth_proof=_login(routes, api_mod, identity_id, "participant"),
            ),
            x_sprawl_subscriptions="direct_messages",
        )
    assert queried.value.status_code == 400
    assert queried.value.detail == "direct_messages_not_on_nodes"


def _relay_envelope(runtime, payload: dict) -> str:
    import base64
    import json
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


def _relay_get(routes, api_mod, runtime, path: str, headers: dict, packet_id: str) -> dict:
    from datetime import UTC, datetime, timedelta

    object.__setattr__(runtime.config, "relay_mode", "direct_allowed")
    ciphertext = _relay_envelope(
        runtime,
        {"method": "GET", "path": path, "body": None, "headers": headers},
    )
    return routes[(("POST",), "/relay/ingress")](
        api_mod.RelayIngressRequest(
            relay_id="33333333-3333-3333-3333-333333333333",
            relay_session_id="44444444-4444-4444-4444-444444444444",
            packet_id=packet_id,
            receipt_nonce=packet_id + "-nonce",
            client_mode="single_hop",
            envelope_ciphertext=ciphertext,
            expires_at=(datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
            byte_count=len(ciphertext),
        )
    )


def test_commerce_read_requires_session_on_http_and_relay(tmp_path):
    from urllib.parse import urlencode

    from fastapi.testclient import TestClient

    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    runtime = app.state.runtime
    alice_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Alice Read")
    )["identity_id"]
    bob_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Bob Read")
    )["identity_id"]
    login_id, session_token = _login_headers(routes, api_mod, alice_id, "alice-read-session")
    session_headers = {
        "X-Sprawl-Login-Id": login_id,
        "X-Sprawl-Session-Token": session_token,
        "X-Sprawl-Subscriptions": "commerce",
    }

    client = TestClient(app)
    missing = client.get("/commerce/accounts", headers={"X-Sprawl-Subscriptions": "commerce"})
    assert missing.status_code == 401
    assert missing.json()["detail"] == "authentication_required"
    own = client.get("/commerce/accounts", headers=session_headers)
    assert own.status_code == 400
    assert own.json()["detail"] == "retired_ledger"
    foreign = client.get(
        "/commerce/accounts",
        headers=session_headers,
        params={"owner_identity_id": bob_id},
    )
    assert foreign.status_code == 400
    assert foreign.json()["detail"] == "identity_mismatch"
    with pytest.raises(HTTPException) as opened:
        routes[(("POST",), "/commerce/accounts")](
            api_mod.EnsureCommerceAccountRequest(
                owner_identity_id=alice_id,
                participant_id="alice-read",
                auth_proof=_login(routes, api_mod, alice_id, "alice-read-credit"),
                asset_code="CREDIT",
            )
        )
    assert opened.value.status_code == 400
    assert opened.value.detail == "retired_ledger"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0
    with pytest.raises(HTTPException) as relay_anon:
        _relay_get(
            routes,
            api_mod,
            runtime,
            "/commerce/transfers",
            {"X-Sprawl-Subscriptions": "commerce"},
            "commerce-anon",
        )
    assert relay_anon.value.status_code == 401
    assert relay_anon.value.detail == "authentication_required"




def test_bridge_http_stays_closed_until_configured_and_lists_only_the_viewer(tmp_path):
    from fastapi.testclient import TestClient

    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    runtime = app.state.runtime
    alice_id = routes[("POST",), "/identities/ensure"](
        api_mod.EnsureIdentityRequest(display_name="Alice Bridge")
    )["identity_id"]
    bob_id = routes[("POST",), "/identities/ensure"](
        api_mod.EnsureIdentityRequest(display_name="Bob Bridge")
    )["identity_id"]
    login_id, session_token = _login_headers(routes, api_mod, alice_id, "alice-bridge-session")
    session_headers = {
        "X-Sprawl-Login-Id": login_id,
        "X-Sprawl-Session-Token": session_token,
    }
    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200
    assert "bridge_enabled" not in health.json()
    missing = client.get("/commerce/bridge/deposit-instructions")
    assert missing.status_code == 401
    assert missing.json()["detail"] == "authentication_required"
    closed = client.get("/commerce/bridge/deposit-instructions", headers=session_headers)
    assert closed.status_code == 400
    assert closed.json()["detail"] == "bridge_not_configured"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO commerce_accounts (
                account_id, owner_identity_id, asset_code, balance, status,
                created_at, updated_at, metadata_json
            ) VALUES ('mesh-http', ?, 'MESH', '4', 'active', '2026-10-02T00:00:00+00:00', '2026-10-02T00:00:00+00:00', '{}')
            """,
            (alice_id,),
        )
        conn.commit()
    before = client.post(
        "/commerce/bridge/withdrawals",
        json={
            "participant_id": "alice-bridge",
            "auth_proof": _login(routes, api_mod, alice_id, "alice-bridge-early"),
            "amount": "1",
            "destination_ref": "11111111111111111111111111111111",
            "client_request_id": "http-1",
        },
    )
    assert before.status_code == 400
    assert before.json()["detail"] == "bridge_not_configured"
    closed_wrap = client.post(
        "/commerce/bridge/wraps",
        json={
            "participant_id": "alice-bridge",
            "auth_proof": _login(routes, api_mod, alice_id, "alice-bridge-wrap-early"),
            "item_id": "item-http",
            "wrap_class": "solana_nft",
            "client_request_id": "wrap-http-early",
        },
    )
    assert closed_wrap.status_code == 400
    assert closed_wrap.json()["detail"] == "bridge_not_configured"
    with pytest.raises(HTTPException) as relay_closed:
        _relay_get(
            routes,
            api_mod,
            runtime,
            "/commerce/bridge/deposit-instructions",
            session_headers,
            "bridge-closed",
        )
    assert relay_closed.value.status_code == 400
    assert relay_closed.value.detail == "bridge_not_configured"

    object.__setattr__(runtime.config, "bridge_solana_enabled", True)
    object.__setattr__(runtime.config, "bridge_cluster", "devnet")
    object.__setattr__(runtime.config, "bridge_mint", "MeshMintPlaceholderValue")
    object.__setattr__(runtime.config, "bridge_deposit_address", "MeshDepositPlaceholderValue")
    object.__setattr__(runtime.config, "bridge_asset_code", "MESH")
    object.__setattr__(runtime.config, "bridge_commitment", "finalized")
    object.__setattr__(runtime.config, "bridge_mint_decimals", 9)
    object.__setattr__(runtime.config, "bridge_custodian_subject_id", "custodian-1")
    opened = client.get("/commerce/bridge/deposit-instructions", headers=session_headers)
    assert opened.status_code == 200
    body = opened.json()
    assert body["memo"] == alice_id
    assert body["asset_code"] == "MESH"
    assert body["commitment"] == "finalized"
    assert "custodian_subject_id" not in body
    posted = client.post(
        "/commerce/bridge/withdrawals",
        json={
            "participant_id": "alice-bridge",
            "auth_proof": _login(routes, api_mod, alice_id, "alice-bridge-post"),
            "amount": "1",
            "destination_ref": "11111111111111111111111111111111",
            "client_request_id": "http-1",
        },
    )
    assert posted.status_code == 200
    withdrawal_id = posted.json()["withdrawal_id"]
    own = client.get("/commerce/bridge/withdrawals", headers=session_headers)
    assert own.status_code == 200
    assert [item["withdrawal_id"] for item in own.json()["items"]] == [withdrawal_id]
    assert "signed_tx" not in own.json()["items"][0]
    bob_login, bob_token = _login_headers(routes, api_mod, bob_id, "bob-bridge-session")
    peer = client.get(
        "/commerce/bridge/withdrawals",
        headers={
            "X-Sprawl-Login-Id": bob_login,
            "X-Sprawl-Session-Token": bob_token,
        },
    )
    assert peer.status_code == 200
    assert peer.json()["items"] == []
    health_on = client.get("/health")
    assert health_on.json()["bridge_enabled"] is True
    assert health_on.json()["bridge_withdrawals_sent"] == 0
    assert "rpc" not in health_on.json()
    anonymous = client.get("/commerce/bridge/events")
    assert anonymous.status_code == 401
    events = client.get("/commerce/bridge/events", headers=session_headers)
    assert events.status_code == 200
    assert [item["event_kind"] for item in events.json()["items"]] == ["bridge.withdrawal_requested"]
    assert events.json()["items"][0]["record_id"] == withdrawal_id
    assert events.json()["items"][0]["payload"]["status"] == "withdrawal_approved"
    assert "signed_tx" not in events.json()["items"][0]["payload"]
    peer_events = client.get(
        "/commerce/bridge/events",
        headers={
            "X-Sprawl-Login-Id": bob_login,
            "X-Sprawl-Session-Token": bob_token,
        },
    )
    assert peer_events.status_code == 200
    assert peer_events.json()["items"] == []
    relay_events = _relay_get(
        routes,
        api_mod,
        runtime,
        "/commerce/bridge/events",
        session_headers,
        "bridge-events",
    )
    assert relay_events["response"]["items"][0]["event_kind"] == "bridge.withdrawal_requested"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO asset_ownership_records (
                ownership_id, asset_class, asset_id, owner_subject_id, owner_subject_type,
                status, acquired_via_event_id, acquired_at, ended_at,
                transfer_restrictions_json, metadata_json
            ) VALUES (?, 'item_instance', 'item-http', ?, 'canonical_identity', 'active', NULL, ?, NULL, '{}', '{}')
            """,
            (str(uuid.uuid4()), alice_id, "2026-10-02T16:00:00+00:00"),
        )
        conn.execute(
            """
            INSERT INTO asset_possession_records (
                possession_id, asset_class, asset_id, possessor_subject_id, possessor_subject_type,
                location_type, location_ref, status, effective_from, effective_until, metadata_json
            ) VALUES (?, 'item_instance', 'item-http', ?, 'canonical_identity', 'owner_inventory', ?, 'present', ?, NULL, '{}')
            """,
            (str(uuid.uuid4()), alice_id, alice_id, "2026-10-02T16:00:00+00:00"),
        )
    anonymous_wraps = client.get("/commerce/bridge/wraps")
    assert anonymous_wraps.status_code == 401
    posted_wrap = client.post(
        "/commerce/bridge/wraps",
        json={
            "participant_id": "alice-bridge",
            "auth_proof": _login(routes, api_mod, alice_id, "alice-bridge-wrap"),
            "item_id": "item-http",
            "wrap_class": "solana_nft",
            "client_request_id": "wrap-http",
        },
    )
    assert posted_wrap.status_code == 200
    wrap_id = posted_wrap.json()["wrap_id"]
    own_wraps = client.get("/commerce/bridge/wraps", headers=session_headers)
    assert [item["wrap_id"] for item in own_wraps.json()["items"]] == [wrap_id]
    assert own_wraps.json()["items"][0]["status"] == "wrap_custody_opened"
    peer_wraps = client.get(
        "/commerce/bridge/wraps",
        headers={
            "X-Sprawl-Login-Id": bob_login,
            "X-Sprawl-Session-Token": bob_token,
        },
    )
    assert peer_wraps.json()["items"] == []
    relay_wraps = _relay_get(
        routes,
        api_mod,
        runtime,
        "/commerce/bridge/wraps",
        session_headers,
        "bridge-wraps",
    )
    assert relay_wraps["response"]["items"][0]["wrap_id"] == wrap_id


def test_relay_ingress_refuses_mode_none_and_a_short_join_path(tmp_path):
    from datetime import UTC, datetime, timedelta

    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    runtime = app.state.runtime
    expires = (datetime.now(UTC) + timedelta(minutes=5)).isoformat()
    with pytest.raises(HTTPException) as closed:
        routes[(("POST",), "/relay/ingress")](
            api_mod.RelayIngressRequest(
                relay_id="33333333-3333-3333-3333-333333333333",
                relay_session_id="44444444-4444-4444-4444-444444444444",
                packet_id="relay-off",
                receipt_nonce="relay-off-nonce",
                client_mode="single_hop",
                envelope_ciphertext="not-an-envelope",
                expires_at=expires,
                byte_count=1,
            )
        )
    assert closed.value.status_code == 400
    assert closed.value.detail == "relay_not_enabled"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM relay_ingress_packets").fetchone()[0] == 0

    object.__setattr__(runtime.config, "relay_mode", "direct_allowed")
    for index, path in enumerate(
        (
            "/rooms/join_requests/allow",
            "/rooms/join_requests/deny",
            "/rooms/x/join_requests/allow",
            "/rooms/x/join_requests/deny",
        )
    ):
        ciphertext = _relay_envelope(
            runtime,
            {"method": "POST", "path": path, "body": {}, "headers": None},
        )
        with pytest.raises(HTTPException) as refused:
            routes[(("POST",), "/relay/ingress")](
                api_mod.RelayIngressRequest(
                    relay_id="33333333-3333-3333-3333-333333333333",
                    relay_session_id="44444444-4444-4444-4444-444444444444",
                    packet_id=f"short-{index}",
                    receipt_nonce=f"short-{index}-nonce",
                    client_mode="single_hop",
                    envelope_ciphertext=ciphertext,
                    expires_at=expires,
                    byte_count=len(ciphertext),
                )
            )
        assert refused.value.status_code == 400
        assert refused.value.detail == f"relay_path_not_supported:POST:{path}"


def test_node_owner_toggle_controls_resident_local_group_creation(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    runtime = app.state.runtime

    owner_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Node Owner")
    )["identity_id"]
    visitor_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Visitor")
    )["identity_id"]
    object.__setattr__(runtime.config, "registry_owner_identity_id", owner_id)

    # Default on an owned node: owner-only for local groups
    owner_policy = routes[(("POST",), "/groups/local-policy")](
        api_mod.StatusLineRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-pol-1"),
        )
    )["item"]
    assert owner_policy == {"allow_resident_local_groups": False, "can_edit": True, "can_create": True}

    visitor_policy = routes[(("POST",), "/groups/local-policy")](
        api_mod.StatusLineRequest(
            identity_id=visitor_id,
            participant_id="visitor-1",
            auth_proof=_login(routes, api_mod, visitor_id, "visitor-pol-1"),
        )
    )["item"]
    assert visitor_policy == {"allow_resident_local_groups": False, "can_edit": False, "can_create": False}

    # Owner can always create a local group
    created_by_owner = routes[(("POST",), "/groups")](
        api_mod.CreateGroupRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-create-1"),
            display_name="Owner Group",
        )
    )
    assert created_by_owner["ok"] is True

    # Visitor is blocked with 403 while toggle is off
    with pytest.raises(HTTPException) as blocked:
        routes[(("POST",), "/groups")](
            api_mod.CreateGroupRequest(
                identity_id=visitor_id,
                participant_id="visitor-1",
                auth_proof=_login(routes, api_mod, visitor_id, "visitor-create-1"),
                display_name="Visitor Group",
            )
        )
    assert blocked.value.status_code == 403
    assert blocked.value.detail == "local_group_creation_disabled"

    # Visitor cannot flip the toggle
    with pytest.raises(HTTPException) as denied_toggle:
        routes[(("POST",), "/groups/local-policy/enabled")](
            api_mod.SetStatusEnabledRequest(
                identity_id=visitor_id,
                participant_id="visitor-1",
                auth_proof=_login(routes, api_mod, visitor_id, "visitor-toggle-1"),
                enabled=True,
            )
        )
    assert denied_toggle.value.status_code == 403
    assert denied_toggle.value.detail == "local_groups_policy_forbidden"

    # Owner flips toggle ON -> visitor can now create local groups
    toggled_on = routes[(("POST",), "/groups/local-policy/enabled")](
        api_mod.SetStatusEnabledRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-toggle-on"),
            enabled=True,
        )
    )["item"]
    assert toggled_on["allow_resident_local_groups"] is True

    created_by_visitor = routes[(("POST",), "/groups")](
        api_mod.CreateGroupRequest(
            identity_id=visitor_id,
            participant_id="visitor-1",
            auth_proof=_login(routes, api_mod, visitor_id, "visitor-create-2"),
            display_name="Visitor Group",
        )
    )
    assert created_by_visitor["ok"] is True

    # Owner flips toggle OFF -> visitor is blocked again
    toggled_off = routes[(("POST",), "/groups/local-policy/enabled")](
        api_mod.SetStatusEnabledRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-toggle-off"),
            enabled=False,
        )
    )["item"]
    assert toggled_off["allow_resident_local_groups"] is False
    with pytest.raises(HTTPException) as blocked_again:
        routes[(("POST",), "/groups")](
            api_mod.CreateGroupRequest(
                identity_id=visitor_id,
                participant_id="visitor-1",
                auth_proof=_login(routes, api_mod, visitor_id, "visitor-create-3"),
                display_name="Visitor Group 2",
            )
        )
    assert blocked_again.value.status_code == 403
    assert blocked_again.value.detail == "local_group_creation_disabled"


def test_node_api_get_group_member_count_counts_every_membership_state(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)

    owner_id, group_id = _setup_governance(routes, api_mod, display_name="Architect")
    member_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Invitee")
    )["identity_id"]
    routes[(("POST",), "/groups/{group_id}/members")](
        group_id,
        api_mod.AddGroupMemberRequest(
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, owner_id, "owner-invite-count"),
            member_identity_id=member_id,
            membership_state="invited",
        ),
    )
    owner_login_id, owner_token = _login_headers(routes, api_mod, owner_id, "owner-group-count")

    def member_count() -> int:
        return routes[(("GET",), "/groups/{group_id}")](
            group_id,
            x_sprawl_login_id=owner_login_id,
            x_sprawl_session_token=owner_token,
        )["item"]["member_count"]

    # member_count is a raw COUNT over group_memberships: every row counts, whatever its
    # state. That matches the old len(list_group_members()) count, which never filtered
    # by membership_state - invited/suspended/removed rows were always included.
    assert member_count() == 2
    runtime = routes["__app__"].state.runtime
    for state in ("suspended", "removed"):
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            conn.execute(
                "UPDATE group_memberships SET membership_state = ?, updated_at = ? WHERE group_id = ? AND identity_id = ?",
                (state, "2026-03-19T00:00:00Z", group_id, member_id),
            )
            conn.commit()
        assert member_count() == 2


def test_openapi_publishes_security_schemes_and_error_responses(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    schema = app.openapi()
    schemes = schema["components"]["securitySchemes"]
    assert schemes["SprawlLoginId"]["name"] == "X-Sprawl-Login-Id"
    assert schemes["SprawlSessionToken"]["name"] == "X-Sprawl-Session-Token"
    assert schemes["SprawlSubscriptions"]["name"] == "X-Sprawl-Subscriptions"
    assert "SprawlError" in schema["components"]["schemas"]
    assert "POST /identities/ensure" in schema["info"]["description"]
    operations = [
        (method, path, operation)
        for path, item in schema["paths"].items()
        for method, operation in item.items()
        if method in {"get", "post", "put", "patch", "delete"} and isinstance(operation, dict)
    ]
    assert len(operations) == 192
    for method, path, operation in operations:
        for code in ("400", "401", "403", "404", "409", "429", "500"):
            assert code in operation["responses"], (method, path, code)
    restart = schema["paths"]["/node/admin/restart"]["post"]
    ingress = schema["paths"]["/relay/ingress"]["post"]
    assert restart["x-apis-access"] == "operator"
    assert ingress["x-apis-access"] == "operator"
    assert restart["description"].startswith("Operator/internal.")
    assert ingress["description"].startswith("Operator/internal.")
    assert "503" in restart["responses"]
    missing = [
        f"{sorted(route.methods)} {route.path}"
        for route in app.routes
        if getattr(route, "include_in_schema", False)
        and getattr(route, "methods", None)
        and not (getattr(route.endpoint, "__doc__", None) or "").strip()
    ]
    assert missing == []