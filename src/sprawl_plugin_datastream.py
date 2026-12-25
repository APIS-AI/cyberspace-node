"""Observe one user datastream action.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 14.2.
The permission is datastreams.user_to_user and the scope is the session.
A direct relay mode also requires relay.bypass. Any other mode except
auto is scope_mismatch. stream_kind is empty or global.messaging. A list
status is empty or active. request_ttl_seconds, when set, is an integer
from 60 to 86400. These actions are delegable. This check does not open,
list, or revoke a stream, does not join, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = frozenset({
    "user.datastream.request",
    "user.datastream.list",
    "user.datastream.revoke",
})
_DIRECT = frozenset({"direct", "prefer_direct", "force_direct", "bypass_relay"})
_KINDS = frozenset({"", "global.messaging"})
_STATUS = frozenset({"", "active"})
_KEY_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._:-"
)


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _text(value: object, code: str) -> str:
    if value is None:
        return ""
    if type(value) is not str:
        raise ObservationError(code)
    return value.strip()


def _idempotency(value: object) -> str:
    if value is None or value == "":
        return ""
    if type(value) is not str:
        raise ObservationError("invalid_idempotency_key")
    key = value.strip()
    if key == "":
        return ""
    if len(key) > 128 or any(ch not in _KEY_CHARS for ch in key):
        raise ObservationError("invalid_idempotency_key")
    return key


def _ttl(value: object) -> object:
    if value is None or value == "":
        return None
    if type(value) is bool or type(value) is not int:
        raise ObservationError("invalid_request_ttl")
    if value < 60 or value > 86400:
        raise ObservationError("invalid_request_ttl")
    return value


def _metadata(value: object) -> None:
    if value is None:
        return
    if type(value) is not dict:
        raise ObservationError("schema_rejected")


def check_plugin_datastream(
    *,
    action_id: str,
    target_identity_id: str = "",
    peer_identity_id: str = "",
    stream_id: str = "",
    relay_mode: str = "auto",
    relay_bypass: bool = False,
    stream_kind: str = "",
    status: str = "",
    request_ttl_seconds: object = None,
    idempotency_key: object = None,
    metadata: object = None,
    opens: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one datastream action. No stream is opened."""
    if type(action_id) is not str or action_id not in _ACTIONS:
        raise ObservationError("not_listed")
    bypass = _bool(relay_bypass, "relay_bypass")
    mode = _text(relay_mode, "schema_rejected").lower()
    if mode == "":
        mode = "auto"
    kind = _text(stream_kind, "schema_rejected").lower()
    listed = _text(status, "schema_rejected").lower()
    ttl = _ttl(request_ttl_seconds)
    key = _idempotency(idempotency_key)
    _metadata(metadata)
    direct = mode in _DIRECT
    if action_id == "user.datastream.request":
        target = _text(target_identity_id, "schema_rejected")
        if target == "":
            raise ObservationError("target_identity_id_required")
        if direct and bypass is False:
            raise ObservationError("permission_denied")
        if not direct and mode != "auto":
            raise ObservationError("scope_mismatch")
        if kind not in _KINDS:
            raise ObservationError("scope_mismatch")
        peer = ""
        stream = ""
    elif action_id == "user.datastream.list":
        peer = _text(peer_identity_id, "schema_rejected")
        if listed not in _STATUS:
            raise ObservationError("scope_mismatch")
        target = ""
        stream = ""
        direct = False
    else:
        stream = _text(stream_id, "schema_rejected")
        if stream == "":
            raise ObservationError("stream_id_required")
        target = ""
        peer = ""
        direct = False
    _refuse(opens, "opens", "does_not_open")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_datastream",
        "readable": True,
        "stored": False,
        "opens": False,
        "joins": False,
        "delegable": True,
        "action_id": action_id,
        "permission_id": "datastreams.user_to_user",
        "scope": "session",
        "relay_mode": mode if action_id == "user.datastream.request" else "",
        "relay_bypass": direct,
        "stream_kind": kind if action_id == "user.datastream.request" else "",
        "status": listed if action_id == "user.datastream.list" else "",
        "target_identity_id": target,
        "peer_identity_id": peer,
        "stream_id": stream,
        "request_ttl_seconds": ttl,
        "idempotency_key": key,
        "metadata_read": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
