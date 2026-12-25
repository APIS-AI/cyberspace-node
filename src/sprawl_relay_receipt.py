"""Observe a relay receipt. Nothing is stored and no token is settled.

protocol/specs/SPRAWL_RELAY_TECH_SPEC_V1.md receipt record and section 13.
A forwarded receipt is stored only after the destination accepts. This
check does not store the receipt and does not settle a token. Proof of
relay is a hook, not a payment. The module calls no chain, keeps no
balance, and does not import the node runtime.
"""

from __future__ import annotations


_KINDS = frozenset({"forwarded", "accepted", "delivered", "session_closed"})
_NEEDS_ACCEPT = frozenset({"forwarded", "accepted", "delivered"})
_STRINGS = (
    "receipt_id",
    "receipt_nonce",
    "relay_id",
    "relay_session_id",
    "destination_node_id",
    "issued_at",
    "expires_at",
    "signature",
)
_ECONOMICS = (
    "token_mint",
    "staking",
    "slashing",
    "treasury_settlement",
    "reward",
    "on_chain_reputation",
)


class ObservationError(Exception):
    """Refusal from a local observation check. Reason is ``code``."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _non_empty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_relay_receipt(
    *,
    receipt_id: object = None,
    receipt_nonce: object = None,
    relay_id: object = None,
    relay_session_id: object = None,
    destination_node_id: object = None,
    receipt_kind: object = None,
    packet_count: object = None,
    byte_count: object = None,
    issued_at: object = None,
    expires_at: object = None,
    signature: object = None,
    destination_accepted: object = False,
    store: object = False,
    token_mint: object = False,
    staking: object = False,
    slashing: object = False,
    treasury_settlement: object = False,
    reward: object = False,
    on_chain_reputation: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    metadata: object = None,
) -> dict[str, object]:
    """Read one relay receipt. Keyword-only. Stores nothing."""
    del metadata
    fields = {
        "receipt_id": receipt_id,
        "receipt_nonce": receipt_nonce,
        "relay_id": relay_id,
        "relay_session_id": relay_session_id,
        "destination_node_id": destination_node_id,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "signature": signature,
    }
    for name in _STRINGS:
        if not _non_empty_str(fields[name]):
            raise ObservationError("field_missing")

    if type(receipt_kind) is not str or receipt_kind not in _KINDS:
        raise ObservationError("bad_kind")

    for count in (packet_count, byte_count):
        if type(count) is not int or count < 0:
            raise ObservationError("bad_count")

    if receipt_kind in _NEEDS_ACCEPT and destination_accepted is not True:
        raise ObservationError("not_accepted")

    _refuse_when_true(store, "stores_receipt")
    for name in _ECONOMICS:
        _refuse_when_true(locals()[name], "deferred_economics")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")

    return {
        "kind": "relay_receipt",
        "readable": True,
        "stored": False,
        "eligible_to_store": True,
        "receipt_kind": receipt_kind,
        "settles_token": False,
    }
