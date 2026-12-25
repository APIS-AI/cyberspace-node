"""A portal shows the current aperture. Prefetch is a choice, not a requirement."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_portal import ObservationError, check_scaffold_portal


def _portal(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "portal_id": "door-1",
        "current_room_id": "room-1",
        "destination_room_id": "room-9",
        "aperture_room_id": "room-1",
        "standing": True,
        "room_current": False,
    }
    payload.update(overrides)
    return check_scaffold_portal(**payload)


def test_standing_in_the_doorway_shows_the_current_aperture() -> None:
    result = _portal()
    assert result["kind"] == "scaffold_portal"
    assert result["current_room_id"] == "room-1"
    assert result["destination_room_id"] == "room-9"
    assert result["aperture_room_id"] == "room-1"
    assert result["standing"] is True
    assert result["room_current"] is False
    assert result["loads_destination"] is False
    assert result["requires_prefetch"] is False
    assert result["prefetch"] is False
    assert result["traverses"] is False
    assert result["completes_wrap"] is False
    assert result["fetches"] is False
    assert result["joins"] is False
    assert result["stored"] is False
    assert result["artifact_pointer"] is None


def test_a_current_destination_may_load_its_shard() -> None:
    result = _portal(standing=False, room_current=True, loads_destination=True)
    assert result["room_current"] is True
    assert result["standing"] is False
    assert result["loads_destination"] is True
    assert result["traverses"] is False
    assert result["joins"] is False


def test_a_budgeted_prefetch_may_load_before_the_room_is_current() -> None:
    result = _portal(prefetch=True, has_budget=True, loads_destination=True)
    assert result["standing"] is True
    assert result["prefetch"] is True
    assert result["has_budget"] is True
    assert result["loads_destination"] is True
    assert result["requires_prefetch"] is False


def test_an_artifact_pointer_names_a_shard_and_does_not_fetch() -> None:
    result = _portal(artifact_pointer="sha256:abc")
    assert result["artifact_pointer"] == "sha256:abc"
    assert result["fetches"] is False
    assert result["completes_wrap"] is False
    assert result["holds_sol"] is False


def test_loading_while_standing_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(loads_destination=True)
    assert caught.value.code == "doorway"


def test_a_prefetch_without_budget_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(prefetch=True, has_budget=False, loads_destination=True)
    assert caught.value.code == "no_budget"


def test_a_required_prefetch_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(requires_prefetch=True)
    assert caught.value.code == "not_required"


def test_an_aperture_from_the_other_room_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(aperture_room_id="room-9")
    assert caught.value.code == "current_room"


def test_the_same_room_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(destination_room_id="room-1")
    assert caught.value.code == "same_room"


def test_standing_in_a_current_destination_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(standing=True, room_current=True)
    assert caught.value.code == "bad_portal"


def test_a_load_that_is_neither_current_nor_a_prefetch_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(standing=False, room_current=False, loads_destination=True)
    assert caught.value.code == "client_policy"


def test_completing_a_wrap_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(completes_wrap=True)
    assert caught.value.code == "does_not_wrap"


def test_a_traverse_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(traverses=True)
    assert caught.value.code == "does_not_traverse"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"portal_id": None},
        {"current_room_id": ""},
        {"artifact_pointer": ""},
        {"standing": "yes"},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(**overrides)
    assert caught.value.code in {"id_missing", "bad_portal"}


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _portal(**{flag: True})
    assert caught.value.code == flag
