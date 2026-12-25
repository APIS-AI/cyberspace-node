"""Observe parcel geometry.

protocol/specs/SPRAWL_PARCELS_AND_ROOM_TOPOLOGY_SPEC_V1.md sections 3, 4, and 4.7.
Cells are plot indices. Extents use those same units. Occupied cells are the
geometry. A parcel does not continue above or below the cells it lists. A
public face does not stop a move. A sealed wall does. A room is an interior
inside one parcel. Derived bounds are not the geometry. This module keeps no
balance and stores no signature.
"""

from __future__ import annotations


class ParcelGeometryError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_FACES = {
    "x+": (1, 0, 0),
    "x-": (-1, 0, 0),
    "y+": (0, 1, 0),
    "y-": (0, -1, 0),
    "z+": (0, 0, 1),
    "z-": (0, 0, -1),
}

_STEPS = tuple(_FACES.values())


def _money(holds_sol: object, writes_balance: object, routes_sol: object) -> None:
    if type(holds_sol) is not bool or holds_sol:
        raise ParcelGeometryError("holds_sol")
    if type(writes_balance) is not bool or writes_balance:
        raise ParcelGeometryError("writes_balance")
    if type(routes_sol) is not bool or routes_sol:
        raise ParcelGeometryError("routes_sol")


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ParcelGeometryError("id_missing")
    return value


def _plot_size(value: object) -> None:
    if type(value) is not int or value < 1:
        raise ParcelGeometryError("bad_plot_size")


def _extent(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ParcelGeometryError("bad_extent")
    return value


def _cell(value: object) -> tuple[int, int, int]:
    if type(value) is not list and type(value) is not tuple:
        raise ParcelGeometryError("bad_cell")
    if len(value) != 3:
        raise ParcelGeometryError("bad_cell")
    coords: list[int] = []
    for item in value:
        if type(item) is not int:
            raise ParcelGeometryError("bad_cell")
        coords.append(item)
    return (coords[0], coords[1], coords[2])


def _cell_list(value: object) -> list[tuple[int, int, int]]:
    if type(value) is not list:
        raise ParcelGeometryError("bad_cell")
    seen: set[tuple[int, int, int]] = set()
    cells: list[tuple[int, int, int]] = []
    for item in value:
        cell = _cell(item)
        if cell in seen:
            raise ParcelGeometryError("bad_cell")
        seen.add(cell)
        cells.append(cell)
    return cells


def _occupied(value: object) -> set[tuple[int, int, int]]:
    if type(value) is not list:
        raise ParcelGeometryError("bad_cell")
    return {_cell(item) for item in value}


def _inside(
    cells: list[tuple[int, int, int]],
    max_extent_x: int,
    max_extent_y: int,
    max_extent_z: int,
) -> None:
    for x, y, z in cells:
        if abs(x) > max_extent_x or abs(y) > max_extent_y or abs(z) > max_extent_z:
            raise ParcelGeometryError("out_of_bounds")


def _filled_box(cells: list[tuple[int, int, int]]) -> None:
    if len(cells) == 0:
        raise ParcelGeometryError("not_rectangular")
    xs = [cell[0] for cell in cells]
    ys = [cell[1] for cell in cells]
    zs = [cell[2] for cell in cells]
    span = (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1) * (max(zs) - min(zs) + 1)
    if span != len(cells):
        raise ParcelGeometryError("not_rectangular")


def _export(cells: list[tuple[int, int, int]]) -> list[list[int]]:
    return [[cell[0], cell[1], cell[2]] for cell in cells]


def _accepted(payload: dict[str, object]) -> dict[str, object]:
    payload["stored"] = False
    payload["holds_sol"] = False
    payload["writes_balance"] = False
    payload["routes_sol"] = False
    return payload


def _edges(blocking_walls: object) -> set[tuple[tuple[int, int, int], tuple[int, int, int]]]:
    if type(blocking_walls) is not list:
        raise ParcelGeometryError("bad_wall")
    edges: set[tuple[tuple[int, int, int], tuple[int, int, int]]] = set()
    for wall in blocking_walls:
        if type(wall) is not dict or "cell" not in wall or "face" not in wall:
            raise ParcelGeometryError("bad_wall")
        face = wall["face"]
        if type(face) is not str or face not in _FACES:
            raise ParcelGeometryError("bad_wall")
        try:
            origin = _cell(wall["cell"])
        except ParcelGeometryError:
            raise ParcelGeometryError("bad_wall") from None
        dx, dy, dz = _FACES[face]
        neighbor = (origin[0] + dx, origin[1] + dy, origin[2] + dz)
        edges.add(tuple(sorted((origin, neighbor))))
    return edges


def _reaches(
    existing: list[tuple[int, int, int]],
    added: list[tuple[int, int, int]],
) -> None:
    if len(existing) == 0:
        raise ParcelGeometryError("not_adjacent")
    pending = set(added)
    seen = set(existing)
    frontier = list(existing)
    while frontier:
        x, y, z = frontier.pop()
        for dx, dy, dz in _STEPS:
            nxt = (x + dx, y + dy, z + dz)
            if nxt in pending and nxt not in seen:
                seen.add(nxt)
                frontier.append(nxt)
    if not pending <= seen:
        raise ParcelGeometryError("not_adjacent")


def _crossed(
    existing: list[tuple[int, int, int]],
    added: list[tuple[int, int, int]],
    edges: set[tuple[tuple[int, int, int], tuple[int, int, int]]],
) -> None:
    occupied = set(existing) | set(added)
    fresh = set(added)
    for left, right in edges:
        if left in occupied and right in occupied and (left in fresh or right in fresh):
            raise ParcelGeometryError("blocked_by_wall")


def check_parcel_seed(
    *,
    parcel_id: str,
    cells: list,
    minimum_plot_size: int,
    max_extent_x: int,
    max_extent_y: int,
    max_extent_z: int,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Accept one filled box. A footprint with no height is not a parcel."""
    _money(holds_sol, writes_balance, routes_sol)
    parcel = _id(parcel_id)
    _plot_size(minimum_plot_size)
    extent_x = _extent(max_extent_x)
    extent_y = _extent(max_extent_y)
    extent_z = _extent(max_extent_z)
    occupied = _cell_list(cells)
    _inside(occupied, extent_x, extent_y, extent_z)
    _filled_box(occupied)
    return _accepted(
        {
            "parcel_id": parcel,
            "cells": _export(occupied),
            "canonical": "occupied_cell",
            "used_bounds": False,
        }
    )


def check_parcel_growth(
    *,
    parcel_id: str,
    cells: list,
    added: list,
    other_cells: list,
    blocking_walls: list,
    minimum_plot_size: int,
    max_extent_x: int,
    max_extent_y: int,
    max_extent_z: int,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Accept one full growth. A refusal leaves the parcel unchanged."""
    _money(holds_sol, writes_balance, routes_sol)
    parcel = _id(parcel_id)
    _plot_size(minimum_plot_size)
    extent_x = _extent(max_extent_x)
    extent_y = _extent(max_extent_y)
    extent_z = _extent(max_extent_z)
    occupied = _cell_list(cells)
    if type(added) is not list:
        raise ParcelGeometryError("bad_cell")
    if len(added) == 0:
        raise ParcelGeometryError("empty_added")
    fresh = _cell_list(added)
    foreign = _occupied(other_cells)
    _inside(occupied, extent_x, extent_y, extent_z)
    _inside(fresh, extent_x, extent_y, extent_z)
    owned = set(occupied)
    for cell in fresh:
        if cell in owned or cell in foreign:
            raise ParcelGeometryError("overlap")
    walls = _edges(blocking_walls)
    _reaches(occupied, fresh)
    _crossed(occupied, fresh, walls)
    return _accepted(
        {
            "parcel_id": parcel,
            "cells": _export(occupied + fresh),
            "canonical": "occupied_cell",
            "used_bounds": False,
        }
    )


def check_new_seed_against(
    *,
    cells: list,
    other_cells: list,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Refuse a seed that sits inside volume another parcel already occupies."""
    _money(holds_sol, writes_balance, routes_sol)
    occupied = _cell_list(cells)
    foreign = _occupied(other_cells)
    for cell in occupied:
        if cell in foreign:
            raise ParcelGeometryError("submerged")
    return _accepted({"cells": _export(occupied)})


def check_parcel_membership(
    *,
    point: list,
    parcels: list,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Resolve one point by occupied-cell containment."""
    _money(holds_sol, writes_balance, routes_sol)
    here = _cell(point)
    if type(parcels) is not list:
        raise ParcelGeometryError("bad_cell")
    matches: list[str] = []
    for parcel in parcels:
        if type(parcel) is not dict:
            raise ParcelGeometryError("id_missing")
        parcel_key = _id(parcel.get("parcel_id"))
        if here in _occupied(parcel.get("cells")):
            matches.append(parcel_key)
    if len(matches) > 1:
        raise ParcelGeometryError("ambiguous")
    if len(matches) == 1:
        return _accepted(
            {
                "parcel_id": matches[0],
                "canonical": "occupied_cell",
                "used_bounds": False,
                "outside": False,
            }
        )
    return _accepted(
        {
            "parcel_id": None,
            "canonical": "occupied_cell",
            "used_bounds": False,
            "outside": True,
        }
    )


def _parcel_id_at(point: list[int], parcels: list) -> str | None:
    found = check_parcel_membership(point=point, parcels=parcels)
    if found["outside"] is True:
        return None
    parcel_id = found["parcel_id"]
    if type(parcel_id) is not str:
        raise ParcelGeometryError("id_missing")
    return parcel_id


def _face_step(source: object, destination: object) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    origin = _cell(source)
    landing = _cell(destination)
    steps = [abs(origin[index] - landing[index]) for index in range(3)]
    if steps.count(1) != 1 or steps.count(0) != 2:
        raise ParcelGeometryError("not_a_face")
    return origin, landing


def check_parcel_face(
    *,
    source: list,
    destination: list,
    parcels: list,
    destination_private: bool,
    destination_admitted: bool,
    sealed_walls: list,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Let a move cross a public parcel face. A sealed wall still blocks.

    Entry into a private parcel stops when the identity is not admitted.
    A step that stays inside one parcel is not that entry. Growth across a
    wall stays on check_parcel_growth. This check does not store the move.
    """
    _money(holds_sol, writes_balance, routes_sol)
    if type(destination_private) is not bool or type(destination_admitted) is not bool:
        raise ParcelGeometryError("bad_flag")
    origin, landing = _face_step(source, destination)
    if tuple(sorted((origin, landing))) in _edges(sealed_walls):
        raise ParcelGeometryError("sealed")
    source_id = _parcel_id_at([origin[0], origin[1], origin[2]], parcels)
    landing_id = _parcel_id_at([landing[0], landing[1], landing[2]], parcels)
    entered = landing_id is not None and landing_id != source_id
    if entered and destination_private and not destination_admitted:
        raise ParcelGeometryError("private_parcel")
    return _accepted(
        {
            "source_parcel_id": source_id,
            "parcel_id": landing_id,
            "changed": source_id != landing_id,
            "face_blocks": False,
            "sealed": False,
        }
    )


def check_room_interior(
    *,
    room_id: str,
    cells: list,
    parcels: list,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """A room is a built interior inside one parcel. The parcel face is not the shell."""
    _money(holds_sol, writes_balance, routes_sol)
    room = _id(room_id)
    occupied = _cell_list(cells)
    if len(occupied) == 0:
        raise ParcelGeometryError("empty_room")
    owners: list[str] = []
    for cell in occupied:
        parcel_id = _parcel_id_at([cell[0], cell[1], cell[2]], parcels)
        if parcel_id is None:
            raise ParcelGeometryError("outside_parcel")
        owners.append(parcel_id)
    if len(set(owners)) != 1:
        raise ParcelGeometryError("spans_parcels")
    return _accepted(
        {
            "room_id": room,
            "parcel_id": owners[0],
            "parcel_face_is_shell": False,
            "canonical": "occupied_cell",
        }
    )
