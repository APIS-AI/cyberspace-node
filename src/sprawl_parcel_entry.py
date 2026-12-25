"""Observe parcel teleport landing and public-entry eligibility.

protocol/specs/SPRAWL_PARCELS_AND_ROOM_TOPOLOGY_SPEC_V1.md sections 9 and 10.
Access is decided before a teleport point is resolved. A reshape may not leave
the configured teleport point outside occupied cells. A public entry target is
eligible only when the named parcel or room exists, the point is inside, the
target is public, arrivals are open, and the handshake succeeds. Title text and
a node-local listed claim do not decide listing. The identity server does.
This module writes nothing, holds no balance, and does not delist a node.
"""

from __future__ import annotations

from collections.abc import Mapping


_CELL_KINDS = (list, tuple, set, frozenset)
_COORDS = ("x", "y", "z")


class ParcelEntryError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _money(*, holds_sol: bool, writes_balance: bool, routes_sol: bool) -> None:
    if holds_sol is True:
        raise ParcelEntryError("holds_sol")
    if writes_balance is True:
        raise ParcelEntryError("writes_balance")
    if routes_sol is True:
        raise ParcelEntryError("routes_sol")
    return None


def _as_point(value: object) -> tuple[object, object, object] | None:
    if isinstance(value, Mapping):
        if any(axis not in value for axis in _COORDS):
            return None
        return (value["x"], value["y"], value["z"])
    if type(value) in (tuple, list) and len(value) == 3:
        return (value[0], value[1], value[2])
    return None


def _occupies(cells: object, point: object) -> bool:
    if type(cells) not in _CELL_KINDS:
        return False
    wanted = _as_point(point)
    for cell in cells:
        if cell == point:
            return True
        if wanted is not None and _as_point(cell) == wanted:
            return True
    return False


def _flags(extra: dict[str, object]) -> dict[str, object]:
    result: dict[str, object] = {
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "listed_by_node": False,
    }
    result.update(extra)
    return result


def _eligible_entry() -> dict[str, object]:
    """Success shape for a validated public entry. Not used when there is no target."""
    return _flags(
        {
            "eligible": True,
            "listed": False,
            "used_title": False,
            "main_parcel_required": False,
        }
    )


def _named(target: Mapping[str, object], key: str) -> bool:
    if key not in target:
        return False
    value = target[key]
    if value is None:
        return False
    if type(value) is str and value == "":
        return False
    return True


def check_teleport(
    *,
    cells: object,
    point: object,
    access_checked: bool,
    user_admitted: bool,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Resolve one teleport landing. Access is required before the point is read."""
    if access_checked is not True:
        raise ParcelEntryError("access_first")
    if user_admitted is not True:
        raise ParcelEntryError("access_denied")
    if not _occupies(cells, point):
        raise ParcelEntryError("outside_parcel")
    _money(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    return _flags({"point": point, "resolved": True})


def check_reshape(
    *,
    cells: object,
    teleport_point: object,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Keep a teleport point only when the new occupied cells still contain it."""
    if not _occupies(cells, teleport_point):
        raise ParcelEntryError("teleport_outside")
    _money(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    return _flags({"point": teleport_point, "teleport_point": teleport_point})


def check_public_entry(
    *,
    target: object,
    parcel_exists: bool,
    room_exists: bool,
    inside: bool,
    public: bool,
    accepts_arrivals: bool,
    handshake_ok: bool,
    title: str = "",
    node_claims_listed: bool = False,
    main_parcel_id: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Observe whether one public entry target is eligible. Listing is not decided here."""
    if target is None:
        raise ParcelEntryError("no_target")
    if not isinstance(target, Mapping):
        raise ParcelEntryError("target_missing")
    named_parcel = _named(target, "parcel_id")
    named_room = _named(target, "room_id")
    if not named_parcel and not named_room:
        raise ParcelEntryError("target_missing")
    if any(axis not in target or target[axis] is None for axis in _COORDS):
        raise ParcelEntryError("target_missing")
    if named_parcel and parcel_exists is not True:
        raise ParcelEntryError("target_missing")
    if named_room and room_exists is not True:
        raise ParcelEntryError("target_missing")
    if inside is not True:
        raise ParcelEntryError("not_inside")
    if public is not True:
        raise ParcelEntryError("not_public")
    if accepts_arrivals is not True:
        raise ParcelEntryError("arrivals_closed")
    if handshake_ok is not True:
        raise ParcelEntryError("handshake_failed")
    _money(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    # Title text and a node claim never satisfy public or listing.
    # A private main parcel may differ from this entry parcel.
    _ = (title, node_claims_listed, main_parcel_id)
    return _eligible_entry()
