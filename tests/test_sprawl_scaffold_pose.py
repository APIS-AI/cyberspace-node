"""A rest pose comes from a zero velocity. Prose stays on the HUD."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_pose import ObservationError, check_scaffold_pose


def _pose(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "participant_id": "body-1",
        "vx": 0,
        "vy": 0,
        "vz": 0,
    }
    payload.update(overrides)
    return check_scaffold_pose(**payload)


def test_a_still_body_invents_a_rest_pose() -> None:
    result = _pose()
    assert result["kind"] == "scaffold_pose"
    assert result["still"] is True
    assert result["rest"] is True
    assert result["pose_name"] is None
    assert result["prose_on_hud"] is False
    assert result["reads_stored_pose"] is False
    assert result["drives"] is False
    assert result["stored"] is False
    assert result["joins"] is False


def test_a_moving_body_is_not_at_rest() -> None:
    result = _pose(vx=1.0, vy=0.0, vz=0.0)
    assert result["still"] is False
    assert result["rest"] is False
    assert result["drives"] is False


def test_prose_stays_on_the_hud() -> None:
    result = _pose(prose="*folds her arms*")
    assert result["prose"] == "*folds her arms*"
    assert result["prose_on_hud"] is True
    assert result["prose_into_model"] is False
    assert result["prose_into_pose"] is False
    assert result["rest"] is True


def test_a_named_pose_is_scoped_and_has_a_lifetime() -> None:
    result = _pose(pose_name="nod", pose_lifetime=2.0, scoped=True, vx=0.2)
    assert result["pose_name"] == "nod"
    assert result["pose_lifetime"] == 2.0
    assert result["scoped"] is True
    assert result["rest"] is False
    assert result["still"] is False
    assert result["drives"] is False


def test_a_stored_pose_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(reads_stored_pose=True)
    assert caught.value.code == "not_stored"


def test_prose_into_the_model_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(prose="*nods*", prose_into_model=True)
    assert caught.value.code == "on_the_hud"


def test_prose_as_a_pose_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(prose="*nods*", prose_into_pose=True)
    assert caught.value.code == "prose_is_not_a_pose"


def test_raw_prose_is_not_a_pose_name() -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(pose_name="*folds her arms*", pose_lifetime=2, scoped=True)
    assert caught.value.code == "bad_pose"


def test_an_unscoped_pose_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(pose_name="wave", pose_lifetime=1, scoped=False)
    assert caught.value.code == "not_scoped"


@pytest.mark.parametrize("lifetime", [None, 0, -1, float("nan")])
def test_a_pose_without_a_lifetime_is_refused(lifetime: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(pose_name="lean", pose_lifetime=lifetime, scoped=True)
    assert caught.value.code == "no_lifetime"


def test_a_lifetime_without_a_pose_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(pose_lifetime=2)
    assert caught.value.code == "no_pose"


def test_driving_the_skeleton_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(drives=True)
    assert caught.value.code == "does_not_drive"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"participant_id": None},
        {"vx": "0"},
        {"prose": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _pose(**{flag: True})
    assert caught.value.code == flag
