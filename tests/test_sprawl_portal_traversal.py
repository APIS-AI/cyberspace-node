"""Portal traversal observation: placement, activation, access, and refusals."""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_portal_traversal import ObservationError, check_portal_traversal


_MOVE_REFUSAL = "move_refused"


def _traverse(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "both_ends_placed": True,
        "activation_state": "active",
        "access_allowed": True,
        "destination_blocked": False,
        "destination_room_id": "room-garden",
        "destination_anchor": "anchor-gate",
        "source_portal_id": "portal-hall",
        "destination_portal_id": "portal-garden",
        "adjacency_only": False,
        "cooldown_applied": False,
        "capacity_applied": False,
        "fee_collected": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return check_portal_traversal(**fields)  # type: ignore[arg-type]


def _quiet(result: dict[str, object]) -> None:
    assert result["fee_collected"] is False
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False


def _code(caught: pytest.ExceptionInfo[ObservationError]) -> str:
    return caught.value.code


def test_keyword_only() -> None:
    parameters = inspect.signature(check_portal_traversal).parameters
    assert parameters
    assert all(item.kind is inspect.Parameter.KEYWORD_ONLY for item in parameters.values())
    with pytest.raises(TypeError):
        check_portal_traversal(True, "active")  # type: ignore[misc]


def test_valid_traversal() -> None:
    result = _traverse()
    assert result == {
        "kind": "portal_traversal",
        "destination_room_id": "room-garden",
        "destination_anchor": "anchor-gate",
        "source_portal_id": "portal-hall",
        "destination_portal_id": "portal-garden",
        "source_node_id": None,
        "destination_node_id": None,
        "cross_node": False,
        "landing": "destination_portal",
        "cooldown_applied": False,
        "capacity_applied": False,
        "fee_collected": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    _quiet(result)


def test_cooldown_still_traverses() -> None:
    result = _traverse(cooldown_applied=True)
    assert result["kind"] == "portal_traversal"
    assert result["cooldown_applied"] is True
    assert result["capacity_applied"] is False
    assert result["destination_room_id"] == "room-garden"
    _quiet(result)


def test_capacity_still_traverses() -> None:
    result = _traverse(capacity_applied=True)
    assert result["kind"] == "portal_traversal"
    assert result["capacity_applied"] is True
    assert result["cooldown_applied"] is False
    assert result["destination_anchor"] == "anchor-gate"
    _quiet(result)


def test_cooldown_and_capacity_still_traverse() -> None:
    result = _traverse(cooldown_applied=True, capacity_applied=True)
    assert result["kind"] == "portal_traversal"
    assert result["cooldown_applied"] is True
    assert result["capacity_applied"] is True
    _quiet(result)


def test_adjacency_is_not_traversal() -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(adjacency_only=True)
    assert _code(caught) == "adjacency"


def test_missing_ends() -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(both_ends_placed=False)
    assert _code(caught) == "ends_missing"


@pytest.mark.parametrize("activation_state", ["inactive", "deactivated", "activated", "", None])
def test_portal_inactive_is_not_a_move_refusal(activation_state: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(activation_state=activation_state)
    assert _code(caught) == "portal_inactive"
    assert _code(caught) != _MOVE_REFUSAL
    assert _code(caught) != "portal_access_denied"
    assert _code(caught) != "not_traversable"


def test_portal_access_denied_is_distinct() -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(access_allowed=False)
    assert _code(caught) == "portal_access_denied"
    assert _code(caught) != "portal_inactive"
    assert _code(caught) != _MOVE_REFUSAL
    assert _code(caught) != "not_traversable"


def test_destination_blocked() -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(destination_blocked=True)
    assert _code(caught) == "destination_blocked"


@pytest.mark.parametrize(
    "field",
    [
        "destination_room_id",
        "destination_anchor",
        "source_portal_id",
        "destination_portal_id",
    ],
)
@pytest.mark.parametrize("missing", ["", None])
def test_id_missing(field: str, missing: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(**{field: missing})
    assert _code(caught) == "id_missing"


def test_fee_is_not_collected() -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(fee_collected=True)
    assert _code(caught) == "fee_collected"


@pytest.mark.parametrize(
    ("flag", "code"),
    [
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ],
)
def test_money_flags_refuse(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(**{flag: True})
    assert _code(caught) == code


def test_two_nodes_land_on_the_other_portal() -> None:
    result = _traverse(
        source_node_id="node-hall",
        destination_node_id="node-garden",
    )
    assert result["cross_node"] is True
    assert result["landing"] == "destination_portal"
    assert result["destination_portal_id"] == "portal-garden"
    assert result["destination_anchor"] == "anchor-gate"
    assert result["destination_room_id"] == "room-garden"
    assert result["source_node_id"] == "node-hall"
    assert result["destination_node_id"] == "node-garden"
    _quiet(result)
    same = _traverse(source_node_id="node-hall", destination_node_id="node-hall")
    assert same["cross_node"] is False
    assert same["landing"] == "destination_portal"


def test_a_same_node_rule_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(same_node_only=True)
    assert _code(caught) == "same_node_only"
    with pytest.raises(ObservationError) as other:
        _traverse(
            source_node_id="node-hall",
            destination_node_id="node-garden",
            same_node_only=True,
        )
    assert _code(other) == "same_node_only"


@pytest.mark.parametrize(
    "landing",
    ["room_center", "home", "public_entry", "parcel_teleport", "portal-garden", ""],
)
def test_another_landing_is_refused(landing: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(landing=landing)
    assert _code(caught) == "landing"


def test_one_node_without_the_other_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _traverse(source_node_id="node-hall")
    assert _code(caught) == "node_missing"
    with pytest.raises(ObservationError) as other:
        _traverse(destination_node_id="")
    assert _code(other) == "id_missing"


def test_module_does_not_import_the_node_runtime() -> None:
    source = Path(check_portal_traversal.__code__.co_filename).read_text(encoding="utf-8")
    imports = [
        line.strip()
        for line in source.splitlines()
        if line.startswith("import ") or line.startswith("from ")
    ]
    assert imports == ["from __future__ import annotations"]
    assert "sprawl_node_runtime" not in source
