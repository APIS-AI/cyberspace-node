"""Observe one group membership. Nothing is written.

protocol/specs/SPRAWL_GROUPS_AND_ROLE_GOVERNANCE_SPEC_V1.md section Memberships.
A membership is identity-scoped. Removed and suspended rows stay readable.
This function does not remove the row, keep a balance, or store a signature.
"""

from __future__ import annotations


class MembershipError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset({"invited", "active", "suspended", "removed"})


def _identity(value: object) -> str:
    if type(value) is not str or value == "":
        raise MembershipError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise MembershipError(code)


def check_membership(
    *,
    group_id: object = None,
    identity_id: object = None,
    membership_state: object = None,
    deleted: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Accept one membership observation. The call stores nothing and routes no SOL."""
    group = _identity(group_id)
    identity = _identity(identity_id)
    if type(membership_state) is not str or membership_state not in _STATES:
        raise MembershipError("bad_state")
    _refuse_when_true(deleted, "deleted")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    is_active = membership_state == "active"
    return {
        "kind": "membership",
        "group_id": group,
        "identity_id": identity,
        "membership_state": membership_state,
        "active": is_active,
        "may_hold_role": is_active,
        "readable": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
