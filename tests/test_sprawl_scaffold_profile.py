"""The scaffold stays on. Paint is optional. Two cards are not required."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_profile import ObservationError, check_scaffold_profile


def _profile(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "gpu_count": 1,
        "presented": "neural",
        "installed": True,
        "beside_client": True,
        "measured": True,
    }
    payload.update(overrides)
    return check_scaffold_profile(**payload)


def test_one_gpu_can_present_the_paint() -> None:
    result = _profile()
    assert result["kind"] == "scaffold_profile"
    assert result["gpu_count"] == 1
    assert result["presented"] == "neural"
    assert result["scaffold_on"] is True
    assert result["paint_required"] is False
    assert result["requires_two"] is False
    assert result["unmeasured"] is True
    assert result["beside_client"] is True
    assert result["in_sandbox"] is False
    assert result["measured"] is True
    assert result["paints"] is False
    assert result["evicted"] is None
    assert result["stored"] is False
    assert result["joins"] is False


def test_no_gpu_still_shows_the_room() -> None:
    result = _profile(gpu_count=0, presented="scaffold")
    assert result["gpu_count"] == 0
    assert result["presented"] == "scaffold"
    assert result["scaffold_on"] is True
    assert result["paints"] is False


@pytest.mark.parametrize("reason", ["crash", "timeout", "vram", "heavy", "missing"])
def test_an_eviction_falls_back_to_the_scaffold(reason: str) -> None:
    result = _profile(evicted=reason, presented="scaffold")
    assert result["evicted"] == reason
    assert result["presented"] == "scaffold"
    assert result["paints"] is False


def test_a_machine_with_no_gpu_cannot_present_paint() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(gpu_count=0, presented="neural")
    assert caught.value.code == "shows_the_room"


def test_paint_required_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(paint_required=True)
    assert caught.value.code == "paint_optional"


def test_two_cards_are_not_required() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(gpu_count=2, requires_two=True)
    assert caught.value.code == "not_required"


@pytest.mark.parametrize("flag", ["contract_vram", "contract_fps", "contract_swap"])
def test_an_unmeasured_contract_is_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(**{flag: True})
    assert caught.value.code == "unmeasured"


def test_a_sandbox_home_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(in_sandbox=True)
    assert caught.value.code == "not_the_sandbox"


def test_a_renderer_that_is_not_installed_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(installed=False)
    assert caught.value.code == "not_installed"


def test_a_renderer_away_from_the_client_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(beside_client=False)
    assert caught.value.code == "beside_the_client"


def test_an_unmeasured_client_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(measured=False)
    assert caught.value.code == "client_measures"


def test_an_eviction_that_keeps_the_paint_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(evicted="crash", presented="neural")
    assert caught.value.code == "falls_back"


def test_turning_the_scaffold_off_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(scaffold_on=False)
    assert caught.value.code == "scaffold_on"


def test_painting_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(paints=True)
    assert caught.value.code == "does_not_paint"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"viewer_id": None},
        {"gpu_count": -1},
        {"gpu_count": True},
        {"presented": "pixels"},
        {"evicted": "late"},
    ],
)
def test_a_bad_profile_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(**overrides)
    assert caught.value.code in {"id_missing", "bad_profile"}


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _profile(**{flag: True})
    assert caught.value.code == flag
