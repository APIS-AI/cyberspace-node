"""An object on the card is a label and a position. A mesh stays off it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_object import ObservationError, check_scaffold_object


def _object(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "object_id": "lamp-1",
        "kind": "lamp",
        "owner_id": "owner-1",
        "x": 4,
        "y": 0,
        "z": 1,
    }
    payload.update(overrides)
    return check_scaffold_object(**payload)


def test_an_object_keeps_its_own_kind_and_position() -> None:
    result = _object()
    assert result == {
        "kind": "scaffold_object",
        "readable": True,
        "stored": False,
        "joins": False,
        "rasterizes": False,
        "mesh": False,
        "texture": False,
        "fetches": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "object_id": "lamp-1",
        "object_kind": "lamp",
        "owner_id": "owner-1",
        "x": 4,
        "y": 0,
        "z": 1,
        "artifact_pointer": None,
    }


def test_a_pointer_names_a_shard_and_does_not_fetch() -> None:
    result = _object(artifact_pointer="sha256:abc")
    assert result["artifact_pointer"] == "sha256:abc"
    assert result["fetches"] is False
    assert result["rasterizes"] is False
    assert result["stored"] is False


def test_a_label_that_says_box_is_still_a_label() -> None:
    result = _object(kind="box")
    assert result["object_kind"] == "box"
    assert result["mesh"] is False
    assert result["rasterizes"] is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"primitive": "capsule"},
        {"rotation": 90},
        {"mesh": True},
        {"texture": True},
    ],
)
def test_a_render_field_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _object(**overrides)
    assert caught.value.code == "not_on_the_card"


def test_rasterizing_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _object(rasterizes=True)
    assert caught.value.code == "does_not_rasterize"


def test_an_empty_pointer_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _object(artifact_pointer="")
    assert caught.value.code == "id_missing"


def test_a_non_finite_position_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _object(z=float("nan"))
    assert caught.value.code == "bad_position"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _object(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"object_id": None},
        {"kind": ""},
        {"owner_id": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _object(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _object(**{flag: True})
    assert caught.value.code == flag
