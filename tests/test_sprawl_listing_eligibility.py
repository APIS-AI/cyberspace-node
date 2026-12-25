"""Listing eligibility observes a validated public entry target."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_listing_eligibility import ObservationError, check_listing_eligibility


def _ok(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "target_kind": "parcel",
        "target_id": "parcel-1",
        "x": 1,
        "y": 2,
        "z": 3,
        "public": True,
        "accepts_directory_arrivals": True,
        "target_exists": True,
        "place_exists": True,
        "inside_traversable": True,
        "allows_external_arrivals": True,
        "handshake_ok": True,
    }
    payload.update(overrides)
    return check_listing_eligibility(**payload)


def _closed() -> dict[str, object]:
    return {
        "kind": "listing_eligibility",
        "readable": True,
        "stored": False,
        "registered": True,
        "settles_hold": False,
        "listed": False,
        "teleport_closed": True,
    }


def test_listed_parcel() -> None:
    result = _ok(cache_ttl_seconds=30)
    assert result == {
        "kind": "listing_eligibility",
        "readable": True,
        "stored": False,
        "registered": True,
        "settles_hold": False,
        "listed": True,
        "teleport_closed": False,
    }


def test_listed_room() -> None:
    result = _ok(target_kind="room", target_id="room-1", x=1.5, y=0, z=-2.0)
    assert result["listed"] is True
    assert result["teleport_closed"] is False
    assert result["registered"] is True
    assert result["settles_hold"] is False
    assert result["kind"] == "listing_eligibility"
    assert result["readable"] is True
    assert result["stored"] is False


@pytest.mark.parametrize(
    "flag",
    [
        "target_exists",
        "place_exists",
        "inside_traversable",
        "public",
        "allows_external_arrivals",
        "handshake_ok",
        "accepts_directory_arrivals",
    ],
)
def test_false_validation_stays_registered(flag: str) -> None:
    assert _ok(**{flag: False}) == _closed()


def test_internal_claim() -> None:
    with pytest.raises(ObservationError) as caught:
        _ok(trusts_internal_claim=True)
    assert caught.value.code == "internal_claim"


@pytest.mark.parametrize("target_kind", ["world", "", None])
def test_bad_target(target_kind: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _ok(target_kind=target_kind)
    assert caught.value.code == "bad_target"


def test_bad_target_id() -> None:
    with pytest.raises(ObservationError) as caught:
        _ok(target_id="")
    assert caught.value.code == "bad_target"


@pytest.mark.parametrize(
    "coords",
    [{"x": True}, {"y": False}, {"z": "3"}, {"x": None}],
)
def test_bad_position(coords: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _ok(**coords)
    assert caught.value.code == "bad_position"


@pytest.mark.parametrize("ttl", [-1, True, 1.5, "30"])
def test_bad_ttl(ttl: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _ok(cache_ttl_seconds=ttl)
    assert caught.value.code == "bad_ttl"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_sol_flag(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _ok(**{flag: True})
    assert caught.value.code == flag


def test_non_bool_flag() -> None:
    with pytest.raises(ObservationError) as caught:
        _ok(public=1)
    assert caught.value.code == "dishonest_claim"


def test_positional_call_raises_type_error() -> None:
    with pytest.raises(TypeError):
        check_listing_eligibility(  # type: ignore[misc]
            "node-1",
            "parcel",
            "parcel-1",
            1,
            2,
            3,
            True,
            True,
            True,
            True,
            True,
            True,
            True,
        )
