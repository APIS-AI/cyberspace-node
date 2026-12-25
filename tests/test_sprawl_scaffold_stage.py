"""The frame stays on the client. A claimed delta size is unmeasured."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_stage import ObservationError, check_scaffold_stage


def _stage(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "step": "scaffold",
    }
    payload.update(overrides)
    return check_scaffold_stage(**payload)


def test_the_scaffold_step_stays_on_the_client() -> None:
    result = _stage()
    assert result == {
        "kind": "scaffold_stage",
        "readable": True,
        "stored": False,
        "joins": False,
        "returns_frame": False,
        "returns_mask": False,
        "writes_position": False,
        "composites": False,
        "measured": False,
        "runs": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "step": "scaffold",
    }


@pytest.mark.parametrize("step", ["node", "viewport"])
def test_the_node_and_the_viewport_do_not_composite(step: str) -> None:
    result = _stage(step=step)
    assert result["step"] == step
    assert result["composites"] is False
    assert result["returns_frame"] is False
    assert result["writes_position"] is False
    assert result["runs"] is False


def test_the_page_composites() -> None:
    result = _stage(step="page", composites=True)
    assert result["step"] == "page"
    assert result["composites"] is True
    assert result["stored"] is False
    assert result["joins"] is False


def test_a_page_that_does_not_composite_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stage(step="page")
    assert caught.value.code == "page_composites"


def test_a_scaffold_that_composites_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stage(composites=True)
    assert caught.value.code == "page_composites"


@pytest.mark.parametrize(
    ("flag", "code"),
    [
        ("returns_frame", "stays_on_the_client"),
        ("returns_mask", "stays_on_the_client"),
        ("writes_position", "does_not_write"),
        ("runs", "does_not_run"),
    ],
)
def test_a_frame_does_not_return_and_the_check_does_not_run(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _stage(**{flag: True})
    assert caught.value.code == code


def test_a_claimed_delta_size_is_unmeasured() -> None:
    with pytest.raises(ObservationError) as caught:
        _stage(delta_bytes=100)
    assert caught.value.code == "unmeasured"


def test_an_unknown_step_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stage(step="dit")
    assert caught.value.code == "bad_step"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"viewer_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _stage(**overrides)
    assert caught.value.code == "id_missing"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stage(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _stage(**{flag: True})
    assert caught.value.code == flag
