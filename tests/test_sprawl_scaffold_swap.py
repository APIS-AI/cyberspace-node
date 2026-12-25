"""A viewport swap leaves the node and the protocol alone."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_swap import ObservationError, check_scaffold_swap


def _swap(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "viewport": "wireframe",
    }
    payload.update(overrides)
    return check_scaffold_swap(**payload)


def test_a_wireframe_swap_leaves_the_node_alone() -> None:
    result = _swap()
    assert result == {
        "kind": "scaffold_swap",
        "readable": True,
        "stored": False,
        "joins": False,
        "scaffold_source": True,
        "writes_node": False,
        "changes_protocol": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "viewport": "wireframe",
    }


@pytest.mark.parametrize("viewport", ["wireframe", "neural", "later"])
def test_each_viewport_reads_one_scaffold(viewport: str) -> None:
    result = _swap(viewport=viewport)
    assert result["viewport"] == viewport
    assert result["scaffold_source"] is True
    assert result["writes_node"] is False
    assert result["changes_protocol"] is False
    assert result["joins"] is False


def test_a_bad_viewport_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _swap(viewport="node")
    assert caught.value.code == "bad_viewport"


def test_a_swap_off_the_scaffold_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _swap(scaffold_source=False)
    assert caught.value.code == "one_scaffold"


def test_a_swap_that_writes_the_node_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _swap(writes_node=True)
    assert caught.value.code == "node_untouched"


def test_a_swap_that_changes_the_protocol_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _swap(changes_protocol=True)
    assert caught.value.code == "protocol_untouched"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _swap(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"viewer_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _swap(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _swap(**{flag: True})
    assert caught.value.code == flag
