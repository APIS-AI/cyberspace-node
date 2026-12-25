"""Observe artifacts.list.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 14.2.
The permission is datapipes.artifacts.read and the scope is the session.
An empty parcel_id is scope_mismatch. The list is what is rezzed on that
parcel. It does not read the document and it does not return a path.
This action is not delegable. This check does not list the artifacts,
does not join, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def check_plugin_artifact_list(
    *,
    parcel_id: str,
    reads_document: bool = False,
    returns_path: bool = False,
    lists: bool = False,
    delegates: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one artifact list. No items are returned."""
    if type(parcel_id) is not str or parcel_id.strip() == "":
        raise ObservationError("scope_mismatch")
    _refuse(reads_document, "reads_document", "reads_document")
    _refuse(returns_path, "returns_path", "returns_path")
    _refuse(lists, "lists", "does_not_list")
    _refuse(delegates, "delegates", "not_delegable")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_artifact_list",
        "readable": True,
        "stored": False,
        "listed": False,
        "reads_document": False,
        "returns_path": False,
        "delegable": False,
        "joins": False,
        "action_id": "artifacts.list",
        "permission_id": "datapipes.artifacts.read",
        "scope": "session",
        "parcel_id": parcel_id.strip(),
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
