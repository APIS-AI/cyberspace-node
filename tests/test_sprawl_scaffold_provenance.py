"""Provenance is the pointer. The mint, the wrap, and the bridge stay elsewhere."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_provenance import ObservationError, check_scaffold_provenance


def _provenance(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "object_id": "object-1",
        "artifact_pointer": "sha256:abc",
    }
    payload.update(overrides)
    return check_scaffold_provenance(**payload)


def test_the_pointer_is_the_provenance() -> None:
    result = _provenance()
    assert result == {
        "kind": "scaffold_provenance",
        "readable": True,
        "stored": False,
        "joins": False,
        "names_mint": False,
        "opens_wrap": False,
        "bridge_credit": False,
        "fetches": False,
        "completes_wrap": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "object_id": "object-1",
        "artifact_pointer": "sha256:abc",
    }


def test_an_object_with_no_pointer_still_names_no_mint() -> None:
    result = _provenance(artifact_pointer=None)
    assert result["artifact_pointer"] is None
    assert result["names_mint"] is False
    assert result["opens_wrap"] is False
    assert result["bridge_credit"] is False
    assert result["fetches"] is False
    assert result["completes_wrap"] is False
    assert result["routes_sol"] is False


@pytest.mark.parametrize(
    "flag",
    ["names_mint", "opens_wrap", "bridge_credit"],
)
def test_a_mint_a_wrap_or_a_bridge_credit_is_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _provenance(**{flag: True})
    assert caught.value.code == "own_spec"


def test_a_fetch_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _provenance(fetches=True)
    assert caught.value.code == "does_not_fetch"


def test_completing_a_wrap_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _provenance(completes_wrap=True)
    assert caught.value.code == "does_not_wrap"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _provenance(joins=True)
    assert caught.value.code == "does_not_join"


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
        _provenance(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _provenance(**{flag: True})
    assert caught.value.code == flag
