"""Observe one network.fetch action.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 14.2.
The permission is network.external and the scope is owner_network.
The destination and the credential come from the scope the owner stored.
The plugin does not send the destination list and does not receive the
secret. A missing owner scope is network_scope_denied. An empty url is
url_rejected. The URL policy stays in client/sprawl_plugin_network.py.
This action is not delegable. This check does not parse a dial, does
not dial, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_MAX_BODY = 1024 * 1024
_MAX_HEADERS = 32


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _headers(value: object) -> int:
    if value is None:
        return 0
    if type(value) is not dict or len(value) > _MAX_HEADERS:
        raise ObservationError("request_rejected")
    for key, item in value.items():
        if type(key) is not str or type(item) is not str:
            raise ObservationError("request_rejected")
    return len(value)


def _body(value: object) -> int:
    if value is None or value == "":
        return 0
    if type(value) is str:
        payload = value.encode("utf-8")
    elif type(value) in (bytes, bytearray):
        payload = bytes(value)
    else:
        raise ObservationError("request_rejected")
    if len(payload) > _MAX_BODY:
        raise ObservationError("request_too_large")
    return len(payload)


def check_plugin_network_fetch(
    *,
    url: str,
    method: object = None,
    headers: object = None,
    body: object = None,
    credential_id: object = None,
    owner_scope: bool = True,
    receives_secret: bool = False,
    dials: bool = False,
    delegates: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one fetch. The URL is not parsed and nothing is dialed."""
    if type(url) is not str or url.strip() == "":
        raise ObservationError("url_rejected")
    if method is None or method == "":
        verb = "GET"
    elif type(method) is str:
        verb = method
    else:
        raise ObservationError("method_rejected")
    if credential_id is None:
        credential = ""
    elif type(credential_id) is str:
        credential = credential_id
    else:
        raise ObservationError("credential_rejected")
    counted = _headers(headers)
    size = _body(body)
    if _bool(owner_scope, "owner_scope") is False:
        raise ObservationError("network_scope_denied")
    _refuse(receives_secret, "receives_secret", "receives_secret")
    _refuse(dials, "dials", "does_not_dial")
    _refuse(delegates, "delegates", "not_delegable")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_network_fetch",
        "readable": True,
        "stored": False,
        "dialed": False,
        "parsed": False,
        "delegable": False,
        "joins": False,
        "action_id": "network.fetch",
        "permission_id": "network.external",
        "scope": "owner_network",
        "method": verb,
        "url": url.strip(),
        "credential_id": credential,
        "header_count": counted,
        "body_bytes": size,
        "receives_secret": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
