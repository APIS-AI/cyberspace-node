from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_wall_segment as walls


def _wall(**overrides: object) -> dict[str, object]:
    payload = {
        "wall_id": "wall-1",
        "parcel_id": "parcel-1",
        "cell_face": "y+",
        "phantom": False,
        "visible": False,
        "sealed": False,
        "attachment_points": None,
        "attached_object_id": None,
        "transparency": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return walls.check_wall_segment(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _wall(**overrides)
    except walls.WallSegmentError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_default_invisible_wall() -> None:
    seen = _wall()
    assert seen == {
        "kind": "wall_segment",
        "event": "wall_segment.observed",
        "wall_id": "wall-1",
        "parcel_id": "parcel-1",
        "cell_face": "y+",
        "phantom": False,
        "visible": False,
        "sealed": False,
        "collision": True,
        "traversal_blocked": False,
        "logical_wall": True,
        "visible_object": False,
        "attachment_point": "point",
        "attachment_count": 1,
        "attached_object_id": None,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "transparency" not in seen


def test_phantom_without_collision() -> None:
    seen = _wall(phantom=True)
    assert seen["phantom"] is True
    assert seen["collision"] is False
    assert seen["sealed"] is False
    assert seen["traversal_blocked"] is False
    assert seen["visible"] is False
    assert seen["logical_wall"] is True
    assert seen["visible_object"] is False


def test_sealed_traversal() -> None:
    seen = _wall(sealed=True)
    assert seen["sealed"] is True
    assert seen["traversal_blocked"] is True
    assert seen["phantom"] is False
    assert seen["collision"] is True
    assert seen["logical_wall"] is True
    assert seen["visible_object"] is False


def test_both_flags() -> None:
    seen = _wall(phantom=True, sealed=True, visible=True)
    assert seen["phantom"] is True
    assert seen["sealed"] is True
    assert seen["collision"] is False
    assert seen["traversal_blocked"] is True
    assert seen["visible"] is True
    assert seen["visible_object"] is False
    assert seen["logical_wall"] is True
    assert seen["stored"] is False


def test_second_attachment_point() -> None:
    _refuses("extra_attachment", attachment_points=["stud-a", "stud-b"])
    _refuses("extra_attachment", attachment_points=["a", "b", "c"])
    _refuses(
        "extra_attachment",
        attachment_points=["a", "b"],
        attached_object_id="obj-1",
    )


def test_transparency_flag() -> None:
    _refuses("transparency_flag", transparency=True)
    _refuses("transparency_flag", transparency=False)
    _refuses("transparency_flag", transparency=0)
    _refuses("transparency_flag", transparency="clear")
    seen = _wall(transparency=None)
    assert "transparency" not in seen


def test_zero_points_without_object() -> None:
    seen = _wall(attachment_points=[])
    assert seen["attachment_count"] == 0
    assert seen["attachment_point"] is None
    assert seen["attached_object_id"] is None
    assert seen["logical_wall"] is True
    assert seen["visible_object"] is False
    assert seen["stored"] is False


def test_attached_object_uses_the_one_point() -> None:
    supplied = [{"name": "stud"}]
    seen = _wall(attachment_points=supplied, attached_object_id="obj-1")
    assert seen["attachment_count"] == 1
    assert seen["attachment_point"] == {"name": "stud"}
    assert seen["attachment_point"] is not supplied[0]
    assert seen["attached_object_id"] == "obj-1"
    assert seen["visible_object"] is False
    assert seen["logical_wall"] is True
    supplied[0]["name"] = "changed"
    assert seen["attachment_point"] == {"name": "stud"}


def test_every_face() -> None:
    for face in ("x+", "x-", "y+", "y-", "z+", "z-"):
        seen = _wall(cell_face=face)
        assert seen["cell_face"] == face
        assert seen["collision"] is True
        assert seen["traversal_blocked"] is False


def test_keyword_only() -> None:
    try:
        walls.check_wall_segment("wall-1", "parcel-1", "y+")  # type: ignore[misc]
    except TypeError:
        return
    raise AssertionError("positional")


def test_writes_nothing() -> None:
    before = set(vars(walls))
    seen = _wall()
    again = _wall()
    assert set(vars(walls)) == before
    assert again == seen
    assert again is not seen
    assert seen["stored"] is False
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    assert seen["routes_sol"] is False


def test_every_refusal_code() -> None:
    _refuses("id_missing", wall_id="")
    _refuses("id_missing", wall_id=None)
    _refuses("id_missing", wall_id=1)
    _refuses("id_missing", parcel_id="")
    _refuses("id_missing", parcel_id=None)
    _refuses("id_missing", parcel_id=2)
    _refuses("id_missing", attached_object_id="")
    _refuses("id_missing", attached_object_id=3)
    _refuses("bad_face", cell_face="x")
    _refuses("bad_face", cell_face="X+")
    _refuses("bad_face", cell_face="")
    _refuses("bad_face", cell_face=None)
    _refuses("bad_face", cell_face="up")
    _refuses("bad_face", cell_face="z")
    _refuses("transparency_flag", transparency=True)
    _refuses("transparency_flag", transparency="opaque")
    _refuses("extra_attachment", attachment_points=["one", "two"])
    _refuses("extra_attachment", attachment_points="point")
    _refuses("attachment_count", attachment_points=[], attached_object_id="obj-1")
    _refuses("holds_sol", holds_sol=True)
    _refuses("writes_balance", writes_balance=True)
    _refuses("routes_sol", routes_sol=True)
    _refuses("holds_sol", holds_sol=1)
    _refuses("writes_balance", writes_balance="yes")
    _refuses("routes_sol", routes_sol=1)
