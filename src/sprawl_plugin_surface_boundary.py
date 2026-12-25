"""Observe the section 7 example boundary.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 7, opening paragraph.
Section 14 is the light-client contract. The examples in section 7 are
the wider design. A name that section 14 does not list is not
implemented, and this document does not freeze it.

The names this check knows are the section 14 contract list and the
section 7 examples. inspect.get is listed and is not implemented.
room.on_message, room.on_policy_change, object.on_state_change, and
object.on_position_change are examples section 14 does not list.
A name outside those sets is not decided here. The session matrix stays
in node/sprawl_plugin_client_ops.py. Surface kinds stay in
node/sprawl_plugin_inspect.py. This check does not answer an operation.
It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_LISTED = frozenset({
    "host.get_context",
    "host.get_permissions",
    "signal.subscribe",
    "signal.unsubscribe",
    "action.execute",
    "plugin.call",
    "event.ack",
    "host.ready",
    "inspect.get",
    "host.delegate",
    "plugin.dispatch",
    "room.on_join_request",
    "resident.wake",
    "room.allow_join",
    "room.deny_join",
    "user.datastream.request",
    "user.datastream.list",
    "user.datastream.revoke",
    "global.message.send",
    "global.message.list",
    "network.fetch",
    "files.read",
    "files.write",
    "files.list",
    "artifacts.list",
    "sound.publish",
    "status.set",
    "status.read",
})
_UNIMPLEMENTED = frozenset({"inspect.get"})
_EXAMPLES = frozenset({
    "room.on_join_request",
    "room.on_message",
    "room.on_policy_change",
    "object.on_state_change",
    "object.on_position_change",
    "room.allow_join",
    "room.deny_join",
    "inspect.get",
})
_UNLISTED = (
    "room.on_message",
    "room.on_policy_change",
    "object.on_state_change",
    "object.on_position_change",
)
_KNOWN = _LISTED | _EXAMPLES


def _flag(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _name(value: object) -> str:
    if type(value) is not str or value == "" or value.strip() != value:
        raise ObservationError("bad_name")
    if value not in _KNOWN:
        raise ObservationError("not_this_boundary")
    return value


def check_plugin_surface_boundary(
    *,
    name: str,
    claims_implemented: bool = False,
    denies_implemented: bool = False,
    claims_contract: bool = False,
    denies_contract: bool = False,
    claims_wider: bool = False,
    denies_wider: bool = False,
    claims_frozen: bool = False,
    answers: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one name against section 14. Nothing is answered."""
    named = _name(name)
    claim_implemented = _flag(claims_implemented, "claims_implemented")
    deny_implemented = _flag(denies_implemented, "denies_implemented")
    claim_contract = _flag(claims_contract, "claims_contract")
    deny_contract = _flag(denies_contract, "denies_contract")
    claim_wider = _flag(claims_wider, "claims_wider")
    deny_wider = _flag(denies_wider, "denies_wider")
    frozen = _flag(claims_frozen, "claims_frozen")
    answered = _flag(answers, "answers")
    joined = _flag(joins, "joins")
    sol = _flag(holds_sol, "holds_sol")
    balance = _flag(writes_balance, "writes_balance")
    routed = _flag(routes_sol, "routes_sol")
    listed = named in _LISTED
    implemented = listed and named not in _UNIMPLEMENTED
    example = named in _EXAMPLES
    wider = example and not implemented
    if frozen:
        raise ObservationError("does_not_freeze")
    if answered:
        raise ObservationError("does_not_answer")
    if joined:
        raise ObservationError("does_not_join")
    if sol:
        raise ObservationError("holds_sol")
    if balance:
        raise ObservationError("writes_balance")
    if routed:
        raise ObservationError("routes_sol")
    if claim_implemented and not implemented:
        raise ObservationError("not_implemented")
    if deny_implemented and implemented:
        raise ObservationError("is_listed")
    if claim_contract and not listed:
        raise ObservationError("wider_design")
    if deny_contract and listed:
        raise ObservationError("is_the_contract")
    if claim_wider and not wider:
        raise ObservationError("is_the_contract")
    if deny_wider and wider:
        raise ObservationError("wider_design")
    return {
        "kind": "plugin_surface_boundary",
        "readable": True,
        "stored": False,
        "joins": False,
        "answered": False,
        "frozen": False,
        "name": named,
        "listed": listed,
        "contract": listed,
        "implemented": implemented,
        "example": example,
        "wider_design": wider,
        "unlisted_examples": _UNLISTED,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
