import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_streaming_boundary import (
    ObservationError,
    check_streaming_boundary,
)


def _valid(**overrides):
    payload = {
        "local_stream": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_streaming_boundary(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_streaming_boundary(**_valid())
    assert result == {
        "kind": "streaming_boundary",
        "readable": True,
        "stored": False,
        "relays_cross_node": False,
        "cadence": "runtime",
    }


def test_local_stream_false_is_not_a_relay():
    result = check_streaming_boundary(**_valid(local_stream=False))
    assert result["readable"] is True
    assert result["relays_cross_node"] is False
    assert result["cadence"] == "runtime"
    assert result["stored"] is False


def test_cross_node_relay():
    _expect("cross_node_relay", cross_node_relay=True)


def test_embedded_stream():
    _expect("embedded_stream", embedded_in_protocol=True)


def test_node_cadence():
    _expect("node_cadence", node_owns_cadence=True)


def test_multiplex_required():
    _expect("multiplex_required", multiplex_required=True)


def test_pipes_not_one():
    _expect("multiplex_required", pipes=2)


def test_auth_contexts_not_one():
    _expect("multiplex_required", auth_contexts=0)


def test_pipes_must_be_integer_one():
    _expect("multiplex_required", pipes=True)
    _expect("multiplex_required", pipes=1.0)
    _expect("multiplex_required", pipes="1")


def test_auth_contexts_must_be_integer_one():
    _expect("multiplex_required", auth_contexts=True)
    _expect("multiplex_required", auth_contexts=1.0)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", local_stream=1)
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", cross_node_relay="yes")
    _expect("dishonest_claim", embedded_in_protocol=None)
    _expect("dishonest_claim", node_owns_cadence=0)
    _expect("dishonest_claim", multiplex_required="true")
    _expect("dishonest_claim", writes_balance="no")
    _expect("dishonest_claim", routes_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_streaming_boundary(True)
