"""Observe one global message action.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 14.2.
The permission is datastreams.user_to_user and the scope is the session.
mark_consumed true is mark_consumed_unscoped. limit, when set, is an
integer from 1 to 100, and an omitted limit is 100. An idempotency key,
when set, matches the published pattern. global.message.send does not
encrypt plaintext. The caller supplies body_encrypted. These actions are
delegable. This check does not send, list, or mark mail, and it keeps
no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = frozenset({"global.message.send", "global.message.list"})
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


def _limit(value: object) -> int:
    if value is None or value == "":
        return 100
    if type(value) is bool or type(value) is not int:
        raise ObservationError("invalid_limit")
    if value < 1 or value > 100:
        raise ObservationError("invalid_limit")
    return value


def check_plugin_global_message(
    *,
    action_id: str,
    stream_id: str = "",
    body_encrypted: str = "",
    peer_identity_id: str = "",
    idempotency_key: object = None,
    metadata: object = None,
    mark_consumed: object = None,
    limit: object = None,
    unconsumed_only: object = None,
    encrypts: bool = False,
    sends: bool = False,
    lists: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one message action. Nothing is sent and nothing is marked."""
    if type(action_id) is not str or action_id not in _ACTIONS:
        raise ObservationError("not_listed")
    key = _idempotency(idempotency_key)
    if metadata is not None and type(metadata) is not dict:
        raise ObservationError("schema_rejected")
    if action_id == "global.message.send":
        if type(stream_id) is not str or stream_id.strip() == "":
            raise ObservationError("stream_id_required")
        if type(body_encrypted) is not str or body_encrypted.strip() == "":
            raise ObservationError("body_encrypted_required")
        peer = ""
        stream = stream_id.strip()
        body = True
        consumed = False
        capped = None
        unread = None
    else:
        if type(peer_identity_id) is not str:
            raise ObservationError("schema_rejected")
        if mark_consumed is None:
            consumed_flag = False
        else:
            consumed_flag = _bool(mark_consumed, "mark_consumed")
        if consumed_flag is True:
            raise ObservationError("mark_consumed_unscoped")
        if unconsumed_only is None:
            unread_flag = True
        else:
            unread_flag = _bool(unconsumed_only, "unconsumed_only")
        peer = peer_identity_id.strip()
        stream = ""
        body = False
        consumed = False
        capped = _limit(limit)
        unread = unread_flag
    _refuse(encrypts, "encrypts", "does_not_encrypt")
    _refuse(sends, "sends", "does_not_send")
    _refuse(lists, "lists", "does_not_list")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_global_message",
        "readable": True,
        "stored": False,
        "sends": False,
        "lists": False,
        "encrypts": False,
        "joins": False,
        "delegable": True,
        "action_id": action_id,
        "permission_id": "datastreams.user_to_user",
        "scope": "session",
        "stream_id": stream,
        "body_encrypted": body,
        "peer_identity_id": peer,
        "idempotency_key": key,
        "mark_consumed": consumed,
        "limit": capped,
        "unconsumed_only": unread,
        "metadata_read": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
