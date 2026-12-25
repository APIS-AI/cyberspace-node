from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import uuid

from test_sprawl_node_runtime import _create_room  # noqa: E402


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
            ]
        )
        + "\n",
        encoding="utf-8",
    )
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


def _create_governed_group(runtime, *, owner_name: str = "Owner", participant_id: str = "owner-1"):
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


def _runtime(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    return runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))


def _room(runtime, owner_id: str, *, title: str, privacy_mode: str, min_x: int) -> str:
    return _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, f"owner-{title}"),
        title=title,
        privacy_mode=privacy_mode,
        min_x=min_x,
        min_y=0,
        min_z=0,
        max_x=min_x + 9,
        max_y=9,
        max_z=3,
    )


def _allow_join_rule(runtime, owner_id: str, room_id: str, target_id: str) -> dict:
    return runtime.set_room_policy_rule(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, f"policy-{room_id}"),
        action_key="join",
        target_kind="identity",
        target_ref=target_id,
        access_mode="allow",
    )


def test_a_join_allow_rule_on_a_private_parcel_warns(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    owner_id, _group_id = _create_governed_group(runtime)
    target_id = runtime.ensure_identity(display_name="Target")
    private_room = _room(runtime, owner_id, title="Private Parcel", privacy_mode="private", min_x=0)
    result = _allow_join_rule(runtime, owner_id, private_room, target_id)
    assert result["warning"] == "parcel_private_overrides_join_allow"
    assert "private" in result["warning_detail"]


def test_a_join_allow_rule_on_a_public_parcel_does_not_warn(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    owner_id, _group_id = _create_governed_group(runtime)
    target_id = runtime.ensure_identity(display_name="Target")
    public_room = _room(runtime, owner_id, title="Public Parcel", privacy_mode="public", min_x=20)
    result = _allow_join_rule(runtime, owner_id, public_room, target_id)
    assert "warning" not in result
