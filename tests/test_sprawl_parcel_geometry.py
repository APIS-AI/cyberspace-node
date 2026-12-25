from __future__ import annotations

import inspect
import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_parcel_geometry as geometry


PARCEL = "parcel-1"
OTHER = "parcel-2"
EXTENTS = {"max_extent_x": 8, "max_extent_y": 8, "max_extent_z": 8}


def _seed(**overrides: object) -> dict[str, object]:
    payload = {
        "parcel_id": PARCEL,
        "cells": [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]],
        "minimum_plot_size": 1,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(EXTENTS)
    payload.update(overrides)
    return geometry.check_parcel_seed(**payload)


def _grow(**overrides: object) -> dict[str, object]:
    payload = {
        "parcel_id": PARCEL,
        "cells": [[0, 0, 0]],
        "added": [[1, 0, 0]],
        "other_cells": [],
        "blocking_walls": [],
        "minimum_plot_size": 1,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(EXTENTS)
    payload.update(overrides)
    return geometry.check_parcel_growth(**payload)


def _against(**overrides: object) -> dict[str, object]:
    payload = {
        "cells": [[0, 0, 0], [1, 0, 0]],
        "other_cells": [[4, 4, 4]],
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return geometry.check_new_seed_against(**payload)


def _member(**overrides: object) -> dict[str, object]:
    payload = {
        "point": [0, 0, 0],
        "parcels": [{"parcel_id": PARCEL, "cells": [[0, 0, 0], [1, 0, 0]]}],
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return geometry.check_parcel_membership(**payload)


def _face(**overrides: object) -> dict[str, object]:
    payload = {
        "source": [0, 0, 0],
        "destination": [1, 0, 0],
        "parcels": [
            {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
            {"parcel_id": OTHER, "cells": [[1, 0, 0]]},
        ],
        "destination_private": False,
        "destination_admitted": False,
        "sealed_walls": [],
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return geometry.check_parcel_face(**payload)


def _room(**overrides: object) -> dict[str, object]:
    payload = {
        "room_id": "room-1",
        "cells": [[0, 0, 0], [1, 0, 0]],
        "parcels": [{"parcel_id": PARCEL, "cells": [[0, 0, 0], [1, 0, 0]]}],
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return geometry.check_room_interior(**payload)


def _refuses(call, code: str, **overrides: object) -> None:
    try:
        call(**overrides)
    except geometry.ParcelGeometryError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _flags(result: dict[str, object]) -> None:
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "bounds" not in result


def test_rectangular_seed() -> None:
    seeded = _seed()
    assert seeded["parcel_id"] == PARCEL
    assert seeded["cells"] == [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]]
    assert seeded["canonical"] == "occupied_cell"
    assert seeded["used_bounds"] is False
    _flags(seeded)
    edge = _seed(cells=[[8, 0, 0]], max_extent_x=8, max_extent_y=0, max_extent_z=0)
    assert edge["cells"] == [[8, 0, 0]]
    negative = _seed(cells=[[-2, -1, 0]], max_extent_x=2, max_extent_y=1, max_extent_z=0)
    assert negative["cells"] == [[-2, -1, 0]]
    assert negative["used_bounds"] is False


def test_l_shape_and_hole_are_not_rectangular() -> None:
    _refuses(
        _seed,
        "not_rectangular",
        cells=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
    )
    hole = [
        [0, 0, 0],
        [1, 0, 0],
        [2, 0, 0],
        [0, 1, 0],
        [2, 1, 0],
        [0, 2, 0],
        [1, 2, 0],
        [2, 2, 0],
    ]
    _refuses(_seed, "not_rectangular", cells=hole)
    _refuses(_seed, "not_rectangular", cells=[])


def test_growth_keeps_old_cells_and_a_connecting_chain() -> None:
    grown = _grow(
        cells=[[0, 0, 0], [0, 1, 0]],
        added=[[0, 2, 0], [0, 3, 0]],
    )
    assert grown["cells"] == [[0, 0, 0], [0, 1, 0], [0, 2, 0], [0, 3, 0]]
    assert grown["canonical"] == "occupied_cell"
    assert grown["used_bounds"] is False
    assert [0, 0, 0] in grown["cells"]
    assert [0, 1, 0] in grown["cells"]
    _flags(grown)
    around = _grow(
        added=[[0, 1, 0]],
        blocking_walls=[{"cell": [0, 0, 0], "face": "x+"}],
    )
    assert around["cells"] == [[0, 0, 0], [0, 1, 0]]


def test_growth_refuses_a_diagonal_and_a_floating_pair() -> None:
    _refuses(_grow, "not_adjacent", added=[[1, 1, 0]])
    _refuses(_grow, "not_adjacent", added=[[1, 1, 0], [2, 1, 0]])
    _refuses(_grow, "not_adjacent", cells=[], added=[[0, 0, 0]])


def test_growth_overlap_is_total() -> None:
    _refuses(_grow, "overlap", added=[[0, 0, 0], [1, 0, 0]])
    _refuses(_grow, "overlap", added=[[1, 0, 0]], other_cells=[[1, 0, 0]])
    _refuses(
        _grow,
        "overlap",
        cells=[[0, 0, 0], [0, 1, 0]],
        added=[[0, 2, 0], [1, 0, 0]],
        other_cells=[[1, 0, 0], [3, 3, 3]],
    )


def test_growth_wall_block() -> None:
    _refuses(
        _grow,
        "blocked_by_wall",
        blocking_walls=[{"cell": [0, 0, 0], "face": "x+"}],
    )
    _refuses(
        _grow,
        "blocked_by_wall",
        added=[[0, 1, 0], [1, 1, 0]],
        blocking_walls=[{"cell": [0, 1, 0], "face": "x+"}],
    )
    _refuses(
        _grow,
        "blocked_by_wall",
        added=[[1, 0, 0]],
        blocking_walls=[{"cell": [1, 0, 0], "face": "x-"}],
    )


def test_submerged_seed() -> None:
    clear = _against()
    assert clear["cells"] == [[0, 0, 0], [1, 0, 0]]
    _flags(clear)
    _refuses(_against, "submerged", other_cells=[[1, 0, 0]])
    _refuses(
        _against,
        "submerged",
        cells=[[0, 0, 0], [1, 0, 0], [2, 0, 0]],
        other_cells=[[9, 9, 9], [2, 0, 0]],
    )


def test_membership_of_a_real_cell() -> None:
    found = _member()
    assert found["parcel_id"] == PARCEL
    assert found["canonical"] == "occupied_cell"
    assert found["used_bounds"] is False
    assert found["outside"] is False
    _flags(found)


def test_membership_misses_an_l_shaped_hole() -> None:
    parcels = [
        {
            "parcel_id": PARCEL,
            "cells": [[0, 0, 0], [1, 0, 0], [0, 1, 0]],
        }
    ]
    missed = _member(point=[1, 1, 0], parcels=parcels)
    assert missed["parcel_id"] is None
    assert missed["outside"] is True
    assert missed["canonical"] == "occupied_cell"
    assert missed["used_bounds"] is False
    _flags(missed)
    occupied = _member(point=[0, 1, 0], parcels=parcels)
    assert occupied["parcel_id"] == PARCEL
    assert occupied["outside"] is False
    empty = _member(point=[3, 3, 3], parcels=[])
    assert empty["parcel_id"] is None
    assert empty["outside"] is True


def test_membership_ambiguous() -> None:
    _refuses(
        _member,
        "ambiguous",
        parcels=[
            {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
            {"parcel_id": OTHER, "cells": [[0, 0, 0], [2, 2, 2]]},
        ],
    )


def test_a_footprint_with_no_height_is_not_a_parcel() -> None:
    _refuses(_seed, "bad_cell", cells=[[0, 0]])
    _refuses(_seed, "bad_cell", cells=[[0, 0, 0, 0]])


def test_height_stops_at_the_listed_cells() -> None:
    ground = [{"parcel_id": PARCEL, "cells": [[0, 0, 0]]}]
    above = _member(point=[0, 0, 1], parcels=ground)
    below = _member(point=[0, 0, -1], parcels=ground)
    assert above["outside"] is True
    assert above["parcel_id"] is None
    assert below["outside"] is True
    stacked = _member(
        point=[0, 0, 1],
        parcels=[
            {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
            {"parcel_id": OTHER, "cells": [[0, 0, 1]]},
        ],
    )
    assert stacked["parcel_id"] == OTHER
    assert stacked["outside"] is False
    assert stacked["used_bounds"] is False
    _flags(stacked)


def test_public_face_does_not_stop_the_move() -> None:
    moved = _face()
    assert moved["source_parcel_id"] == PARCEL
    assert moved["parcel_id"] == OTHER
    assert moved["changed"] is True
    assert moved["face_blocks"] is False
    assert moved["sealed"] is False
    _flags(moved)
    left = _face(
        source=[0, 0, 0],
        destination=[0, 0, 1],
        parcels=[{"parcel_id": PARCEL, "cells": [[0, 0, 0]]}],
    )
    assert left["parcel_id"] is None
    assert left["changed"] is True
    assert left["face_blocks"] is False
    _refuses(
        _grow,
        "blocked_by_wall",
        blocking_walls=[{"cell": [0, 0, 0], "face": "x+"}],
    )


def test_sealed_wall_blocks_and_a_phantom_wall_does_not() -> None:
    _refuses(
        _face,
        "sealed",
        sealed_walls=[{"cell": [0, 0, 0], "face": "x+", "visible": False}],
    )
    walked = _face(sealed_walls=[{"cell": [0, 0, 0], "face": "y+", "visible": True}])
    assert walked["face_blocks"] is False
    assert walked["parcel_id"] == OTHER
    _flags(walked)


def test_private_face_refuses_entry() -> None:
    _refuses(_face, "private_parcel", destination_private=True, destination_admitted=False)
    admitted = _face(destination_private=True, destination_admitted=True)
    assert admitted["parcel_id"] == OTHER
    assert admitted["changed"] is True
    assert admitted["face_blocks"] is False
    _flags(admitted)
    stayed = _face(
        destination=[1, 0, 0],
        parcels=[{"parcel_id": PARCEL, "cells": [[0, 0, 0], [1, 0, 0]]}],
        destination_private=True,
        destination_admitted=False,
    )
    assert stayed["changed"] is False
    assert stayed["parcel_id"] == PARCEL
    assert stayed["face_blocks"] is False


def test_a_diagonal_is_not_a_parcel_face() -> None:
    _refuses(_face, "not_a_face", destination=[1, 1, 0])
    _refuses(_face, "not_a_face", destination=[0, 0, 0])
    _refuses(_face, "not_a_face", destination=[2, 0, 0])


def test_room_interior_stays_inside_one_parcel() -> None:
    built = _room()
    assert built["room_id"] == "room-1"
    assert built["parcel_id"] == PARCEL
    assert built["parcel_face_is_shell"] is False
    assert built["canonical"] == "occupied_cell"
    _flags(built)
    _refuses(_room, "outside_parcel", cells=[[0, 0, 0], [0, 0, 1]])
    _refuses(
        _room,
        "spans_parcels",
        cells=[[0, 0, 0], [0, 0, 1]],
        parcels=[
            {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
            {"parcel_id": OTHER, "cells": [[0, 0, 1]]},
        ],
    )
    _refuses(_room, "empty_room", cells=[])


def test_bounds() -> None:
    _refuses(_seed, "out_of_bounds", cells=[[9, 0, 0]])
    _refuses(_seed, "out_of_bounds", cells=[[0, -9, 0]])
    _refuses(_seed, "out_of_bounds", cells=[[0, 0, 9]])
    _refuses(_grow, "out_of_bounds", added=[[0, 0, -9]])
    _refuses(_grow, "out_of_bounds", cells=[[9, 0, 0]], added=[[9, 1, 0]])


def test_every_refusal_code() -> None:
    codes = {
        "holds_sol": lambda: _refuses(_seed, "holds_sol", holds_sol=True),
        "writes_balance": lambda: _refuses(
            _grow, "writes_balance", writes_balance=True
        ),
        "routes_sol": lambda: _refuses(_against, "routes_sol", routes_sol=True),
        "id_missing": lambda: _refuses(_seed, "id_missing", parcel_id=""),
        "bad_plot_size": lambda: _refuses(_seed, "bad_plot_size", minimum_plot_size=0),
        "bad_extent": lambda: _refuses(_seed, "bad_extent", max_extent_x=-1),
        "bad_cell": lambda: _refuses(_seed, "bad_cell", cells=[[0, 0, True]]),
        "out_of_bounds": lambda: _refuses(_seed, "out_of_bounds", cells=[[9, 0, 0]]),
        "not_rectangular": lambda: _refuses(
            _seed,
            "not_rectangular",
            cells=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
        ),
        "empty_added": lambda: _refuses(_grow, "empty_added", added=[]),
        "overlap": lambda: _refuses(_grow, "overlap", other_cells=[[1, 0, 0]]),
        "bad_wall": lambda: _refuses(
            _grow,
            "bad_wall",
            blocking_walls=[{"cell": [0, 0, 0], "face": "north"}],
        ),
        "not_adjacent": lambda: _refuses(_grow, "not_adjacent", added=[[1, 1, 0]]),
        "blocked_by_wall": lambda: _refuses(
            _grow,
            "blocked_by_wall",
            blocking_walls=[{"cell": [0, 0, 0], "face": "x+"}],
        ),
        "submerged": lambda: _refuses(_against, "submerged", other_cells=[[0, 0, 0]]),
        "ambiguous": lambda: _refuses(
            _member,
            "ambiguous",
            parcels=[
                {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
                {"parcel_id": OTHER, "cells": [[0, 0, 0]]},
            ],
        ),
        "bad_flag": lambda: _refuses(_face, "bad_flag", destination_private="yes"),
        "not_a_face": lambda: _refuses(_face, "not_a_face", destination=[1, 1, 0]),
        "sealed": lambda: _refuses(
            _face,
            "sealed",
            sealed_walls=[{"cell": [0, 0, 0], "face": "x+"}],
        ),
        "private_parcel": lambda: _refuses(
            _face,
            "private_parcel",
            destination_private=True,
        ),
        "empty_room": lambda: _refuses(_room, "empty_room", cells=[]),
        "outside_parcel": lambda: _refuses(_room, "outside_parcel", cells=[[0, 0, 1]]),
        "spans_parcels": lambda: _refuses(
            _room,
            "spans_parcels",
            cells=[[0, 0, 0], [1, 0, 0]],
            parcels=[
                {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
                {"parcel_id": OTHER, "cells": [[1, 0, 0]]},
            ],
        ),
    }
    for code, check in codes.items():
        check()
        assert code
    assert codes.keys() == {
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "id_missing",
        "bad_plot_size",
        "bad_extent",
        "bad_cell",
        "out_of_bounds",
        "not_rectangular",
        "empty_added",
        "overlap",
        "bad_wall",
        "not_adjacent",
        "blocked_by_wall",
        "submerged",
        "ambiguous",
        "bad_flag",
        "not_a_face",
        "sealed",
        "private_parcel",
        "empty_room",
        "outside_parcel",
        "spans_parcels",
    }


def test_money_flags_on_every_call() -> None:
    _refuses(_seed, "holds_sol", holds_sol=True)
    _refuses(_seed, "writes_balance", writes_balance=True)
    _refuses(_seed, "routes_sol", routes_sol=True)
    _refuses(_grow, "holds_sol", holds_sol=True)
    _refuses(_grow, "writes_balance", writes_balance=True)
    _refuses(_grow, "routes_sol", routes_sol=True)
    _refuses(_against, "holds_sol", holds_sol=True)
    _refuses(_against, "writes_balance", writes_balance=True)
    _refuses(_against, "routes_sol", routes_sol=True)
    _refuses(_member, "holds_sol", holds_sol=True)
    _refuses(_member, "writes_balance", writes_balance=True)
    _refuses(_member, "routes_sol", routes_sol=True)
    _refuses(_face, "holds_sol", holds_sol=True)
    _refuses(_face, "writes_balance", writes_balance=True)
    _refuses(_face, "routes_sol", routes_sol=True)
    _refuses(_room, "holds_sol", holds_sol=True)
    _refuses(_room, "writes_balance", writes_balance=True)
    _refuses(_room, "routes_sol", routes_sol=True)


def test_remaining_cell_and_id_refusals() -> None:
    _refuses(_seed, "bad_cell", cells=[[0, 0]])
    _refuses(_seed, "bad_cell", cells=[[0, 0, 0, 0]])
    _refuses(_seed, "bad_cell", cells=[[0, 0, 0], [0, 0, 0]])
    _refuses(_seed, "bad_cell", cells="cell")
    _refuses(_seed, "bad_cell", cells=[[1.0, 0, 0]])
    _refuses(_grow, "bad_cell", added=[[1, 0]])
    _refuses(_grow, "bad_cell", added=[[1, 0, 0], [1, 0, 0]])
    _refuses(_against, "bad_cell", cells=[[0, True, 0]])
    _refuses(_member, "bad_cell", point=[0, 0])
    _refuses(_seed, "bad_plot_size", minimum_plot_size=-3)
    _refuses(_grow, "bad_plot_size", minimum_plot_size=True)
    _refuses(_seed, "id_missing", parcel_id=None)
    _refuses(_grow, "id_missing", parcel_id="")
    _refuses(_member, "id_missing", parcels=[{"cells": [[0, 0, 0]]}])
    _refuses(_grow, "bad_extent", max_extent_y=False)
    _refuses(_grow, "bad_wall", blocking_walls={"cell": [0, 0, 0], "face": "x+"})
    _refuses(_grow, "bad_wall", blocking_walls=[{"cell": [0, 0], "face": "y+"}])
    _refuses(_grow, "empty_added", added=[])


def test_public_functions_are_keyword_only() -> None:
    public = [
        geometry.check_parcel_seed,
        geometry.check_parcel_growth,
        geometry.check_new_seed_against,
        geometry.check_parcel_membership,
        geometry.check_parcel_face,
        geometry.check_room_interior,
    ]
    for function in public:
        signature = inspect.signature(function)
        for name, param in signature.parameters.items():
            assert param.kind is inspect.Parameter.KEYWORD_ONLY
            if name in {"holds_sol", "writes_balance", "routes_sol"}:
                assert param.default is False
        try:
            function("nope")
        except TypeError:
            pass
        else:
            raise AssertionError(function.__name__)
    source = (NODE / "src" / "sprawl_parcel_geometry.py").read_text(encoding="utf-8")
    assert "import sprawl_" not in source
    assert "parcel_rentals" not in source
    assert "for_rent_listings" not in source
