import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_input_scope import ObservationError, check_alh_input_scope

_BUNDLE = "bundle-alh-1"


def _accepted(signal):
    observed = check_alh_input_scope(bundle_id=_BUNDLE, signal=signal)
    assert observed == {
        "kind": "alh_input_scope",
        "readable": True,
        "stored": False,
        "explicit": True,
        "signal": signal,
        "bundle_id": _BUNDLE,
    }


def _rejected(code, **overrides):
    kwargs = {"bundle_id": _BUNDLE, "signal": "on_collision"}
    kwargs.update(overrides)
    with pytest.raises(ObservationError) as caught:
        check_alh_input_scope(**kwargs)
    assert caught.value.code == code


def test_accept_on_collision():
    _accepted("on_collision")


def test_accept_proximity_trigger():
    _accepted("proximity_trigger")


def test_accept_proximity_tag_match():
    _accepted("proximity_tag_match")


def test_accept_state_delta_available():
    _accepted("state_delta_available")


def test_accept_telemetry_threshold_crossed():
    _accepted("telemetry_threshold_crossed")


def test_accept_local_time_tick():
    _accepted("local_time_tick")


def test_bad_signal():
    _rejected("bad_signal", signal="not_a_signal")


def test_signal_denied():
    _rejected("signal_denied", granted=False)


def test_room_graph():
    _rejected("room_graph", room_graph=True)


def test_participant_enum():
    _rejected("participant_enum", participant_enum=True)


def test_raw_identity():
    _rejected("raw_identity", raw_identity=True)


def test_object_query():
    _rejected("object_query", object_query=True)


def test_room_history():
    _rejected("room_history", room_history=True)


def test_bundle_decides():
    _rejected("bundle_decides", governor_decides=False)


def test_holds_sol():
    _rejected("holds_sol", holds_sol=True)


def test_writes_balance():
    _rejected("writes_balance", writes_balance=True)


def test_routes_sol():
    _rejected("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _rejected("dishonest_claim", granted=1)


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_input_scope(_BUNDLE, "on_collision")
