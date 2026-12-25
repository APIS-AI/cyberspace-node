from __future__ import annotations

import importlib.util
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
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
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def _route_map(app):
    return {
        (tuple(sorted(route.methods)), route.path): route.endpoint
        for route in app.routes
        if hasattr(route, "methods")
    }


def _login_rows(runtime) -> list[dict]:
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT login_id, session_token, expires_at, status,
                   last_heartbeat_at, connection_generation
            FROM session_logins
            """
        ).fetchall()
    return [dict(row) for row in rows]


def test_renew_route_heartbeats_the_same_login(tmp_path: Path) -> None:
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    runtime = app.state.runtime
    identity_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Renew")
    )["identity_id"]
    issued = routes[(("POST",), "/logins/challenge")](
        api_mod.IssueLoginRequest(
            identity_id=identity_id,
            session_binding="renew-binding",
            session_binding_kind="test_session",
        )
    )
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    completed = routes[(("POST",), "/logins/{login_id}/complete")](
        issued["login_id"],
        api_mod.CompleteLoginRequest(
            challenge_signed=challenge_signature(runtime, identity_id, issued["challenge"]),
        ),
    )
    login_id = str(completed["login_id"])
    token = str(completed["session_token"])
    renew = routes[(("POST",), "/logins/{login_id}/renew")]
    before = _login_rows(runtime)
    assert len(before) == 1
    expires_at = str(before[0]["expires_at"])
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            "UPDATE session_logins SET last_heartbeat_at = ? WHERE login_id = ?",
            ("2000-01-01T00:00:00+00:00", login_id),
        )
        conn.commit()

    with pytest.raises(HTTPException) as missing:
        renew(login_id)
    assert missing.value.status_code == 401
    assert missing.value.detail == "authentication_required"

    with pytest.raises(HTTPException) as wrong_token:
        renew(login_id, login_id, "not-the-token")
    assert wrong_token.value.status_code == 409
    assert wrong_token.value.detail == "login_not_usable"

    with pytest.raises(HTTPException) as other_login:
        renew(login_id, "other-login", token)
    assert other_login.value.status_code == 401

    unchanged = _login_rows(runtime)
    assert len(unchanged) == 1
    assert unchanged[0]["session_token"] == token
    assert unchanged[0]["expires_at"] == expires_at
    assert unchanged[0]["last_heartbeat_at"] == "2000-01-01T00:00:00+00:00"

    short_expires = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()
    with sqlite3.connect(runtime.paths.registry_db) as conn:
        conn.execute(
            "UPDATE session_logins SET expires_at = ? WHERE login_id = ?",
            (short_expires, login_id),
        )
        conn.commit()

    renewed = renew(login_id, login_id, token)
    assert renewed["ok"] is True
    assert renewed["login_id"] == login_id
    assert renewed["expires_at"] != short_expires
    assert "session_token" not in renewed
    assert renewed["last_heartbeat_at"] != "2000-01-01T00:00:00+00:00"
    refreshed = datetime.fromisoformat(renewed["expires_at"])
    heartbeat = datetime.fromisoformat(renewed["last_heartbeat_at"])
    assert refreshed - heartbeat == timedelta(seconds=900)

    after = _login_rows(runtime)
    assert len(after) == 1
    assert after[0]["session_token"] == token
    assert after[0]["expires_at"] == renewed["expires_at"]
    assert after[0]["status"] == "active"
    assert after[0]["last_heartbeat_at"] == renewed["last_heartbeat_at"]

    runtime.disconnect_login(
        login_id=login_id,
        session_token=token,
        connection_generation=int(after[0]["connection_generation"]),
    )
    with pytest.raises(HTTPException) as stale:
        renew(login_id, login_id, token)
    assert stale.value.status_code == 409
    assert stale.value.detail == "stale_connection_generation"
    final = _login_rows(runtime)
    assert len(final) == 1
    assert final[0]["session_token"] == token
    assert final[0]["status"] == "disconnected"
    assert final[0]["expires_at"] == renewed["expires_at"]


def test_disconnect_route_fences_the_same_login(tmp_path: Path) -> None:
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    runtime = app.state.runtime
    identity_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Leave")
    )["identity_id"]
    issued = routes[(("POST",), "/logins/challenge")](
        api_mod.IssueLoginRequest(
            identity_id=identity_id,
            session_binding="leave-binding",
            session_binding_kind="test_session",
        )
    )
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    completed = routes[(("POST",), "/logins/{login_id}/complete")](
        issued["login_id"],
        api_mod.CompleteLoginRequest(
            challenge_signed=challenge_signature(runtime, identity_id, issued["challenge"]),
        ),
    )
    login_id = str(completed["login_id"])
    token = str(completed["session_token"])
    disconnect = routes[(("POST",), "/logins/{login_id}/disconnect")]
    renew = routes[(("POST",), "/logins/{login_id}/renew")]
    before = _login_rows(runtime)
    assert len(before) == 1
    expires_at = str(before[0]["expires_at"])

    with pytest.raises(HTTPException) as missing:
        disconnect(login_id)
    assert missing.value.status_code == 401
    assert missing.value.detail == "authentication_required"

    with pytest.raises(HTTPException) as wrong_token:
        disconnect(login_id, login_id, "not-the-token")
    assert wrong_token.value.status_code == 409
    assert wrong_token.value.detail == "login_not_usable"
    assert _login_rows(runtime)[0]["status"] == "active"

    with pytest.raises(HTTPException) as other_login:
        disconnect(login_id, "other-login", token)
    assert other_login.value.status_code == 401

    noticed = disconnect(login_id, login_id, token)
    assert noticed["ok"] is True
    assert noticed["present"] is False
    assert noticed["reason"] == "disconnected"
    assert "session_token" not in noticed
    stored = _login_rows(runtime)
    assert len(stored) == 1
    assert stored[0]["session_token"] == token
    assert stored[0]["status"] == "disconnected"
    assert stored[0]["expires_at"] == expires_at

    with pytest.raises(HTTPException) as stale:
        renew(login_id, login_id, token)
    assert stale.value.status_code == 409
    assert stale.value.detail == "stale_connection_generation"


def test_renew_route_ignores_a_declared_heartbeat(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    runtime = app.state.runtime
    identity_id = routes[(("POST",), "/identities/ensure")](
        api_mod.EnsureIdentityRequest(display_name="Cadence")
    )["identity_id"]
    issued = routes[(("POST",), "/logins/challenge")](
        api_mod.IssueLoginRequest(
            identity_id=identity_id,
            session_binding="cadence-binding",
            session_binding_kind="test_session",
        )
    )
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    completed = routes[(("POST",), "/logins/{login_id}/complete")](
        issued["login_id"],
        api_mod.CompleteLoginRequest(
            challenge_signed=challenge_signature(runtime, identity_id, issued["challenge"]),
        ),
    )
    login_id = str(completed["login_id"])
    token = str(completed["session_token"])
    headers = {
        "X-Sprawl-Login-Id": login_id,
        "X-Sprawl-Session-Token": token,
    }
    with TestClient(app) as client:
        empty = client.post(f"/logins/{login_id}/renew", headers=headers)
        assert empty.status_code == 200
        assert "heartbeat_seconds" not in empty.json()
        declared = client.post(
            f"/logins/{login_id}/renew",
            headers=headers,
            json={"heartbeat_seconds": 30},
        )
        assert declared.status_code == 200
        assert "heartbeat_seconds" not in declared.json()
        longer = client.post(
            f"/logins/{login_id}/renew",
            headers=headers,
            json={"heartbeat_seconds": 1000},
        )
        assert longer.status_code == 200
        assert "heartbeat_seconds" not in longer.json()
        anchor = (datetime.now(timezone.utc) - timedelta(seconds=25)).isoformat()
        with sqlite3.connect(runtime.paths.registry_db) as conn:
            columns = {
                str(row[1])
                for row in conn.execute("PRAGMA table_info(session_logins)").fetchall()
            }
            conn.execute(
                "UPDATE session_logins SET last_heartbeat_at = ? WHERE login_id = ?",
                (anchor, login_id),
            )
            conn.commit()
        assert "heartbeat_seconds" not in columns
        presence = runtime.runtime_presence(login_id=login_id)
        assert presence["present"] is True
        assert presence["phase"] == "lease"
        assert presence["lease_seconds"] == 90
