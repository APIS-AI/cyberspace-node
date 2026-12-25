import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_badge_display import (
    ObservationError,
    check_badge_display,
)


CROWN = "\U0001f451"


def _expect(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_badge_display(**kwargs)
    assert caught.value.code == code


def test_badge_and_overlay():
    result = check_badge_display(
        canonical_display="Alice Mercer",
        overlay="OpenAI",
        badge=CROWN,
    )
    assert result == {
        "kind": "badge_display",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": "Alice Mercer",
        "canonical_name_key": "alice mercer",
        "authoritative_display_name": CROWN + " Alice Mercer OpenAI",
        "continuity_unchanged": True,
    }


def test_canonical_only():
    result = check_badge_display(canonical_display="Alice Mercer")
    assert result["authoritative_display_name"] == "Alice Mercer"
    assert result["canonical_name_display"] == "Alice Mercer"
    assert result["canonical_name_key"] == "alice mercer"
    assert result["kind"] == "badge_display"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["name_is_proof"] is False
    assert result["continuity_unchanged"] is True


def test_badge_only():
    result = check_badge_display(
        canonical_display="Alice Mercer",
        badge=CROWN,
    )
    assert result["authoritative_display_name"] == CROWN + " Alice Mercer"
    assert result["continuity_unchanged"] is True
    assert result["stored"] is False


def test_overlay_only():
    result = check_badge_display(
        canonical_display="Alice Mercer",
        overlay="OpenAI",
    )
    assert result["authoritative_display_name"] == "Alice Mercer OpenAI"


def test_login_badge():
    _expect(
        "login_badge",
        canonical_display="Alice Mercer",
        login_uses_badge=True,
    )


def test_rewrites_display():
    _expect(
        "rewrites_display",
        canonical_display="Alice Mercer",
        rewrites_display=True,
    )


def test_stale_display():
    _expect(
        "stale_display",
        canonical_display="Alice Mercer",
        refreshed=False,
    )


def test_bad_canonical():
    _expect("bad_canonical", canonical_display="Alice")
    _expect("bad_canonical", canonical_display="Alice Mercer Extra")
    _expect("bad_canonical", canonical_display="Alice  Mercer")
    _expect("bad_canonical", canonical_display="Alice Mercer3")
    _expect("bad_canonical", canonical_display="Alice-Mercer")
    _expect("bad_canonical", canonical_display="")
    _expect("bad_canonical", canonical_display=None)


def test_bad_overlay():
    _expect("bad_overlay", canonical_display="Alice Mercer", overlay="")
    _expect("bad_overlay", canonical_display="Alice Mercer", overlay="Open AI")
    _expect("bad_overlay", canonical_display="Alice Mercer", overlay="OpenAI2")
    _expect("bad_overlay", canonical_display="Alice Mercer", overlay=1)


def test_bad_badge():
    _expect("bad_badge", canonical_display="Alice Mercer", badge="")
    _expect("bad_badge", canonical_display="Alice Mercer", badge=1)


def test_money_refusals():
    _expect("holds_sol", canonical_display="Alice Mercer", holds_sol=True)
    _expect(
        "writes_balance",
        canonical_display="Alice Mercer",
        writes_balance=True,
    )
    _expect("routes_sol", canonical_display="Alice Mercer", routes_sol=True)


def test_dishonest_claim():
    _expect(
        "dishonest_claim",
        canonical_display="Alice Mercer",
        login_uses_badge=1,
    )
    _expect(
        "dishonest_claim",
        canonical_display="Alice Mercer",
        rewrites_display="no",
    )
    _expect(
        "dishonest_claim",
        canonical_display="Alice Mercer",
        refreshed=None,
    )
    _expect("dishonest_claim", canonical_display="Alice Mercer", holds_sol=1)
    _expect(
        "dishonest_claim",
        canonical_display="Alice Mercer",
        writes_balance="yes",
    )
    _expect(
        "dishonest_claim",
        canonical_display="Alice Mercer",
        routes_sol=None,
    )


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_badge_display("Alice Mercer")
