"""Node registry observation tests."""

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_node_registry import ObservationError, check_node_registry


def _claim(**overrides):
    claim = {
        "node_id": "node-1",
        "endpoint": "wss://node.example/sprawl",
        "capabilities": ["room_relay"],
        "reachable": True,
        "metadata": {"display_name": "Node"},
        "relay_role": None,
        "tracks_private_internals": False,
        "tracks_room_transcript": False,
        "tracks_local_tool_behavior": False,
        "includes_private_key": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    claim.update(overrides)
    return claim


def _accepted(node_id="node-1", endpoint="wss://node.example/sprawl"):
    return {
        "kind": "node_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "node_id": node_id,
        "endpoint": endpoint,
    }


def _code(**kwargs):
    with pytest.raises(ObservationError) as caught:
        check_node_registry(**kwargs)
    return caught.value.code


def test_accepted_observation():
    result = check_node_registry(**_claim())
    assert result == _accepted()
    again = check_node_registry(**_claim(reachable=False, capabilities=[], metadata={}))
    assert again == _accepted()
    assert again["stored"] is False
    assert again["registered"] is False


def test_relay_role_none_and_string():
    none_role = check_node_registry(**_claim(relay_role=None))
    string_role = check_node_registry(**_claim(relay_role="comm"))
    assert none_role == _accepted()
    assert string_role == _accepted()
    assert string_role["readable"] is True
    assert string_role["registered"] is False


@pytest.mark.parametrize(
    "overrides,code",
    [
        ({"node_id": ""}, "bad_node"),
        ({"node_id": "   "}, "bad_node"),
        ({"node_id": None}, "bad_node"),
        ({"endpoint": ""}, "bad_endpoint"),
        ({"endpoint": 5}, "bad_endpoint"),
        ({"capabilities": "room_relay"}, "bad_capabilities"),
        ({"capabilities": None}, "bad_capabilities"),
        ({"reachable": "yes"}, "bad_reachable"),
        ({"reachable": 1}, "bad_reachable"),
        ({"metadata": []}, "bad_metadata"),
        ({"metadata": None}, "bad_metadata"),
        ({"relay_role": ""}, "bad_relay_role"),
        ({"relay_role": "   "}, "bad_relay_role"),
        ({"relay_role": 1}, "bad_relay_role"),
        ({"tracks_private_internals": True}, "private_internals"),
        ({"tracks_room_transcript": True}, "room_transcript"),
        ({"tracks_local_tool_behavior": True}, "local_tool"),
        ({"includes_private_key": True}, "private_key"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    ],
)
def test_refusal_codes(overrides, code):
    assert _code(**_claim(**overrides)) == code


def test_non_bool_flag_is_dishonest_claim():
    assert _code(**_claim(holds_sol="yes")) == "dishonest_claim"
    assert _code(**_claim(writes_balance=1)) == "dishonest_claim"
    assert _code(**_claim(routes_sol=None)) == "dishonest_claim"
    assert _code(**_claim(tracks_private_internals=0)) == "dishonest_claim"
    assert _code(**_claim(tracks_room_transcript="no")) == "dishonest_claim"
    assert _code(**_claim(tracks_local_tool_behavior=None)) == "dishonest_claim"
    assert _code(**_claim(includes_private_key=1)) == "dishonest_claim"


def test_positional_call_raises_typeerror():
    with pytest.raises(TypeError):
        check_node_registry(
            "node-1",
            "wss://node.example/sprawl",
            [],
            True,
            {},
        )


def test_module_does_not_import():
    source = Path(__file__).resolve().parents[1].joinpath("sprawl_node_registry.py").read_text()
    tree = ast.parse(source)
    imports = [
        node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
    ]
    assert imports == []
