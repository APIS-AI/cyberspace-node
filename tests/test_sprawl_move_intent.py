"""Move intent observation: both forms, and every refusal."""

from __future__ import annotations

import ast
import inspect
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_move_intent import ObservationError, check_move_intent, movement_transition


def _code(caught: pytest.ExceptionInfo[ObservationError]) -> str:
    return caught.value.code


def _accepted(result: dict[str, object], form: str) -> None:
    assert result == {
        "kind": "move_intent",
        "accepted": True,
        "position_updated": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "form": form,
    }


def test_delta_move_is_accepted() -> None:
    result = check_move_intent(form="delta", dx=1, dy=0, dz=-2)
    _accepted(result, "delta")


def test_absolute_move_is_accepted() -> None:
    result = check_move_intent(form="absolute", target_x=4, target_y=5, target_z=6)
    _accepted(result, "absolute")


def test_zero_components_count_as_present() -> None:
    delta = check_move_intent(form="delta", dx=0, dy=0, dz=0)
    absolute = check_move_intent(
        form="absolute", target_x=0, target_y=0, target_z=0
    )
    _accepted(delta, "delta")
    _accepted(absolute, "absolute")


def test_none_portal_state_is_an_ordinary_move() -> None:
    result = check_move_intent(form="delta", dx=1, dy=2, dz=3, portal_state=None)
    _accepted(result, "delta")


@pytest.mark.parametrize("form", [None, "", "relative", "DELTA", 1])
def test_form_must_be_delta_or_absolute(form: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(
            form=form,
            dx=1,
            dy=0,
            dz=0,
            target_x=1,
            target_y=0,
            target_z=0,
        )
    assert _code(caught) == "intent_missing"


@pytest.mark.parametrize(
    "axes",
    [
        {"dy": 0, "dz": 0},
        {"dx": 1, "dz": 0},
        {"dx": 1, "dy": 0},
    ],
)
def test_delta_requires_every_component(axes: dict[str, int]) -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(form="delta", **axes)
    assert _code(caught) == "intent_missing"


@pytest.mark.parametrize(
    "axes",
    [
        {"target_y": 0, "target_z": 0},
        {"target_x": 1, "target_z": 0},
        {"target_x": 1, "target_y": 0},
    ],
)
def test_absolute_requires_every_component(axes: dict[str, int]) -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(form="absolute", **axes)
    assert _code(caught) == "intent_missing"


def test_outside_node_is_out_of_bounds() -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(form="delta", dx=1, dy=0, dz=0, inside_node=False)
    assert _code(caught) == "out_of_bounds"


def test_blocked_geometry_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(
            form="absolute",
            target_x=1,
            target_y=1,
            target_z=1,
            blocked=True,
        )
    assert _code(caught) == "blocked_geometry"


def test_disallowed_boundary_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(form="delta", dx=1, dy=0, dz=0, boundary_allowed=False)
    assert _code(caught) == "boundary_denied"


@pytest.mark.parametrize("portal_state", ["inactive", "incomplete", "inaccessible"])
def test_bad_portal_is_refused(portal_state: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(form="delta", dx=1, dy=0, dz=0, portal_state=portal_state)
    assert _code(caught) == "portal_denied"


def test_disallowed_room_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(form="delta", dx=1, dy=0, dz=0, room_allowed=False)
    assert _code(caught) == "room_denied"


@pytest.mark.parametrize(
    ("flag", "code"),
    [
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ],
)
def test_money_flags_are_refused(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(form="delta", dx=1, dy=0, dz=0, **{flag: True})
    assert _code(caught) == code


def test_refusal_raises_instead_of_returning_accepted() -> None:
    with pytest.raises(ObservationError) as caught:
        check_move_intent(form="nope")
    assert _code(caught) == "intent_missing"


def test_check_is_keyword_only() -> None:
    parameters = inspect.signature(check_move_intent).parameters
    assert all(
        parameter.kind is inspect.Parameter.KEYWORD_ONLY
        for parameter in parameters.values()
    )
    with pytest.raises(TypeError):
        check_move_intent("delta", dx=1, dy=0, dz=0)  # type: ignore[misc]


def test_module_does_not_import_the_node_runtime() -> None:
    path = Path(__file__).resolve().parents[1] / "src" / "sprawl_move_intent.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imported: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported.append(node.module)
    assert "sprawl_node_runtime" not in imported
    assert all(not name.startswith("sprawl_node") for name in imported)


def test_stay_clears_the_prior_room() -> None:
    assert movement_transition(prior_room_id="room-a", current_room_id="room-a", kind="none") == {
        "changed": False,
        "kind": "none",
        "prior_room_id": None,
        "current_room_id": "room-a",
    }


def test_ordinary_crossing_keeps_the_prior_room() -> None:
    assert movement_transition(prior_room_id="room-a", current_room_id="room-b", kind="ordinary") == {
        "changed": True,
        "kind": "ordinary",
        "prior_room_id": "room-a",
        "current_room_id": "room-b",
    }


def test_later_kind_uses_the_same_record() -> None:
    portal = movement_transition(prior_room_id="room-a", current_room_id="room-b", kind="portal")
    home = movement_transition(prior_room_id="room-a", current_room_id="room-a", kind="home")
    travel = movement_transition(prior_room_id="room-a", current_room_id="room-b", kind="travel")
    assert portal["kind"] == "portal"
    assert portal["changed"] is True
    assert travel["kind"] == "travel"
    assert travel["changed"] is True
    assert travel["prior_room_id"] == "room-a"
    assert home == {
        "changed": False,
        "kind": "home",
        "prior_room_id": None,
        "current_room_id": "room-a",
    }


def test_a_room_change_cannot_use_none() -> None:
    with pytest.raises(ObservationError) as caught:
        movement_transition(prior_room_id="room-a", current_room_id="room-b", kind="none")
    assert _code(caught) == "bad_transition"
