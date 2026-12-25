import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_relay_access import (
    ObservationError,
    check_relay_access,
)


def _valid(**overrides):
    payload = {
        "mode": "direct",
        "direct_warned": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_relay_access(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_relay_access(**_valid())
    assert result == {
        "kind": "relay_access",
        "readable": True,
        "stored": False,
        "direct_default": True,
        "mode": "direct",
    }


def test_accepted_relay():
    result = check_relay_access(**_valid(mode="relay", direct_warned=False))
    assert result == {
        "kind": "relay_access",
        "readable": True,
        "stored": False,
        "direct_default": True,
        "mode": "relay",
    }


def test_direct_unwarned():
    _expect("direct_unwarned", direct_warned=False)


def test_protocol_billing():
    _expect("protocol_billing", protocol_billing=True)


def test_plugin_relay_required():
    _expect("protocol_requirement", plugin_relay_required=True)


def test_universal_pipe():
    _expect("universal_pipe", universal_pipe=True)


def test_redesigns_client():
    _expect("redesign", redesigns_client=True)


def test_bad_mode():
    _expect("bad_mode", mode="")


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_relay_access("direct")
