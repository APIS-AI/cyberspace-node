"""Observe one logical wall segment.

protocol/specs/SPRAWL_PARCELS_AND_ROOM_TOPOLOGY_SPEC_V1.md section 12.
The segment is a topology primitive, not a placed wall object.
Transparency stays implicit. One segment has at most one attachment point.
This check writes nothing, keeps no balance, and routes no SOL.
"""

from __future__ import annotations


class WallSegmentError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_FACES = frozenset({"x+", "x-", "y+", "y-", "z+", "z-"})
_DEFAULT_POINT = "point"


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise WallSegmentError("id_missing")
    return value


def _optional_id(value: object) -> str | None:
    if value is None:
        return None
    return _id(value)


def _face(value: object) -> str:
    if type(value) is not str or value not in _FACES:
        raise WallSegmentError("bad_face")
    return value


def _flag(value: object) -> bool:
    if type(value) is not bool:
        raise TypeError("flag")
    return value


def _refused(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise WallSegmentError(code)


def _points(value: object) -> list[object]:
    if value is None:
        return [_DEFAULT_POINT]
    if type(value) is not list or len(value) > 1:
        raise WallSegmentError("extra_attachment")
    copied: list[object] = []
    for point in value:
        if type(point) is dict:
            copied.append(dict(point))
        elif type(point) is list:
            copied.append(list(point))
        else:
            copied.append(point)
    return copied


def check_wall_segment(
    *,
    wall_id: str,
    parcel_id: str,
    cell_face: str,
    phantom: bool = False,
    visible: bool = False,
    sealed: bool = False,
    attachment_points: list[object] | None = None,
    attached_object_id: str | None = None,
    transparency: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Observe one wall segment. The call stores nothing."""
    wall = _id(wall_id)
    parcel = _id(parcel_id)
    face = _face(cell_face)
    if transparency is not None:
        raise WallSegmentError("transparency_flag")
    is_phantom = _flag(phantom)
    is_visible = _flag(visible)
    is_sealed = _flag(sealed)
    _refused(holds_sol, "holds_sol")
    _refused(writes_balance, "writes_balance")
    _refused(routes_sol, "routes_sol")
    points = _points(attachment_points)
    attached = _optional_id(attached_object_id)
    if attached is not None and len(points) != 1:
        raise WallSegmentError("attachment_count")
    return {
        "kind": "wall_segment",
        "event": "wall_segment.observed",
        "wall_id": wall,
        "parcel_id": parcel,
        "cell_face": face,
        "phantom": is_phantom,
        "visible": is_visible,
        "sealed": is_sealed,
        "collision": not is_phantom,
        "traversal_blocked": is_sealed,
        "logical_wall": True,
        "visible_object": False,
        "attachment_point": points[0] if points else None,
        "attachment_count": len(points),
        "attached_object_id": attached,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
