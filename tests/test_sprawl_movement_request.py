"""A player asks. The node decides. The ask is not the position."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_movement_request import ObservationError, check_movement_request


def _delta(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "user_id": "user-1",
        "form": "delta",
        "dx": 1,
        "dy": 0,
        "dz": -1,
        "controlled_by": "node",
    }
    payload.update(overrides)
    return payload


def _absolute(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "user_id": "user-1",
        "form": "absolute",
        "target_x": 3,
        "target_y": 4.5,
        "target_z": 0,
        "controlled_by": "node",
    }
    payload.update(overrides)
    return payload


def test_a_delta_is_an_ask_the_node_would_decide() -> None:
    observed = check_movement_request(**_delta())
    assert observed["kind"] == "movement_request"
    assert observed["form"] == "delta"
    assert observed["dx"] == 1
    assert observed["dy"] == 0
    assert observed["dz"] == -1
    assert observed["target_x"] is None
    assert observed["controlled_by"] == "node"
    assert observed["stored"] is False
    assert observed["accepts"] is False
    assert observed["commits"] is False
    assert observed["dictates"] is False
    assert observed["writes_position"] is False
    assert observed["guess"] is False
    assert observed["granted_write"] is False
    assert "position_x" not in observed
    assert "position_updated" not in observed


def test_an_absolute_request_names_a_target() -> None:
    observed = check_movement_request(**_absolute())
    assert observed["form"] == "absolute"
    assert observed["target_x"] == 3
    assert observed["target_y"] == 4.5
    assert observed["target_z"] == 0
    assert observed["dx"] is None
    assert observed["writes_position"] is False


def test_a_zero_step_is_still_a_request() -> None:
    observed = check_movement_request(**_delta(dx=0, dy=0, dz=0))
    assert observed["dx"] == 0
    assert observed["dy"] == 0
    assert observed["dz"] == 0
    assert observed["accepts"] is False


@pytest.mark.parametrize("field", ("dx", "dy", "dz"))
def test_a_delta_names_every_part(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_delta(**{field: None}))
    assert caught.value.code == "ask_missing"


@pytest.mark.parametrize("field", ("target_x", "target_y", "target_z"))
def test_an_absolute_request_names_every_part(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_absolute(**{field: None}))
    assert caught.value.code == "ask_missing"


@pytest.mark.parametrize("form", ("", "jump", None, 1))
def test_a_request_is_a_delta_or_a_target(form: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_delta(form=form))
    assert caught.value.code == "bad_form"


def test_a_delta_does_not_also_name_a_target() -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_delta(target_x=2))
    assert caught.value.code == "one_form"


def test_an_absolute_request_does_not_also_name_a_step() -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_absolute(dx=1))
    assert caught.value.code == "one_form"


@pytest.mark.parametrize("value", (True, "1", math.nan, math.inf, None))
def test_an_ask_is_a_finite_number(value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_delta(dx=value))
    assert caught.value.code == "ask_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (("node_id", "node_id_missing"), ("user_id", "user_id_missing")),
)
@pytest.mark.parametrize("value", ("", None, 4))
def test_the_request_names_the_node_and_the_player(field: str, code: str, value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_delta(**{field: value}))
    assert caught.value.code == code


@pytest.mark.parametrize("who", ("user", "player", "client", "plugin", "", None))
def test_only_the_node_decides(who: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_delta(controlled_by=who))
    assert caught.value.code == "not_node"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("dictates", "does_not_dictate"),
        ("writes_position", "request_is_not_position"),
        ("accepts", "does_not_accept"),
        ("commits", "does_not_commit"),
        ("guess", "not_a_guess"),
        ("granted_write", "not_a_write"),
        ("joins", "does_not_join"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_request_does_not_become_the_other_records(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_delta(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    ("dictates", "writes_position", "accepts", "commits", "guess", "granted_write"),
)
def test_a_claim_has_to_be_a_bool(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_movement_request(**_delta(**{field: "yes"}))
    assert caught.value.code == field
