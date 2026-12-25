import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_node_edge import ObservationError, check_node_edge


def _expect(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_node_edge(**kwargs)
    assert caught.value.code == code


def test_hit_edge():
    result = check_node_edge(user_id="walker", event="hit_edge", blocked=True)
    assert result == {
        "kind": "node_edge",
        "readable": True,
        "stored": False,
        "ejects": False,
        "event": "hit_edge",
        "user_id": "walker",
    }
    assert "balance" not in result


def test_outside_bounds():
    result = check_node_edge(
        user_id="walker",
        event="outside_bounds",
        go_home=True,
    )
    assert result["event"] == "outside_bounds"
    assert result["user_id"] == "walker"
    assert result["ejects"] is False
    assert result["stored"] is False
    assert result["kind"] == "node_edge"
    assert result["readable"] is True


def test_inside():
    result = check_node_edge(user_id="walker", event="inside")
    assert result == {
        "kind": "node_edge",
        "readable": True,
        "stored": False,
        "ejects": False,
        "event": "inside",
        "user_id": "walker",
    }


def test_bad_user():
    _expect("bad_user", user_id="", event="inside")
    _expect("bad_user", user_id=None, event="inside")


def test_bad_event():
    _expect("bad_event", user_id="walker", event="teleport")
    _expect("bad_event", user_id="walker", event="")


def test_not_blocked():
    _expect("not_blocked", user_id="walker", event="hit_edge", blocked=False)


def test_eject_on_edge():
    _expect(
        "eject_on_edge",
        user_id="walker",
        event="hit_edge",
        blocked=True,
        eject=True,
    )


def test_stay_outside():
    _expect(
        "stay_outside",
        user_id="walker",
        event="outside_bounds",
        go_home=False,
    )


def test_still_blocked():
    _expect(
        "still_blocked",
        user_id="walker",
        event="outside_bounds",
        go_home=True,
        blocked=True,
    )


def test_bad_inside_blocked():
    _expect("bad_inside", user_id="walker", event="inside", blocked=True)


def test_bad_inside_go_home():
    _expect("bad_inside", user_id="walker", event="inside", go_home=True)


def test_holds_sol():
    _expect("holds_sol", user_id="walker", event="inside", holds_sol=True)


def test_writes_balance():
    _expect(
        "writes_balance",
        user_id="walker",
        event="inside",
        writes_balance=True,
    )


def test_routes_sol():
    _expect("routes_sol", user_id="walker", event="inside", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", user_id="walker", event="inside", blocked=1)
    _expect("dishonest_claim", user_id="walker", event="hit_edge", blocked="yes")
    _expect("dishonest_claim", user_id="walker", event="inside", go_home=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_node_edge("walker", "inside")
