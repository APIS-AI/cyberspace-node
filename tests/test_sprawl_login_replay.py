"""A finished login cannot be completed again with a signature over an empty challenge."""

from __future__ import annotations

import importlib.util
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
                'display_name = "Login Replay Test Node"',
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
    return app.state.runtime, runtime_mod


def test_an_active_login_is_not_completed_again(tmp_path: Path) -> None:
    runtime, runtime_mod = _app(tmp_path)
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    identity_id = str(runtime.ensure_identity(display_name="Signer"))
    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding="desk",
        session_binding_kind="test_session",
    )
    first = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=challenge_signature(runtime, identity_id, issued["challenge"]),
    )
    with pytest.raises(runtime_mod.SessionLoginError, match="login_not_usable"):
        runtime.complete_login(
            login_id=issued["login_id"],
            challenge_signed=challenge_signature(runtime, identity_id, ""),
        )
    proof = f"{first['login_id']}:{first['session_token']}:{uuid.uuid4()}"
    runtime._require_auth(proof, participant_id=identity_id, identity_id=identity_id)
