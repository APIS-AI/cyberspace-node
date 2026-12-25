"""Observe an outer relay envelope without forwarding or decrypting.

The relay may see routing metadata only. The inner payload stays opaque.
"""

from __future__ import annotations

_MAX_BYTES = 65536


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _nonempty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def check_relay_outer(
    *,
    relay_session_id: object,
    destination_node_id: object,
    ttl: object,
    nonce: object,
    byte_count: object,
    expired: object = False,
    replayed: object = False,
    malformed: object = False,
    decrypt_required: object = False,
    identity_id: object = None,
    room_id: object = None,
    dm_target: object = None,
    plaintext: object = None,
    inner_opaque: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict:
    """Check outer-envelope metadata. Keyword-only. Does not forward or decrypt."""
    for value in (relay_session_id, destination_node_id, ttl, nonce):
        if not _nonempty_str(value):
            raise ObservationError("field_missing")

    if isinstance(byte_count, bool) or not isinstance(byte_count, int) or byte_count < 0:
        raise ObservationError("bad_count")
    if byte_count > _MAX_BYTES:
        raise ObservationError("size_cap")

    if expired is True:
        raise ObservationError("expired")
    if replayed is True:
        raise ObservationError("replay")
    # A public relay rejects obvious junk before crypto work.
    if malformed is True and decrypt_required is True:
        raise ObservationError("decrypt_before_reject")
    if malformed is True:
        raise ObservationError("malformed")

    for secret in (identity_id, room_id, dm_target, plaintext):
        if _nonempty_str(secret):
            raise ObservationError("inner_visible")

    if inner_opaque is not True:
        raise ObservationError("not_opaque")

    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "relay_outer",
        "readable": True,
        "stored": False,
        "forwarded": False,
        "inner_opaque": True,
        "relay_session_id": relay_session_id,
        "destination_node_id": destination_node_id,
    }
