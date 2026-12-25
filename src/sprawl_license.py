"""Observe one license record.

protocol/specs/SPRAWL_ATTACHED_GOODS_AND_LICENSES_SPEC_V1.md sections 12, 13, 14, 15.1, and 15.2.
A license is a rights contract. It is not ownership, not possession, not an
attachment, and not a control grant. Execution rights do not imply detach
rights. A license can exist while the good is not attached. Expired, revoked,
and suspended records stay readable. This module writes nothing. There is no
internal economy.
"""

from __future__ import annotations


_SCOPES = frozenset({"execute", "display", "detach", "transfer", "sublicense"})
_TRANSFERS = frozenset(
    {"bound_to_owner", "bound_to_item", "non_transferable", "requires_relicense"}
)
_STATES = frozenset({"active", "expired", "revoked", "suspended"})


class LicenseError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise LicenseError("id_missing")
    return value


def _scopes(value: object) -> list[str]:
    if type(value) is not list or len(value) == 0:
        raise LicenseError("bad_scope")
    seen: set[str] = set()
    for scope in value:
        if type(scope) is not str or scope not in _SCOPES or scope in seen:
            raise LicenseError("bad_scope")
        seen.add(scope)
    return list(value)


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise LicenseError(code)
    return value


def _refuse(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise LicenseError(code)
    return None


def _attached(value: object) -> bool:
    if type(value) is not bool:
        raise LicenseError("bad_attached")
    return value


def check_license(
    *,
    license_id: str,
    attached_good_id: str,
    licensor_subject_id: str,
    licensee_subject_id: str,
    scopes: list[str],
    transfer_behavior: str,
    license_state: str,
    is_attachment: bool,
    is_control_grant: bool,
    is_ownership: bool,
    attached: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Accept one license observation. Nothing is stored and no SOL moves."""
    license_key = _id(license_id)
    good = _id(attached_good_id)
    licensor = _id(licensor_subject_id)
    licensee = _id(licensee_subject_id)
    rights = _scopes(scopes)
    transfer = _choice(transfer_behavior, _TRANSFERS, "bad_transfer")
    state = _choice(license_state, _STATES, "bad_state")
    _refuse(is_attachment, "not_an_attachment")
    _refuse(is_control_grant, "not_a_control_grant")
    _refuse(is_ownership, "not_ownership")
    linked = _attached(attached)
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "server_balance")
    return {
        "kind": "license",
        "event": "license.recorded",
        "license_id": license_key,
        "attached_good_id": good,
        "licensor_subject_id": licensor,
        "licensee_subject_id": licensee,
        "scopes": rights,
        "detach_allowed": "detach" in rights,
        "transfer_behavior": transfer,
        "license_state": state,
        "attached": linked,
        "readable": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "item_deleted": False,
    }
