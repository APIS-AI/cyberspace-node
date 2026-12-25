"""A checkpoint name is a label. It is not the scaffold contract."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_label import ObservationError, check_scaffold_label


def _label(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "scaffold_id": "scaffold-1",
    }
    payload.update(overrides)
    return check_scaffold_label(**payload)


def test_the_scaffold_stands_with_no_checkpoint() -> None:
    result = _label()
    assert result == {
        "kind": "scaffold_label",
        "readable": True,
        "stored": False,
        "joins": False,
        "measured": False,
        "contract_name": False,
        "contract_latent": False,
        "changes_scaffold": False,
        "runs": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "scaffold_id": "scaffold-1",
        "checkpoint": None,
        "latent_width": None,
        "latent_height": None,
        "other_scaffold_id": None,
    }


def test_a_checkpoint_name_stays_on_the_same_scaffold() -> None:
    result = _label(
        checkpoint="wan",
        other_scaffold_id="scaffold-1",
        latent_width=30,
        latent_height=54,
    )
    assert result["scaffold_id"] == "scaffold-1"
    assert result["other_scaffold_id"] == "scaffold-1"
    assert result["checkpoint"] == "wan"
    assert result["latent_width"] == 30
    assert result["latent_height"] == 54
    assert result["measured"] is False
    assert result["contract_name"] is False
    assert result["contract_latent"] is False
    assert result["runs"] is False


def test_a_different_scaffold_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _label(checkpoint="wan", other_scaffold_id="scaffold-2")
    assert caught.value.code == "leaves_the_scaffold"


@pytest.mark.parametrize("flag", ["contract_name", "contract_latent"])
def test_requiring_the_label_is_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _label(checkpoint="wan", latent_width=30, latent_height=54, **{flag: True})
    assert caught.value.code == "not_the_contract"


def test_a_scaffold_change_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _label(changes_scaffold=True)
    assert caught.value.code == "leaves_the_scaffold"


def test_a_measured_figure_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _label(measured=True)
    assert caught.value.code == "unmeasured"


def test_running_the_model_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _label(runs=True)
    assert caught.value.code == "does_not_run"


@pytest.mark.parametrize(
    "overrides",
    [
        {"latent_width": 30},
        {"latent_height": 54},
        {"latent_width": 0, "latent_height": 54},
        {"latent_width": True, "latent_height": 54},
    ],
)
def test_a_partial_or_empty_latent_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _label(**overrides)
    assert caught.value.code == "bad_latent"


def test_an_empty_checkpoint_name_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _label(checkpoint="")
    assert caught.value.code == "bad_label"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"scaffold_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _label(**overrides)
    assert caught.value.code == "id_missing"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _label(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _label(**{flag: True})
    assert caught.value.code == flag
