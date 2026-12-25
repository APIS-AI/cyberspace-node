"""Node-surface guard: ArtifactNotFoundError must surface as HTTP 404.

S-56 node half: ``_translate`` in sprawl_node_api must map
``ArtifactNotFoundError`` to ``HTTPException(404, "artifact_not_found:<id>")``.

This is a new file on purpose (S-56 node-side test guard): it must not modify
existing node test files. Helpers are self-contained copies of the minimal
setup pattern used by test_sprawl_node_api.py.
"""

from __future__ import annotations

import importlib.util
import sys
import uuid
from pathlib import Path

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
    return {(tuple(sorted(route.methods)), route.path): route.endpoint for route in app.routes if hasattr(route, "methods")}


def _signed_challenge(routes, identity_id: str, issue: dict) -> str:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    runtime = routes["__app__"].state.runtime if "__app__" in routes else None
    assert runtime is not None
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


def _setup(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    routes["__app__"] = app
    identity_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Surface Probe")
    )["identity_id"]
    return routes, api_mod, identity_id


def test_read_of_missing_artifact_is_404_with_prefixed_detail(tmp_path):
    routes, api_mod, identity_id = _setup(tmp_path)
    missing_id = str(uuid.uuid4())

    with pytest.raises(HTTPException) as ctx:
        routes[(("POST",), "/artifacts/{artifact_id}/read")](
            missing_id,
            api_mod.ArtifactReadRequest(
                identity_id=identity_id,
                participant_id="surface-1",
                auth_proof=_login(routes, api_mod, identity_id, "surface-1"),
            ),
        )

    assert ctx.value.status_code == 404
    assert ctx.value.detail == f"artifact_not_found:{missing_id}"


def test_delete_of_missing_artifact_is_404_with_prefixed_detail(tmp_path):
    routes, api_mod, identity_id = _setup(tmp_path)
    missing_id = str(uuid.uuid4())

    with pytest.raises(HTTPException) as ctx:
        routes[(("POST",), "/artifacts/{artifact_id}/delete")](
            missing_id,
            api_mod.ArtifactDeleteRequest(
                identity_id=identity_id,
                participant_id="surface-1",
                auth_proof=_login(routes, api_mod, identity_id, "surface-1"),
            ),
        )

    assert ctx.value.status_code == 404
    assert ctx.value.detail == f"artifact_not_found:{missing_id}"
