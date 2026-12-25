"""Observe one plugin.call.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 14.
plugin.call, host.delegate, and plugin.dispatch are the same call. The
owner names the grantee, the grantor, and one delegable action. The
grantee does not gain the grantor's permission. A plugin cannot grant
or widen a delegation. network.fetch and the file actions are not
delegable. This check does not record the delegation, does not run the
action, does not join, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_CALLS = frozenset({"plugin.call", "host.delegate", "plugin.dispatch"})
_GRANT_OPS = frozenset({"plugin.delegate", "delegation.grant", "host.grant_delegation"})
_DELEGABLE = frozenset({
    "room.allow_join",
    "room.deny_join",
    "user.datastream.request",
    "user.datastream.list",
    "user.datastream.revoke",
    "global.message.send",
    "global.message.list",
})


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _plugin(value: object) -> str:
    if type(value) is not str:
        raise ObservationError("delegation_denied")
    return value.strip()


def check_plugin_delegation(
    *,
    op: str,
    grantee_plugin_id: str,
    grantor_plugin_id: str,
    action_id: str,
    owner_named: bool = True,
    provenance: str = "owner",
    gains_permission: bool = False,
    grants: bool = False,
    widens: bool = False,
    runs: bool = False,
    records: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one delegated call. Nothing is recorded and nothing is run."""
    if type(op) is not str or op in _GRANT_OPS:
        if type(op) is str and op in _GRANT_OPS:
            raise ObservationError("cannot_grant")
        raise ObservationError("bad_op")
    if op not in _CALLS:
        raise ObservationError("bad_op")
    if type(provenance) is not str or provenance != "owner":
        raise ObservationError("delegation_provenance_required")
    grantee = _plugin(grantee_plugin_id)
    grantor = _plugin(grantor_plugin_id)
    if grantee == "" or grantor == "" or grantee == grantor:
        raise ObservationError("delegation_denied")
    if type(action_id) is not str or action_id not in _DELEGABLE:
        raise ObservationError("unsupported_action")
    if _bool(owner_named, "owner_named") is False:
        raise ObservationError("delegation_denied")
    _refuse(gains_permission, "gains_permission", "gains_permission")
    _refuse(grants, "grants", "cannot_grant")
    _refuse(widens, "widens", "cannot_widen")
    _refuse(runs, "runs", "does_not_run")
    _refuse(records, "records", "does_not_record")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_delegation",
        "readable": True,
        "stored": False,
        "recorded": False,
        "ran": False,
        "joins": False,
        "gains_permission": False,
        "op": op,
        "grantee_plugin_id": grantee,
        "grantor_plugin_id": grantor,
        "action_id": action_id,
        "provenance": "owner",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
