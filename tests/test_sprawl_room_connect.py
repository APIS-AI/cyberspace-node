from __future__ import annotations

import importlib.util
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / "src" / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_config(tmp_path: Path, endpoint: str) -> Path:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        "\n".join(
            [
                "[node]",
                'display_name = "Connect Test Node"',
                'description = "test"',
                f'endpoint = "{endpoint}"',
                'anonymity_policy = "allowed"',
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
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def test_resolve_base_url_from_ws_endpoint(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    mod = _load_module("sprawl_room_connect", "sprawl_room_connect.py")
    assert mod.resolve_base_url(_write_config(tmp_path, "ws://127.0.0.1:9001")) == "http://127.0.0.1:9001"


def test_client_login_and_say_flow_uses_request_json():
    import base64

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    mod = _load_module("sprawl_room_connect", "sprawl_room_connect.py")
    client = mod.SprawlRoomClient("http://node")
    calls = []

    def fake_request(method, path, payload=None):
        calls.append((method, path, payload))
        if path == "/identities/ensure":
            return {"identity_id": "identity-1"}
        if path == "/logins/challenge":
            return {"login_id": "login-1", "challenge": "challenge-1"}
        if path == "/logins/login-1/complete":
            return {"login_id": "login-1", "session_token": "token-1"}
        if path == "/rooms":
            return {"room_id": "room-1"}
        if path == "/rooms/room-1/join":
            return {"ok": True}
        if path == "/rooms/room-1/messages":
            if method == "POST":
                return {"message_id": "msg-1"}
            return {"items": [{"body": "hello"}]}
        raise AssertionError(f"unexpected request {method} {path}")

    client._request_json = fake_request
    identity_id = client.ensure_identity(display_name="Engineer")
    session = client.login(identity_id=identity_id, session_binding="eng-1", session_binding_kind="cli_session")
    room_id = client.create_room(title="CLI Room")
    client.join_room(room_id=room_id, participant_id="eng-1", session=session, role_label="Engineer")
    message_id = client.say(
        room_id=room_id,
        participant_id="eng-1",
        session=session,
        sender_display_name="Engineer",
        body="hello",
    )
    messages = client.room_messages(room_id)

    assert identity_id == "identity-1"
    assert message_id == "msg-1"
    assert messages[0]["body"] == "hello"
    assert any(path == "/logins/challenge" for _, path, _ in calls)
    ensure = next(payload for method, path, payload in calls if path == "/identities/ensure")
    complete = next(payload for method, path, payload in calls if path == "/logins/login-1/complete")
    assert ensure["public_key"] == client.public_key_b64()
    assert complete["challenge_signed"] != "signed"
    Ed25519PublicKey.from_public_bytes(base64.b64decode(ensure["public_key"])).verify(
        base64.b64decode(complete["challenge_signed"]),
        b"challenge-1",
    )
