"""Observe one host permission ledger row.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 7.2.
The row is the host's view of one permission. It is the agent-readable
counterpart to a prompt and a revocation. A granted row names no block
reason. Any other state names permission_not_granted. This check does
not grant, revoke, prompt, or store the row. It writes nothing, calls
no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset({"granted", "requested", "denied", "revoked"})
_BLOCKED = "permission_not_granted"


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _reason(state: str, value: object) -> str:
    if type(value) is not str:
        raise ObservationError("reason_if_blocked")
    if state == "granted":
        if value != "":
            raise ObservationError("reason_present")
        return ""
    if value == "":
        raise ObservationError("reason_missing")
    if value != _BLOCKED:
        raise ObservationError("bad_reason")
    return value


def check_plugin_permissions(
    *,
    plugin_id: str,
    permission_id: str,
    state: str,
    required: bool,
    reason_if_blocked: str,
    grants: bool = False,
    revokes: bool = False,
    prompts: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one ledger row. Nothing is granted and nothing is stored."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    permission = _present_id(permission_id, "permission_id_missing")
    if type(state) is not str or state not in _STATES:
        raise ObservationError("bad_state")
    needed = _bool(required, "required")
    reason = _reason(state, reason_if_blocked)
    _refuse(grants, "grants", "does_not_grant")
    _refuse(revokes, "revokes", "does_not_revoke")
    _refuse(prompts, "prompts", "does_not_prompt")
    _refuse(joins, "joins", "does_not_join")
    _refuse(stores, "stores", "does_not_store")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_permissions",
        "readable": True,
        "stored": False,
        "joins": False,
        "grants": False,
        "revokes": False,
        "prompts": False,
        "plugin_id": plugin,
        "permission_id": permission,
        "state": state,
        "required": needed,
        "reason_if_blocked": reason,
        "granted": state == "granted",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
