"""Observe a control grant.

protocol/specs/SPRAWL_OWNERSHIP_AND_CUSTODY_SPEC_V1.md sections 5.3, 7.3, 10.3, and 11.3.
Control is permission to act through an asset. It is not ownership and it is not
possession. A grant can exist without possession. Revocation does not move the
asset. Each grant is separate. An expired grant stays visible. A grant on a
destroyed asset is stale. This module writes nothing and keeps no balance.
"""

from __future__ import annotations


_SCOPES = frozenset({"equip", "use", "execute", "display", "operate", "administer"})
_STATES = frozenset({"active", "expired", "revoked", "suspended"})
_SUBJECT_TYPES = frozenset(
    {"canonical_identity", "local_actor", "service_principal"}
)


class ControlGrantError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ControlGrantError("id_missing")
    return value


def _subject_type(value: object) -> str:
    if type(value) is not str or value not in _SUBJECT_TYPES:
        raise ControlGrantError("bad_subject_type")
    return value


def _scope(value: object) -> str:
    if type(value) is not str or value not in _SCOPES:
        raise ControlGrantError("bad_scope")
    return value


def _state(value: object) -> str:
    if type(value) is not str or value not in _STATES:
        raise ControlGrantError("bad_state")
    return value


def _refuse(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise ControlGrantError(code)


def _issued(value: object) -> int:
    if type(value) is not int:
        raise ControlGrantError("bad_time")
    return value


def _expires(value: object) -> int | None:
    if value is None:
        return None
    if type(value) is not int:
        raise ControlGrantError("bad_time")
    return value


def _reason(value: object) -> str:
    if type(value) is not str or value == "":
        raise ControlGrantError("reason_missing")
    return value


def check_control_grant(
    *,
    control_grant_id: str,
    asset_ref: str,
    grantee_subject_id: str,
    grantee_subject_type: str,
    grantor_subject_id: str,
    grantor_subject_type: str,
    control_scope: str,
    record_state: str,
    issued_at: int,
    expires_at: int | None,
    possession_required: bool,
    owner_changed: bool,
    asset_destroyed: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Accept one control grant. Possession is not required. The asset stays."""
    _refuse(possession_required, "possession_not_required")
    _refuse(owner_changed, "owner_unchanged")
    _refuse(asset_destroyed, "stale_grant")
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "server_balance")
    grant_id = _id(control_grant_id)
    asset = _id(asset_ref)
    grantee = _id(grantee_subject_id)
    grantor = _id(grantor_subject_id)
    grantee_type = _subject_type(grantee_subject_type)
    grantor_type = _subject_type(grantor_subject_type)
    scope = _scope(control_scope)
    state = _state(record_state)
    issued = _issued(issued_at)
    expires = _expires(expires_at)
    if state == "active" and expires is not None and issued >= expires:
        raise ControlGrantError("already_expired")
    return {
        "kind": "control_grant",
        "event": "control_granted",
        "control_grant_id": grant_id,
        "asset_ref": asset,
        "grantee_subject_id": grantee,
        "grantee_subject_type": grantee_type,
        "grantor_subject_id": grantor,
        "grantor_subject_type": grantor_type,
        "control_scope": scope,
        "record_state": state,
        "issued_at": issued,
        "expires_at": expires,
        "asset_moved": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_control_revoke(
    *,
    control_grant_id: str,
    asset_ref: str,
    grantee_subject_id: str,
    record_state: str,
    revoked_at: int,
    revocation_reason: str,
    asset_moved: bool,
    owner_changed: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Revoke one grant. The asset does not move. The grant id stays visible."""
    _refuse(asset_moved, "asset_moved")
    _refuse(owner_changed, "owner_unchanged")
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "server_balance")
    grant_id = _id(control_grant_id)
    asset = _id(asset_ref)
    grantee = _id(grantee_subject_id)
    if type(record_state) is not str or record_state != "revoked":
        raise ControlGrantError("bad_state")
    if type(revoked_at) is not int:
        raise ControlGrantError("bad_time")
    reason = _reason(revocation_reason)
    return {
        "kind": "control_revoke",
        "event": "control_revoked",
        "control_grant_id": grant_id,
        "asset_ref": asset,
        "grantee_subject_id": grantee,
        "record_state": "revoked",
        "revoked_at": revoked_at,
        "revocation_reason": reason,
        "asset_moved": False,
        "holds_sol": False,
        "writes_balance": False,
    }
