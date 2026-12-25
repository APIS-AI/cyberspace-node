import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_portal_asset import ObservationError, check_portal_asset


def _valid(**overrides):
    payload = {
        "portal_id": "portal-hall",
        "part_count": 2,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_portal_asset(**_valid(**overrides))
    assert caught.value.code == code


def test_two_parts_are_not_placed():
    result = check_portal_asset(**_valid(placing=False, room_edit=False))
    assert result == {
        "kind": "portal_asset",
        "readable": True,
        "stored": False,
        "parts": 2,
        "balance": False,
        "portal_id": "portal-hall",
    }


def test_placement_with_room_edit():
    result = check_portal_asset(**_valid(placing=True, room_edit=True))
    assert result == {
        "kind": "portal_asset",
        "readable": True,
        "stored": False,
        "parts": 2,
        "balance": False,
        "portal_id": "portal-hall",
    }


def test_bad_portal():
    _expect("bad_portal", portal_id="")
    _expect("bad_portal", portal_id=None)


def test_bad_parts():
    _expect("bad_parts", part_count=1)
    _expect("bad_parts", part_count=0)
    _expect("bad_parts", part_count=3)
    _expect("bad_parts", part_count="2")


def test_part_count_bool_is_dishonest_claim():
    _expect("dishonest_claim", part_count=True)
    _expect("dishonest_claim", part_count=False)


def test_no_room_edit():
    _expect("no_room_edit", placing=True)
    _expect("no_room_edit", placing=True, room_edit=False)


def test_early_trade():
    _expect("early_trade", trade_before_signature=True)


def test_rent_balance():
    _expect("rent_balance", rent_balance=True)


def test_possession_places():
    _expect("possession_places", possession_places=True)


def test_attachment_footprint():
    _expect("attachment_footprint", attachment_changes_footprint=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_non_bool_dishonest_claim():
    _expect("dishonest_claim", placing="yes")
    _expect("dishonest_claim", room_edit=1)
    _expect("dishonest_claim", trade_before_signature="true")
    _expect("dishonest_claim", rent_balance=0)
    _expect("dishonest_claim", possession_places=None)
    _expect("dishonest_claim", attachment_changes_footprint="no")
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=1)
    _expect("dishonest_claim", routes_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_portal_asset("portal-hall", 2)
