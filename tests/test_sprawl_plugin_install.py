import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_install import (
    ObservationError,
    check_plugin_install,
)


def _valid(**overrides):
    payload = {
        "required": True,
        "signature_ok": True,
        "operator_enables": True,
        "policy": "refuse_connect",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_install(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "plugin_install",
        "readable": True,
        "stored": False,
        "installed": False,
        "enabled": False,
        "policy": "refuse_connect",
        "features_blocked": False,
    }
    result.update(overrides)
    return result


def test_accepted():
    result = check_plugin_install(**_valid())
    assert result == _observation()


def test_connect_read_only():
    result = check_plugin_install(**_valid(policy="connect_read_only"))
    assert result == _observation(policy="connect_read_only")


def test_escalate_to_operator():
    result = check_plugin_install(**_valid(policy="escalate_to_operator"))
    assert result == _observation(policy="escalate_to_operator")


def test_features_blocked_when_signature_fails():
    result = check_plugin_install(**_valid(signature_ok=False))
    assert result == _observation(features_blocked=True)


def test_features_blocked_when_operator_declines():
    result = check_plugin_install(**_valid(operator_enables=False))
    assert result == _observation(features_blocked=True)


def test_features_blocked_when_required_and_both_fail():
    result = check_plugin_install(
        **_valid(signature_ok=False, operator_enables=False)
    )
    assert result == _observation(features_blocked=True)


def test_features_open_when_not_required():
    result = check_plugin_install(
        **_valid(required=False, signature_ok=False, operator_enables=False)
    )
    assert result == _observation(features_blocked=False)


def test_headless_auto_does_not_enable():
    result = check_plugin_install(
        **_valid(
            headless_auto=True,
            trust_match=True,
            sandboxed=True,
            policy_permits_auto=True,
        )
    )
    assert result == _observation()


def test_auto_install():
    _expect("auto_install", auto_install=True)


def test_silent_execute():
    _expect("silent_execute", silent_execute=True)


def test_alters_protocol():
    _expect("alters_protocol", alters_protocol=True)


def test_bad_policy():
    _expect("bad_policy", policy="install")
    _expect("bad_policy", policy="")
    _expect("bad_policy", policy=None)


def test_auto_accept():
    _expect("auto_accept", headless_auto=True)
    _expect("auto_accept", headless_auto=True, trust_match=True)
    _expect("auto_accept", headless_auto=True, trust_match=True, sandboxed=True)
    _expect(
        "auto_accept",
        headless_auto=True,
        sandboxed=True,
        policy_permits_auto=True,
    )


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", required=1)
    _expect("dishonest_claim", signature_ok="yes")
    _expect("dishonest_claim", operator_enables=None)
    _expect("dishonest_claim", auto_install=1)
    _expect("dishonest_claim", silent_execute=0)
    _expect("dishonest_claim", alters_protocol=None)
    _expect("dishonest_claim", headless_auto=1)
    _expect("dishonest_claim", trust_match=1)
    _expect("dishonest_claim", sandboxed=None)
    _expect("dishonest_claim", policy_permits_auto="yes")
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=0)
    _expect("dishonest_claim", routes_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_plugin_install(True, True, True, "refuse_connect")
