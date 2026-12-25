import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_fallback import ObservationError, check_alh_fallback

_FALLBACK_MODES = ("greybox", "static_skin", "reduced", "noop", "public_safe")
_REASONS = ("no_backend", "revoked", "budget", "verification", "policy", "lower_trust")


def _call(**overrides):
    kwargs = {
        "bundle_id": "bundle-1",
        "fallback_mode": "noop",
        "reason": "no_backend",
    }
    kwargs.update(overrides)
    return check_alh_fallback(**kwargs)


@pytest.mark.parametrize("fallback_mode", _FALLBACK_MODES)
def test_accepts_each_fallback_mode(fallback_mode):
    out = _call(fallback_mode=fallback_mode)
    assert out == {
        "kind": "alh_fallback",
        "readable": True,
        "stored": False,
        "deterministic": True,
        "fallback_mode": fallback_mode,
        "reason": "no_backend",
        "bundle_id": "bundle-1",
    }
    assert "balance" not in out


@pytest.mark.parametrize("reason", _REASONS)
def test_accepts_each_reason(reason):
    out = _call(reason=reason)
    assert out == {
        "kind": "alh_fallback",
        "readable": True,
        "stored": False,
        "deterministic": True,
        "fallback_mode": "noop",
        "reason": reason,
        "bundle_id": "bundle-1",
    }


def test_bad_bundle():
    with pytest.raises(ObservationError) as empty:
        _call(bundle_id="")
    assert empty.value.code == "bad_bundle"
    with pytest.raises(ObservationError) as non_str:
        _call(bundle_id=None)
    assert non_str.value.code == "bad_bundle"


def test_bad_fallback():
    with pytest.raises(ObservationError) as exc:
        _call(fallback_mode="rendered")
    assert exc.value.code == "bad_fallback"


def test_bad_reason():
    with pytest.raises(ObservationError) as exc:
        _call(reason="unknown")
    assert exc.value.code == "bad_reason"


def test_undeclared():
    with pytest.raises(ObservationError) as exc:
        _call(declared=False)
    assert exc.value.code == "undeclared"


def test_improvised():
    with pytest.raises(ObservationError) as exc:
        _call(improvised=True)
    assert exc.value.code == "improvised"


def test_holds_sol():
    with pytest.raises(ObservationError) as exc:
        _call(holds_sol=True)
    assert exc.value.code == "holds_sol"


def test_writes_balance():
    with pytest.raises(ObservationError) as exc:
        _call(writes_balance=True)
    assert exc.value.code == "writes_balance"


def test_routes_sol():
    with pytest.raises(ObservationError) as exc:
        _call(routes_sol=True)
    assert exc.value.code == "routes_sol"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as exc:
        _call(declared=1)
    assert exc.value.code == "dishonest_claim"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_fallback("bundle-1", "noop", "no_backend")
