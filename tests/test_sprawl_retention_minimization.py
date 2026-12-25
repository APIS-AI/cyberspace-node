"""Retention minimization observation tests."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_retention_minimization import (
    ObservationError,
    check_retention_minimization,
)


_HONEST = {
    "kind": "retention_minimization",
    "readable": True,
    "stored": False,
    "minimized": True,
}

_REFUSALS = (
    ("retains_private_key", "private_key"),
    ("retains_plaintext_relay", "plaintext"),
    ("retains_semantic_relay_content", "semantic_content"),
    ("retains_history_forever", "indefinite"),
    ("logs_identity_where_session_suffices", "identity_log"),
    ("merges_tracking_profile", "tracking_profile"),
    ("holds_sol", "holds_sol"),
    ("writes_balance", "writes_balance"),
    ("routes_sol", "routes_sol"),
)


def test_honest_call():
    result = check_retention_minimization()
    assert result == _HONEST
    assert result["kind"] == "retention_minimization"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["minimized"] is True


def test_honest_explicit_false():
    result = check_retention_minimization(
        retains_private_key=False,
        retains_plaintext_relay=False,
        retains_semantic_relay_content=False,
        retains_history_forever=False,
        logs_identity_where_session_suffices=False,
        merges_tracking_profile=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert result == _HONEST


@pytest.mark.parametrize("flag,code", _REFUSALS)
def test_refusal(flag, code):
    with pytest.raises(ObservationError) as caught:
        check_retention_minimization(**{flag: True})
    assert caught.value.code == code


@pytest.mark.parametrize("flag,code", _REFUSALS)
@pytest.mark.parametrize("bad", [None, 0, 1, "yes"])
def test_dishonest_claim(flag, code, bad):
    with pytest.raises(ObservationError) as caught:
        check_retention_minimization(**{flag: bad})
    assert caught.value.code == "dishonest_claim"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_retention_minimization(False)
