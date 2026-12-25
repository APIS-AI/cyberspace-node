import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_privacy import ObservationError, check_alh_privacy


def test_defaults_accepted():
    result = check_alh_privacy(bundle_id="bundle-1")
    assert result == {
        "kind": "alh_privacy",
        "readable": True,
        "stored": False,
        "surveillance": False,
        "bundle_id": "bundle-1",
    }


def test_approved_identity_signal_accepted():
    result = check_alh_privacy(
        bundle_id="bundle-1",
        identity_signal=True,
        identity_approved=True,
    )
    assert result == {
        "kind": "alh_privacy",
        "readable": True,
        "stored": False,
        "surveillance": False,
        "bundle_id": "bundle-1",
    }


def _raises(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_alh_privacy(bundle_id="bundle-1", **kwargs)
    assert caught.value.code == code


def test_unscoped():
    _raises("unscoped", scoped_input=False)


def test_hidden_signals():
    _raises("hidden_signals", signals_auditable=False)


def test_identity_signal():
    _raises("identity_signal", identity_signal=True, identity_approved=False)


def test_unsigned():
    _raises("unsigned", signed=False)


def test_unrecorded():
    _raises("unrecorded", identity_recorded=False)


def test_no_fallback():
    _raises("no_fallback", fallback_present=False)


def test_bypass_node():
    _raises("bypass_node", bypass_node=True)


def test_bypass_relay():
    _raises("bypass_relay", bypass_relay=True)


def test_bypass_retention():
    _raises("bypass_retention", bypass_retention=True)


def test_bypass_client():
    _raises("bypass_client", bypass_client=True)


def test_holds_sol():
    _raises("holds_sol", holds_sol=True)


def test_writes_balance():
    _raises("writes_balance", writes_balance=True)


def test_routes_sol():
    _raises("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _raises("dishonest_claim", signed="yes")


def test_positional_call_raises_typeerror():
    with pytest.raises(TypeError):
        check_alh_privacy("bundle-1")
