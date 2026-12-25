"""Observe the one main parcel on a node.

protocol/specs/SPRAWL_PARCELS_AND_ROOM_TOPOLOGY_SPEC_V1.md section 5.
The main parcel is not deletable. A node claim is not directory eligibility.
This module writes nothing, keeps no balance, and stores no signature.
"""

from __future__ import annotations


class MainParcelError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = frozenset({"comply", "delete"})


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise MainParcelError(code)


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise MainParcelError("id_missing")
    return value


def _read_parcels(parcels: object) -> list[tuple[str, bool, bool]]:
    if type(parcels) is not list:
        raise MainParcelError("id_missing")
    rows: list[tuple[str, bool, bool]] = []
    for item in parcels:
        if type(item) is not dict:
            raise MainParcelError("id_missing")
        parcel_id = _id(item.get("parcel_id"))
        rows.append((parcel_id, item.get("is_main") is True, item.get("delete") is True))
    return rows


def _one_main(rows: list[tuple[str, bool, bool]]) -> str:
    mains = [parcel_id for parcel_id, is_main, _marked in rows if is_main]
    if len(mains) == 0:
        raise MainParcelError("main_missing")
    if len(mains) > 1:
        raise MainParcelError("main_duplicate")
    return mains[0]


def _delete_subject(rows: list[tuple[str, bool, bool]], main_parcel_id: str) -> str:
    marked = [parcel_id for parcel_id, _is_main, marked in rows if marked]
    if len(marked) > 1:
        raise MainParcelError("bad_action")
    if len(marked) == 1:
        return marked[0]
    non_mains = [parcel_id for parcel_id, is_main, _marked in rows if not is_main]
    if len(non_mains) == 1:
        return non_mains[0]
    if len(non_mains) == 0:
        return main_parcel_id
    raise MainParcelError("bad_action")


def _observation(
    *,
    node_id: str,
    action: str,
    main_parcel_id: str,
    would_delete: bool,
    parcel_id: str | None = None,
) -> dict[str, object]:
    body: dict[str, object] = {
        "node_id": node_id,
        "action": action,
        "main_parcel_id": main_parcel_id,
        "would_delete": would_delete,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "trusts_node_claim": False,
        "directory_listing_eligible": False,
        "listing_decided": False,
    }
    if parcel_id is not None:
        body["parcel_id"] = parcel_id
    return body


def check_main_parcel(
    *,
    node_id: str,
    parcels: list[dict[str, object]],
    action: str,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Report the one main parcel. Nothing is written and nothing is removed."""
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    node = _id(node_id)
    rows = _read_parcels(parcels)
    main_parcel_id = _one_main(rows)
    if type(action) is not str or action not in _ACTIONS:
        raise MainParcelError("bad_action")
    if action == "delete":
        subject = _delete_subject(rows, main_parcel_id)
        if subject == main_parcel_id:
            raise MainParcelError("main_protected")
        return _observation(
            node_id=node,
            action=action,
            main_parcel_id=main_parcel_id,
            would_delete=True,
            parcel_id=subject,
        )
    return _observation(
        node_id=node,
        action=action,
        main_parcel_id=main_parcel_id,
        would_delete=False,
    )
