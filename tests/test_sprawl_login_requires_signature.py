"""A node login is the identity key's signature of the challenge."""

from __future__ import annotations

import base64
import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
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
                'display_name = "Login Test Node"',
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
                "[registry]",
                'mode = "local_only"',
                'canonical_registry_url = ""',
                'owner_identity_id = ""',
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def _runtime(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    return runtime_mod, runtime


def _public_key(private_key: Ed25519PrivateKey) -> str:
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


def _sign(private_key: Ed25519PrivateKey, challenge: str) -> str:
    return base64.b64encode(private_key.sign(challenge.encode("utf-8"))).decode("ascii")


def _login_row(runtime, login_id: str) -> sqlite3.Row:
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT status, session_token FROM session_logins WHERE login_id = ?",
            (login_id,),
        ).fetchone()
    assert row is not None
    return row


def test_keyless_local_identity_cannot_login_with_the_word_signed(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    identity_id = runtime.ensure_identity(display_name="Unsigned", trust_origin="local")
    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding="unsigned",
        session_binding_kind="test_session",
    )
    with pytest.raises(runtime_mod.SessionLoginError, match="missing_public_key"):
        runtime.complete_login(login_id=issued["login_id"], challenge_signed="signed")
    row = _login_row(runtime, issued["login_id"])
    assert row["status"] == "pending"
    assert row["session_token"] == ""


def test_login_completes_only_for_the_identity_key(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    private_key = Ed25519PrivateKey.generate()
    other_key = Ed25519PrivateKey.generate()
    identity_id = runtime.ensure_identity(
        display_name="Keyed",
        public_key=_public_key(private_key),
        trust_origin="local",
    )
    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding="keyed",
        session_binding_kind="test_session",
    )
    with pytest.raises(runtime_mod.SessionLoginError, match="invalid_challenge_signature"):
        runtime.complete_login(login_id=issued["login_id"], challenge_signed="signed")
    with pytest.raises(runtime_mod.SessionLoginError, match="invalid_challenge_signature"):
        runtime.complete_login(
            login_id=issued["login_id"],
            challenge_signed=_sign(other_key, issued["challenge"]),
        )
    refused = _login_row(runtime, issued["login_id"])
    assert refused["status"] == "pending"
    assert refused["session_token"] == ""
    completed = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=_sign(private_key, issued["challenge"]),
    )
    assert completed["session_token"]
    assert _login_row(runtime, issued["login_id"])["status"] == "active"


def test_complete_login_route_refuses_an_unsigned_local_identity(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = {
        (tuple(sorted(route.methods)), route.path): route.endpoint
        for route in app.routes
        if hasattr(route, "methods")
    }
    identity_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Unsigned Route")
    )["identity_id"]
    issued = routes[(("POST",), "/logins/challenge")](
        api_mod.IssueLoginRequest(
            identity_id=identity_id,
            session_binding="route",
            session_binding_kind="test_session",
        )
    )
    with pytest.raises(HTTPException) as refused:
        routes[(("POST",), "/logins/{login_id}/complete")](
            issued["login_id"],
            api_mod.CompleteLoginRequest(challenge_signed="signed"),
        )
    assert refused.value.status_code == 409
    assert refused.value.detail == "missing_public_key"
