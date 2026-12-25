"""Observe one host error code.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md sections 10 and 14.3.
A denial is explicit. The wider design names codes the light client
does not return, except permission_denied, which section 14 also names.
A light-client code is the one section 14 lists for that scope, or one
the dispatcher returns for any scope. This check does not return the
error. It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_WIDER = frozenset(
    {
        "capability_unavailable",
        "subscription_not_allowed",
        "surface_not_found",
        "action_not_supported",
        "plugin_unavailable",
        "sandbox_unavailable",
        "invalid_request",
    }
)
_SCOPED = {
    "session": frozenset(
        {
            "schema_rejected",
            "request_rejected",
            "permission_denied",
            "scope_mismatch",
            "identity_mismatch",
        }
    ),
    "owner_network": frozenset(
        {
            "schema_rejected",
            "request_rejected",
            "permission_denied",
            "network_scope_denied",
            "url_rejected",
            "credential_rejected",
        }
    ),
    "owner_files": frozenset(
        {
            "schema_rejected",
            "request_rejected",
            "permission_denied",
            "file_scope_denied",
            "root_not_granted",
            "path_rejected",
            "access_denied",
        }
    ),
}
_DISPATCH = frozenset(
    {
        "unsupported_action",
        "unsupported_signal",
        "unsupported_op",
        "plugin_id_mismatch",
        "delegation_denied",
        "plugin_disabled",
    }
)
_SCOPES = frozenset(_SCOPED)


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _place(code: object, scope: object) -> tuple[str, str | None, bool, bool]:
    if type(code) is not str or code == "":
        raise ObservationError("bad_code")
    if code in _WIDER:
        if scope is not None:
            raise ObservationError("not_the_client")
        return code, None, True, False
    if code == "permission_denied":
        if scope not in _SCOPES:
            raise ObservationError("bad_scope")
        return code, scope, True, True
    if code in _DISPATCH:
        if scope is not None:
            raise ObservationError("bad_scope")
        return code, None, False, True
    matched = [name for name, codes in _SCOPED.items() if code in codes]
    if not matched:
        raise ObservationError("bad_code")
    if type(scope) is not str or scope not in matched:
        raise ObservationError("bad_scope")
    return code, scope, False, True


def check_plugin_host_error(
    *,
    code: str,
    scope: str | None = None,
    silent: bool = False,
    returns: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one denial. The error is not returned."""
    named, named_scope, wider, light = _place(code, scope)
    _refuse(silent, "silent", "explicit_denial")
    _refuse(returns, "returns", "does_not_return")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_host_error",
        "readable": True,
        "stored": False,
        "returns": False,
        "silent": False,
        "explicit": True,
        "code": named,
        "scope": named_scope,
        "wider": wider,
        "light_client": light,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
