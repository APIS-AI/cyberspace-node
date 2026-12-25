from __future__ import annotations

import argparse
import base64
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import request
import uuid

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

try:
    from .sprawl_node_bootstrap import load_config
except ImportError:  # pragma: no cover - direct script/path loading fallback
    from sprawl_node_bootstrap import load_config


def resolve_base_url(config_path: str | Path) -> str:
    raw = load_config(config_path)
    endpoint = str((raw.get("node") or {}).get("endpoint") or "ws://127.0.0.1:9001")
    if endpoint.startswith("ws://"):
        return "http://" + endpoint[len("ws://") :]
    if endpoint.startswith("wss://"):
        return "https://" + endpoint[len("wss://") :]
    return endpoint


@dataclass
class LoginSession:
    identity_id: str
    login_id: str
    session_token: str

    def auth_proof(self) -> str:
        return f"{self.login_id}:{self.session_token}:{uuid.uuid4()}"


class SprawlRoomClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self._private_key = Ed25519PrivateKey.generate()

    def public_key_b64(self) -> str:
        raw = self._private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        return base64.b64encode(raw).decode("ascii")

    def _request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(f"{self.base_url}{path}", method=method, data=data, headers=headers)
        with request.urlopen(req) as response:
            return json.loads(response.read().decode("utf-8"))

    def health(self) -> dict[str, Any]:
        return self._request_json("GET", "/health")

    def ensure_identity(
        self,
        *,
        display_name: str,
        identity_kind: str = "agent",
        identity_id: str | None = None,
        public_key: str | None = None,
        anonymity_mode: str = "pseudonymous",
    ) -> str:
        if public_key is None:
            public_key = self.public_key_b64()
        body = self._request_json(
            "POST",
            "/identities/ensure",
            {
                "display_name": display_name,
                "identity_kind": identity_kind,
                "identity_id": identity_id,
                "public_key": public_key,
                "anonymity_mode": anonymity_mode,
            },
        )
        return str(body["identity_id"])

    def login(
        self,
        *,
        identity_id: str,
        session_binding: str,
        session_binding_kind: str,
    ) -> LoginSession:
        issued = self._request_json(
            "POST",
            "/logins/challenge",
            {
                "identity_id": identity_id,
                "session_binding": session_binding,
                "session_binding_kind": session_binding_kind,
            },
        )
        challenge = str(issued["challenge"])
        signature = self._private_key.sign(challenge.encode("utf-8"))
        completed = self._request_json(
            "POST",
            f"/logins/{issued['login_id']}/complete",
            {"challenge_signed": base64.b64encode(signature).decode("ascii")},
        )
        return LoginSession(
            identity_id=identity_id,
            login_id=str(completed["login_id"]),
            session_token=str(completed["session_token"]),
        )

    def list_rooms(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/rooms")["items"])

    def create_room(self, *, title: str, purpose: str = "custom") -> str:
        body = self._request_json("POST", "/rooms", {"title": title, "purpose": purpose})
        return str(body["room_id"])

    def join_room(
        self,
        *,
        room_id: str,
        participant_id: str,
        session: LoginSession,
        role_label: str,
        transport_kind: str = "cli_session",
        client_context_ref: str | None = None,
    ) -> None:
        self._request_json(
            "POST",
            f"/rooms/{room_id}/join",
            {
                "participant_id": participant_id,
                "identity_id": session.identity_id,
                "role_label": role_label,
                "transport_kind": transport_kind,
                "client_context_ref": client_context_ref,
                "auth_proof": session.auth_proof(),
            },
        )

    def say(
        self,
        *,
        room_id: str,
        participant_id: str,
        session: LoginSession,
        sender_display_name: str,
        body: str,
        target: str = "room",
    ) -> str:
        msg = self._request_json(
            "POST",
            f"/rooms/{room_id}/messages",
            {
                "sender_participant_id": participant_id,
                "sender_identity_id": session.identity_id,
                "sender_display_name": sender_display_name,
                "body": body,
                "target": target,
                "auth_proof": session.auth_proof(),
            },
        )
        return str(msg["message_id"])

    def direct_message(
        self,
        *,
        room_id: str,
        participant_id: str,
        recipient_participant_id: str,
        session: LoginSession,
        body_encrypted: str,
    ) -> str:
        del room_id, participant_id, recipient_participant_id, session, body_encrypted
        raise RuntimeError("direct_messages_not_on_nodes")

    def room_messages(self, room_id: str) -> list[dict[str, Any]]:
        return list(self._request_json("GET", f"/rooms/{room_id}/messages")["items"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Connect a CLI client to a Sprawl room.")
    parser.add_argument("--config", required=True, help="Path to node config.")
    parser.add_argument("--display-name", required=True, help="Display name / role label.")
    parser.add_argument("--identity-kind", default="agent")
    parser.add_argument("--participant-id", required=True)
    parser.add_argument("--room-id", help="Existing room id.")
    parser.add_argument("--create-room", help="Create a room with this title if room-id is not provided.")
    parser.add_argument("--say", help="Post a public room message.")
    parser.add_argument("--dm-to", help="Recipient participant id for DM.")
    parser.add_argument("--dm-body", help="Encrypted DM body placeholder.")
    args = parser.parse_args()

    client = SprawlRoomClient(resolve_base_url(args.config))
    identity_id = client.ensure_identity(
        display_name=args.display_name,
        identity_kind=args.identity_kind,
    )
    session = client.login(
        identity_id=identity_id,
        session_binding=args.participant_id,
        session_binding_kind="cli_session",
    )
    room_id = args.room_id or client.create_room(title=args.create_room or "CLI Room")
    client.join_room(
        room_id=room_id,
        participant_id=args.participant_id,
        session=session,
        role_label=args.display_name,
        client_context_ref=args.participant_id,
    )
    if args.say:
        client.say(
            room_id=room_id,
            participant_id=args.participant_id,
            session=session,
            sender_display_name=args.display_name,
            body=args.say,
        )
    if args.dm_to or args.dm_body:
        raise SystemExit("direct_messages_not_on_nodes")
    print(json.dumps({"room_id": room_id, "messages": client.room_messages(room_id)}, indent=2))


if __name__ == "__main__":
    main()
