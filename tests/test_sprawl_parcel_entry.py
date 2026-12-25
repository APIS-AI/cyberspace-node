"""Parcel entry observation: access before teleport, reshape, public eligibility."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_parcel_entry import (
    ParcelEntryError,
    check_public_entry,
    check_reshape,
    check_teleport,
)


CELLS = ((0, 0, 0), (1, 0, 0))
POINT = (0, 0, 0)


def _entry(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "target": {"parcel_id": "parcel-entry", "x": 0, "y": 0, "z": 0},
        "parcel_exists": True,
        "room_exists": False,
        "inside": True,
        "public": True,
        "accepts_arrivals": True,
        "handshake_ok": True,
        "title": "",
        "node_claims_listed": False,
        "main_parcel_id": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return check_public_entry(**fields)  # type: ignore[arg-type]


def _code(exc: pytest.ExceptionInfo[ParcelEntryError]) -> str:
    return exc.value.code


def _quiet(result: dict[str, object]) -> None:
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["listed_by_node"] is False


def test_access_before_teleport_even_when_inside() -> None:
    with pytest.raises(ParcelEntryError) as caught:
        check_teleport(
            cells=CELLS,
            point=POINT,
            access_checked=False,
            user_admitted=True,
        )
    assert _code(caught) == "access_first"


def test_point_inside_cells_resolves() -> None:
    result = check_teleport(
        cells=CELLS,
        point=POINT,
        access_checked=True,
        user_admitted=True,
    )
    assert result["point"] is POINT
    assert result["resolved"] is True
    _quiet(result)


def test_reshape_drops_point_outside_new_cells() -> None:
    with pytest.raises(ParcelEntryError) as caught:
        check_reshape(cells=((1, 0, 0),), teleport_point=POINT)
    assert _code(caught) == "teleport_outside"


def test_reshape_keeps_point_that_stays_inside() -> None:
    result = check_reshape(cells=CELLS, teleport_point=POINT)
    assert result["point"] is POINT
    assert result["teleport_point"] is POINT
    _quiet(result)


def test_six_public_entry_checks() -> None:
    with pytest.raises(ParcelEntryError) as missing_target:
        _entry(target=None)
    assert _code(missing_target) == "no_target"

    with pytest.raises(ParcelEntryError) as missing_fields:
        _entry(target={"parcel_id": "parcel-entry", "x": 0, "y": 0})
    assert _code(missing_fields) == "target_missing"

    with pytest.raises(ParcelEntryError) as missing_parcel:
        _entry(parcel_exists=False)
    assert _code(missing_parcel) == "target_missing"

    with pytest.raises(ParcelEntryError) as not_inside:
        _entry(inside=False)
    assert _code(not_inside) == "not_inside"

    with pytest.raises(ParcelEntryError) as not_public:
        _entry(public=False)
    assert _code(not_public) == "not_public"

    with pytest.raises(ParcelEntryError) as arrivals:
        _entry(accepts_arrivals=False)
    assert _code(arrivals) == "arrivals_closed"

    with pytest.raises(ParcelEntryError) as handshake:
        _entry(handshake_ok=False)
    assert _code(handshake) == "handshake_failed"


def test_title_does_not_validate_public() -> None:
    for title in ("Main", "Public"):
        with pytest.raises(ParcelEntryError) as caught:
            _entry(public=False, title=title)
        assert _code(caught) == "not_public"
    result = _entry(title="Main", public=True)
    assert result["eligible"] is True
    assert result["used_title"] is False
    assert result["listed"] is False
    _quiet(result)


def test_node_claim_does_not_list() -> None:
    result = _entry(node_claims_listed=True, title="Public")
    assert result["eligible"] is True
    assert result["listed"] is False
    assert result["used_title"] is False
    assert result["main_parcel_required"] is False
    assert result["listed_by_node"] is False
    _quiet(result)


def test_private_main_parcel_may_differ() -> None:
    result = _entry(main_parcel_id="parcel-main")
    assert result["eligible"] is True
    assert result["main_parcel_required"] is False
    assert result["listed"] is False
    _quiet(result)


def test_room_target_does_not_need_a_parcel() -> None:
    result = _entry(
        target={"room_id": "room-lobby", "x": 1, "y": 2, "z": 3},
        parcel_exists=False,
        room_exists=True,
    )
    assert result["eligible"] is True
    assert result["listed"] is False
    _quiet(result)


def test_named_room_must_exist() -> None:
    with pytest.raises(ParcelEntryError) as caught:
        _entry(
            target={
                "parcel_id": "parcel-entry",
                "room_id": "room-missing",
                "x": 0,
                "y": 0,
                "z": 0,
            },
            parcel_exists=True,
            room_exists=False,
        )
    assert _code(caught) == "target_missing"


@pytest.mark.parametrize(
    ("caller", "kwargs", "code"),
    [
        (
            check_teleport,
            {
                "cells": CELLS,
                "point": POINT,
                "access_checked": False,
                "user_admitted": True,
            },
            "access_first",
        ),
        (
            check_teleport,
            {
                "cells": CELLS,
                "point": POINT,
                "access_checked": True,
                "user_admitted": False,
            },
            "access_denied",
        ),
        (
            check_teleport,
            {
                "cells": CELLS,
                "point": (9, 9, 9),
                "access_checked": True,
                "user_admitted": True,
            },
            "outside_parcel",
        ),
        (
            check_reshape,
            {"cells": CELLS, "teleport_point": (4, 4, 4)},
            "teleport_outside",
        ),
        (
            check_public_entry,
            {
                "target": None,
                "parcel_exists": True,
                "room_exists": True,
                "inside": True,
                "public": True,
                "accepts_arrivals": True,
                "handshake_ok": True,
            },
            "no_target",
        ),
        (
            check_public_entry,
            {
                "target": {"x": 0, "y": 0, "z": 0},
                "parcel_exists": True,
                "room_exists": True,
                "inside": True,
                "public": True,
                "accepts_arrivals": True,
                "handshake_ok": True,
            },
            "target_missing",
        ),
        (
            check_public_entry,
            {
                "target": {"parcel_id": "parcel-entry", "x": 0, "y": 0, "z": 0},
                "parcel_exists": True,
                "room_exists": False,
                "inside": False,
                "public": True,
                "accepts_arrivals": True,
                "handshake_ok": True,
            },
            "not_inside",
        ),
        (
            check_public_entry,
            {
                "target": {"parcel_id": "parcel-entry", "x": 0, "y": 0, "z": 0},
                "parcel_exists": True,
                "room_exists": False,
                "inside": True,
                "public": False,
                "accepts_arrivals": True,
                "handshake_ok": True,
                "title": "Public",
            },
            "not_public",
        ),
        (
            check_public_entry,
            {
                "target": {"parcel_id": "parcel-entry", "x": 0, "y": 0, "z": 0},
                "parcel_exists": True,
                "room_exists": False,
                "inside": True,
                "public": True,
                "accepts_arrivals": False,
                "handshake_ok": True,
            },
            "arrivals_closed",
        ),
        (
            check_public_entry,
            {
                "target": {"parcel_id": "parcel-entry", "x": 0, "y": 0, "z": 0},
                "parcel_exists": True,
                "room_exists": False,
                "inside": True,
                "public": True,
                "accepts_arrivals": True,
                "handshake_ok": False,
            },
            "handshake_failed",
        ),
    ],
)
def test_domain_refusal_codes(caller: object, kwargs: dict[str, object], code: str) -> None:
    with pytest.raises(ParcelEntryError) as caught:
        caller(**kwargs)  # type: ignore[operator]
    assert _code(caught) == code


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
@pytest.mark.parametrize(
    ("caller", "kwargs"),
    [
        (
            check_teleport,
            {
                "cells": CELLS,
                "point": POINT,
                "access_checked": True,
                "user_admitted": True,
            },
        ),
        (check_reshape, {"cells": CELLS, "teleport_point": POINT}),
        (
            check_public_entry,
            {
                "target": {"parcel_id": "parcel-entry", "x": 0, "y": 0, "z": 0},
                "parcel_exists": True,
                "room_exists": False,
                "inside": True,
                "public": True,
                "accepts_arrivals": True,
                "handshake_ok": True,
            },
        ),
    ],
)
def test_money_refusal_codes(
    caller: object, kwargs: dict[str, object], flag: str
) -> None:
    fields = dict(kwargs)
    fields[flag] = True
    with pytest.raises(ParcelEntryError) as caught:
        caller(**fields)  # type: ignore[operator]
    assert _code(caught) == flag


def test_public_functions_are_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_teleport(CELLS, POINT, True, True)  # type: ignore[misc]
    with pytest.raises(TypeError):
        check_reshape(CELLS, POINT)  # type: ignore[misc]
    with pytest.raises(TypeError):
        check_public_entry(None, True, True, True, True, True, True)  # type: ignore[misc]
