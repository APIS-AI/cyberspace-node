import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_trust import (
    ObservationError,
    check_plugin_trust,
)


def _valid(**overrides):
    payload = {
        "plugin_id": "desk.clock",
        "trust_tier": "local_dev",
        "execution_class": "manifest_only",
        "signed": False,
        "marked_untrusted": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_trust(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "plugin_trust",
        "readable": True,
        "stored": False,
        "default": True,
        "escalated": False,
        "local_only": True,
        "tier": "local_dev",
        "plugin_id": "desk.clock",
    }
    result.update(overrides)
    return result


def test_local_dev_accept():
    result = check_plugin_trust(**_valid())
    assert result == _observation()


def test_self_hosted_accept():
    result = check_plugin_trust(
        **_valid(trust_tier="self_hosted", signed=True, marked_untrusted=False)
    )
    assert result == _observation(tier="self_hosted")


def test_distributable_accept():
    result = check_plugin_trust(
        **_valid(trust_tier="distributable", signed=True, marked_untrusted=False)
    )
    assert result == _observation(tier="distributable")


def test_executable_escalation():
    result = check_plugin_trust(
        **_valid(
            trust_tier="self_hosted",
            execution_class="executable",
            signed=True,
            marked_untrusted=False,
        )
    )
    assert result == _observation(
        tier="self_hosted",
        default=False,
        escalated=True,
    )


def test_unsigned_self_hosted():
    _expect("unsigned", trust_tier="self_hosted", signed=False)


def test_unsigned_distributable():
    _expect("unsigned", trust_tier="distributable", signed=False)


def test_unmarked_local_dev():
    _expect("unmarked", marked_untrusted=False)
    _expect("unmarked", signed=True, marked_untrusted=False)


def test_cross_node():
    _expect("deferred", cross_node_governance=True)


def test_sol_flags():
    _expect("holds_sol", holds_sol=True)
    _expect("writes_balance", writes_balance=True)
    _expect("routes_sol", routes_sol=True)


def test_bad_tier():
    _expect("bad_tier", trust_tier="public")
    _expect("bad_tier", trust_tier="")
    _expect("bad_tier", trust_tier=None)


def test_bad_class():
    _expect("bad_class", execution_class="sandbox")
    _expect("bad_class", execution_class="")
    _expect("bad_class", execution_class=None)


def test_bad_plugin():
    _expect("bad_plugin", plugin_id="")
    _expect("bad_plugin", plugin_id=None)


def test_dishonest_claim():
    _expect("dishonest_claim", signed="yes")
    _expect("dishonest_claim", marked_untrusted=1)
    _expect("dishonest_claim", holds_sol=None)
    _expect("dishonest_claim", writes_balance=0)
    _expect("dishonest_claim", routes_sol="no")
    _expect("dishonest_claim", cross_node_governance="yes")


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_plugin_trust("desk.clock", "local_dev", "manifest_only")
