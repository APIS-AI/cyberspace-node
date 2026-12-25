"""One pointer binds to one object. It does not bleed, and it does not fetch."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_bind import ObservationError, check_scaffold_bind


def _bind(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "object_id": "lamp-1",
        "other_object_id": "table-1",
        "artifact_pointer": "sha256:abc",
        "bound_object_id": "lamp-1",
    }
    payload.update(overrides)
    return check_scaffold_bind(**payload)


def test_a_pointer_stays_on_its_object() -> None:
    result = _bind()
    assert result == {
        "kind": "scaffold_bind",
        "readable": True,
        "stored": False,
        "joins": False,
        "bleeds": False,
        "emote_kv": False,
        "loads_on_node": False,
        "fetches": False,
        "stalls": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "object_id": "lamp-1",
        "other_object_id": "table-1",
        "bound_object_id": "lamp-1",
        "artifact_pointer": "sha256:abc",
    }


def test_the_same_object_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(other_object_id="lamp-1")
    assert caught.value.code == "same_object"


def test_a_binding_that_names_the_other_object_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(bound_object_id="table-1")
    assert caught.value.code == "other_object"


def test_a_bleed_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(bleeds=True)
    assert caught.value.code == "no_bleed"


def test_an_emote_slot_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(emote_kv=True)
    assert caught.value.code == "no_emote_kv"


def test_a_per_scene_checkpoint_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(checkpoint="fps-castle")
    assert caught.value.code == "one_backbone"


def test_a_load_on_the_node_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(loads_on_node=True)
    assert caught.value.code == "not_on_the_node"


@pytest.mark.parametrize(
    "overrides",
    [
        {"size": 5_000_000},
        {"swap_ms": 2},
        {"size": 0, "swap_ms": 0},
    ],
)
def test_a_size_or_a_swap_time_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(**overrides)
    assert caught.value.code == "unmeasured"


def test_a_fetch_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(fetches=True)
    assert caught.value.code == "does_not_fetch"


def test_a_stall_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(stalls=True)
    assert caught.value.code == "does_not_stall"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"object_id": None},
        {"other_object_id": ""},
        {"artifact_pointer": ""},
        {"bound_object_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _bind(**{flag: True})
    assert caught.value.code == flag
