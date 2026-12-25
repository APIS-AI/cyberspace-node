"""Group suspension, removal, and invites follow the approved membership rules."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest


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
                'display_name = "Membership Test Node"',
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


def _app(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    return app.state.runtime, api_mod, runtime_mod.SprawlNodeError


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


def _state(runtime, group_id: str, identity_id: str) -> str:
    for item in runtime.list_group_members(group_id):
        if item["identity_id"] == identity_id:
            return str(item["membership_state"])
    raise AssertionError(f"missing member {identity_id}")


def _roles(runtime, group_id: str, identity_id: str) -> list[str]:
    for item in runtime.list_group_members(group_id):
        if item["identity_id"] == identity_id:
            return sorted(role["role_key"] for role in item["roles"])
    return []


def _person(runtime, name: str) -> str:
    return str(runtime.ensure_identity(display_name=name))


def test_suspension_removal_and_invites_follow_the_membership_rules(tmp_path: Path) -> None:
    runtime, _api, NodeError = _app(tmp_path)
    owner = _person(runtime, "Owner")
    moderator = _person(runtime, "Moderator")
    member = _person(runtime, "Member")
    invite_only = _person(runtime, "Inviter")
    stranger = _person(runtime, "Stranger")
    owner_proof = _login(runtime, owner, "owner")
    group_id = runtime.create_group(
        identity_id=owner,
        participant_id="owner",
        auth_proof=owner_proof,
        display_name="Builders",
    )["group_id"]

    def invite(target: str) -> None:
        runtime.add_group_member(
            group_id=group_id,
            identity_id=owner,
            participant_id="owner",
            auth_proof=_login(runtime, owner, f"invite-{target}"),
            member_identity_id=target,
            membership_state="invited",
        )

    def accept(target: str) -> None:
        runtime.accept_group_invitation(
            group_id=group_id,
            identity_id=target,
            participant_id=target,
            auth_proof=_login(runtime, target, f"accept-{target}"),
        )

    invite(moderator)
    accept(moderator)
    mod_role = runtime.create_group_role(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "mod-role"),
        display_name="Moderator",
        permissions=["group.member.remove", "group.role.assign"],
    )
    runtime.assign_group_role(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "assign-mod"),
        member_identity_id=moderator,
        role_id=mod_role["role_id"],
    )
    add_role = runtime.create_group_role(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "add-role"),
        display_name="Inviter",
        permissions=["group.member.add"],
    )
    invite(invite_only)
    accept(invite_only)
    runtime.assign_group_role(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "assign-inviter"),
        member_identity_id=invite_only,
        role_id=add_role["role_id"],
    )

    invite(member)
    with pytest.raises(NodeError) as owner_block:
        runtime.add_group_member(
            group_id=group_id,
            identity_id=moderator,
            participant_id="moderator",
            auth_proof=_login(runtime, moderator, "suspend-owner"),
            member_identity_id=owner,
            membership_state="suspended",
        )
    assert "group_owner_protected" in str(owner_block.value)

    runtime.add_group_member(
        group_id=group_id,
        identity_id=moderator,
        participant_id="moderator",
        auth_proof=_login(runtime, moderator, "suspend-pending"),
        member_identity_id=member,
        membership_state="suspended",
    )
    with pytest.raises(NodeError):
        accept(member)
    assert _state(runtime, group_id, member) == "suspended"

    with pytest.raises(NodeError) as overwrite:
        runtime.add_group_member(
            group_id=group_id,
            identity_id=invite_only,
            participant_id="invite-only",
            auth_proof=_login(runtime, invite_only, "reinvite-suspended"),
            member_identity_id=member,
            membership_state="invited",
        )
    assert "group_member_suspended" in str(overwrite.value)
    assert _state(runtime, group_id, member) == "suspended"

    runtime.add_group_member(
        group_id=group_id,
        identity_id=moderator,
        participant_id="moderator",
        auth_proof=_login(runtime, moderator, "unsuspend"),
        member_identity_id=member,
        membership_state="active",
    )
    assert _state(runtime, group_id, member) == "active"

    extra = runtime.create_group_role(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "extra-role"),
        display_name="Extra",
        permissions=["room.edit"],
    )
    kept = runtime.create_group_role(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "kept-role"),
        display_name="Kept",
        permissions=["room.create"],
    )
    runtime.assign_group_role(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "assign-extra"),
        member_identity_id=member,
        role_id=extra["role_id"],
    )
    runtime.assign_group_role(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "assign-kept"),
        member_identity_id=member,
        role_id=kept["role_id"],
    )
    runtime.assign_group_role(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "assign-add"),
        member_identity_id=member,
        role_id=add_role["role_id"],
    )
    runtime.add_group_member(
        group_id=group_id,
        identity_id=moderator,
        participant_id="moderator",
        auth_proof=_login(runtime, moderator, "suspend-active"),
        member_identity_id=member,
        membership_state="suspended",
    )
    with pytest.raises(NodeError) as muted:
        runtime.add_group_member(
            group_id=group_id,
            identity_id=member,
            participant_id="member",
            auth_proof=_login(runtime, member, "suspended-invite"),
            member_identity_id=stranger,
            membership_state="invited",
        )
    assert "group_permission_required" in str(muted.value)

    runtime.unassign_group_role(
        group_id=group_id,
        identity_id=moderator,
        participant_id="moderator",
        auth_proof=_login(runtime, moderator, "unassign-extra"),
        member_identity_id=member,
        role_id=extra["role_id"],
    )
    assert _roles(runtime, group_id, member) == ["inviter", "kept"]
    runtime.add_group_member(
        group_id=group_id,
        identity_id=moderator,
        participant_id="moderator",
        auth_proof=_login(runtime, moderator, "unsuspend-kept"),
        member_identity_id=member,
        membership_state="active",
    )
    assert _state(runtime, group_id, member) == "active"
    assert _roles(runtime, group_id, member) == ["inviter", "kept"]

    with pytest.raises(NodeError) as cannot_remove_owner:
        runtime.add_group_member(
            group_id=group_id,
            identity_id=moderator,
            participant_id="moderator",
            auth_proof=_login(runtime, moderator, "remove-owner"),
            member_identity_id=owner,
            membership_state="removed",
        )
    assert "group_owner_protected" in str(cannot_remove_owner.value)

    runtime.add_group_member(
        group_id=group_id,
        identity_id=moderator,
        participant_id="moderator",
        auth_proof=_login(runtime, moderator, "remove-member"),
        member_identity_id=member,
        membership_state="removed",
    )
    assert _state(runtime, group_id, member) == "removed"
    assert _roles(runtime, group_id, member) == []
    with pytest.raises(NodeError):
        runtime.add_group_member(
            group_id=group_id,
            identity_id=moderator,
            participant_id="moderator",
            auth_proof=_login(runtime, moderator, "active-without-invite"),
            member_identity_id=member,
            membership_state="active",
        )
    invite(member)
    accept(member)
    assert _state(runtime, group_id, member) == "active"


def test_an_old_expired_invite_does_not_hide_a_fresh_one(tmp_path: Path) -> None:
    runtime, _api, _NodeError = _app(tmp_path)
    owner = _person(runtime, "Owner")
    member = _person(runtime, "Member")
    group_id = runtime.create_group(
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "owner"),
        display_name="Builders",
    )["group_id"]
    runtime.add_group_member(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "invite-old"),
        member_identity_id=member,
        membership_state="invited",
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            UPDATE consent_requests
            SET whitelist_expires_at = '2000-01-01T00:00:00+00:00'
            WHERE recipient_identity_id = ? AND request_state = 'pending'
            """,
            (member,),
        )
        conn.execute(
            """
            UPDATE group_memberships
            SET invite_expires_at = '2000-01-01T00:00:00+00:00'
            WHERE group_id = ? AND identity_id = ?
            """,
            (group_id, member),
        )
        conn.commit()
    assert _state(runtime, group_id, member) == "removed"
    runtime.add_group_member(
        group_id=group_id,
        identity_id=owner,
        participant_id="owner",
        auth_proof=_login(runtime, owner, "invite-new"),
        member_identity_id=member,
        membership_state="invited",
    )
    assert _state(runtime, group_id, member) == "invited"
