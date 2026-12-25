from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import uuid

import pytest
from fastapi import HTTPException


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


def _login(routes, api_mod, identity_id: str, binding: str) -> str:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    issue = routes[(("POST",), "/logins/challenge")](
        api_mod.IssueLoginRequest(
            identity_id=identity_id,
            session_binding=binding,
            session_binding_kind="test_session",
        )
    )
    runtime = routes["__app__"].state.runtime
    complete = routes[(("POST",), "/logins/{login_id}/complete")](
        issue["login_id"],
        api_mod.CompleteLoginRequest(
            challenge_signed=challenge_signature(runtime, identity_id, issue["challenge"]),
        ),
    )
    return f"{complete['login_id']}:{complete['session_token']}:{uuid.uuid4()}"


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


def _load_app(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    return _route_map(app), api_mod


def _scene(routes):
    return routes[(("GET",), "/scene/{card}")]


def test_world_scene_card_without_login(tmp_path):
    routes, _api_mod = _load_app(tmp_path)
    payload = _scene(routes)("world")
    assert payload["ok"] is True
    card = payload["card"]
    assert card["kind"] == "scene_card"
    assert card["card"] == "world"
    encoded = json.dumps(payload)
    assert "plugin_state" not in encoded


def test_current_room_without_room_id_returns_room_id_missing(tmp_path):
    routes, api_mod = _load_app(tmp_path)
    identity_id, _group_id = _setup_governance(routes, api_mod)
    login_id, session_token = _headers_from_auth_proof(
        _login(routes, api_mod, identity_id, "scene-no-room")
    )
    with pytest.raises(HTTPException) as exc:
        _scene(routes)(
            "current_room",
            x_sprawl_login_id=login_id,
            x_sprawl_session_token=session_token,
        )
    assert exc.value.status_code == 400
    assert "room_id_missing" in str(exc.value.detail)


def test_current_room_without_login_requires_authentication(tmp_path):
    routes, _api_mod = _load_app(tmp_path)
    with pytest.raises(HTTPException) as exc:
        _scene(routes)("current_room")
    assert exc.value.status_code == 401
    assert "authentication_required" in str(exc.value.detail)


def _create_and_join_room(tmp_path):
    routes, api_mod = _load_app(tmp_path)
    identity_id, _group_id = _setup_governance(routes, api_mod)
    created = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-room-create"),
            title="Room",
        )
    )
    room_id = created["room_id"]
    join_proof = _login(routes, api_mod, identity_id, "participant")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="participant",
            identity_id=identity_id,
            role_label="member",
            transport_kind="api",
            auth_proof=join_proof,
        ),
    )
    login_id, session_token = _headers_from_auth_proof(join_proof)
    return routes, room_id, login_id, session_token


def test_current_room_returns_created_room_title(tmp_path):
    routes, room_id, login_id, session_token = _create_and_join_room(tmp_path)
    payload = _scene(routes)(
        "current_room",
        room_id=room_id,
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    assert payload["ok"] is True
    assert payload["card"]["title"] == "Room"


def test_unknown_card_returns_bad_card(tmp_path):
    routes, room_id, login_id, session_token = _create_and_join_room(tmp_path)
    with pytest.raises(HTTPException) as exc:
        _scene(routes)(
            "not_a_card",
            room_id=room_id,
            x_sprawl_login_id=login_id,
            x_sprawl_session_token=session_token,
        )
    assert exc.value.status_code == 400
    assert "bad_card" in str(exc.value.detail)


def test_joined_scene_without_room_id_uses_the_membership(tmp_path):
    routes, room_id, login_id, session_token = _create_and_join_room(tmp_path)
    payload = _scene(routes)(
        "current_room",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    assert payload["ok"] is True
    assert payload["card"]["room_id"] == room_id
    assert payload["card"]["title"] == "Room"
