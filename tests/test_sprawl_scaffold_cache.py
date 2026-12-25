"""A shard file sits in the client cache. Dropping it leaves the pointer."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_cache import ObservationError, check_scaffold_cache


def _cache(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "object_id": "object-1",
        "artifact_pointer": "sha256:abc",
        "cached": True,
        "dropped": False,
        "presented": "neural",
    }
    payload.update(overrides)
    return check_scaffold_cache(**payload)


def test_a_cached_file_may_present_the_paint() -> None:
    result = _cache()
    assert result == {
        "kind": "scaffold_cache",
        "readable": True,
        "stored": False,
        "joins": False,
        "on_node": False,
        "fetches": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "object_id": "object-1",
        "artifact_pointer": "sha256:abc",
        "cached": True,
        "dropped": False,
        "presented": "neural",
    }


def test_a_cached_file_may_still_present_the_scaffold() -> None:
    result = _cache(presented="scaffold")
    assert result["cached"] is True
    assert result["presented"] == "scaffold"
    assert result["fetches"] is False
    assert result["on_node"] is False


def test_dropping_the_file_leaves_the_pointer() -> None:
    result = _cache(cached=False, dropped=True, presented="scaffold")
    assert result["cached"] is False
    assert result["dropped"] is True
    assert result["presented"] == "scaffold"
    assert result["artifact_pointer"] == "sha256:abc"
    assert result["stored"] is False
    assert result["fetches"] is False


def test_a_missing_file_presents_the_scaffold() -> None:
    result = _cache(cached=False, dropped=False, presented="scaffold")
    assert result["cached"] is False
    assert result["dropped"] is False
    assert result["presented"] == "scaffold"
    assert result["artifact_pointer"] == "sha256:abc"


def test_paint_without_the_file_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _cache(cached=False, presented="neural")
    assert caught.value.code == "scaffold_frame"


def test_paint_after_a_drop_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _cache(cached=False, dropped=True, presented="neural")
    assert caught.value.code == "scaffold_frame"


def test_a_dropped_file_that_is_still_cached_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _cache(cached=True, dropped=True, presented="scaffold")
    assert caught.value.code == "bad_cache"


def test_a_weight_on_the_node_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _cache(on_node=True)
    assert caught.value.code == "not_on_the_node"


def test_fetching_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _cache(fetches=True)
    assert caught.value.code == "does_not_fetch"


def test_an_unknown_presentation_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _cache(presented="mesh")
    assert caught.value.code == "bad_cache"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"object_id": None},
        {"artifact_pointer": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _cache(**overrides)
    assert caught.value.code == "id_missing"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _cache(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _cache(**{flag: True})
    assert caught.value.code == flag
