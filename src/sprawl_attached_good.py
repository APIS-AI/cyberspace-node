"""Observe one attached good. Nothing is written.

protocol/specs/SPRAWL_ATTACHED_GOODS_AND_LICENSES_SPEC_V1.md sections 3, 5, and 6.
An attached good is a parallel asset class, not an item instance.
The good exists when it is not attached. Consumed stays readable.
A royalty is not a debit of a server balance. There is no internal economy.
"""

from __future__ import annotations


class AttachedGoodError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_GOOD_TYPES = frozenset({"shard", "essence", "executable", "recipe", "document"})

_GOOD_STATES = frozenset({"active", "suspended", "consumed"})


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise AttachedGoodError("id_missing")
    return value


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise AttachedGoodError(code)
    return value


def _must_false(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise AttachedGoodError(code)


def check_attached_good(
    *,
    attached_good_id: str,
    attached_good_type: str,
    issuer_subject_id: str,
    payload_ref: str,
    good_state: str,
    is_item_instance: bool,
    visible_only_when_attached: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Accept one attached good. The call stores nothing and routes no SOL."""
    good_id = _id(attached_good_id)
    issuer = _id(issuer_subject_id)
    payload = _id(payload_ref)
    kind = _choice(attached_good_type, _GOOD_TYPES, "bad_type")
    state = _choice(good_state, _GOOD_STATES, "bad_state")
    _must_false(is_item_instance, "not_an_item")
    _must_false(visible_only_when_attached, "hidden_good")
    _must_false(holds_sol, "holds_sol")
    _must_false(writes_balance, "server_balance")
    return {
        "kind": "attached_good",
        "event": "attached_good.recorded",
        "attached_good_id": good_id,
        "attached_good_type": kind,
        "issuer_subject_id": issuer,
        "payload_ref": payload,
        "good_state": state,
        "readable": True,
        "item_deleted": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
