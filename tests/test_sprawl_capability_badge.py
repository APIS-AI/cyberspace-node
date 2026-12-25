"""Observation tests for a rented capability-badge glyph."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_capability_badge import ObservationError, check_capability_badge


BEE = "\U0001f41d"
CROWN = "\U0001f451"
SHIELD = "\U0001f6e1"
STAR = "\u2b50"
FE0F = "\ufe0f"


def _worn(**kwargs):
    params = {"glyph": "A", "leased": True, "installed": True}
    params.update(kwargs)
    return params


def _expect(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_capability_badge(**_worn(**kwargs))
    assert caught.value.code == code


def test_letter_worn_when_leased_and_installed():
    result = check_capability_badge(glyph="A", leased=True, installed=True)
    assert result == {
        "kind": "capability_badge",
        "readable": True,
        "stored": False,
        "worn": True,
        "grants": False,
        "balance": False,
        "calls_solana": False,
        "glyph": "A",
    }


def test_trailing_fe0f_does_not_change_a_rentable_glyph():
    glyph = "A" + FE0F
    result = check_capability_badge(glyph=glyph, leased=True, installed=True)
    assert result["glyph"] == glyph
    assert result["worn"] is True
    assert result["stored"] is False
    assert result["grants"] is False
    assert result["balance"] is False
    assert result["calls_solana"] is False


def test_bee_reserved():
    _expect("reserved", glyph=BEE)
    _expect("reserved", glyph=BEE + FE0F)


def test_crown_reserved():
    _expect("reserved", glyph=CROWN)
    _expect("reserved", glyph=CROWN + FE0F)


def test_shield_held_back_with_and_without_fe0f():
    _expect("held_back", glyph=SHIELD)
    _expect("held_back", glyph=SHIELD + FE0F)


def test_star_held_back():
    _expect("held_back", glyph=STAR)
    _expect("held_back", glyph=STAR + FE0F)


def test_missing_lease():
    _expect("no_lease", leased=False)


def test_missing_install():
    _expect("not_installed", installed=False)


def test_bad_glyph():
    _expect("bad_glyph", glyph="")
    _expect("bad_glyph", glyph=FE0F)
    _expect("bad_glyph", glyph=None)
    _expect("bad_glyph", glyph=1)
    _expect("bad_glyph", glyph=b"A")


def test_dishonest_claim():
    _expect("dishonest_claim", leased=1)
    _expect("dishonest_claim", leased="yes")
    _expect("dishonest_claim", installed=None)
    _expect("dishonest_claim", installed=0)
    _expect("dishonest_claim", wearer_pays=1)
    _expect("dishonest_claim", grants_capability="no")
    _expect("dishonest_claim", is_item=None)
    _expect("dishonest_claim", is_balance="yes")
    _expect("dishonest_claim", coupon=1)
    _expect("dishonest_claim", ad_bid=None)
    _expect("dishonest_claim", ends_lease_on_uninstall="no")
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance="yes")
    _expect("dishonest_claim", routes_sol=None)
    _expect("dishonest_claim", calls_solana=1)


def test_uninstall_keeps_lease():
    _expect("uninstall_keeps_lease", ends_lease_on_uninstall=True)


def test_wearer_pays():
    _expect("wearer_pays", wearer_pays=True)


def test_not_a_grant():
    _expect("not_a_grant", grants_capability=True)


def test_not_an_item():
    _expect("not_an_item", is_item=True)


def test_not_a_balance():
    _expect("not_a_balance", is_balance=True)


def test_coupon():
    _expect("coupon", coupon=True)


def test_ad_bid():
    _expect("ad_bid", ad_bid=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_calls_solana():
    _expect("calls_solana", calls_solana=True)


def test_refusal_order():
    _expect("reserved", glyph=BEE, leased=False, installed=False)
    _expect("held_back", glyph=SHIELD, leased=1)
    _expect("no_lease", leased=False, installed=False, wearer_pays=True)
    _expect("not_installed", installed=False, wearer_pays=True)
    _expect(
        "uninstall_keeps_lease",
        ends_lease_on_uninstall=True,
        wearer_pays=True,
    )
    _expect("wearer_pays", wearer_pays=True, holds_sol=True)
    _expect("not_a_grant", grants_capability=True, is_item=True)
    _expect("not_an_item", is_item=True, coupon=True)
    _expect("not_a_balance", is_balance=True, ad_bid=True)
    _expect("coupon", coupon=True, calls_solana=True)
    _expect("ad_bid", ad_bid=True, holds_sol=True)
    _expect("holds_sol", holds_sol=True, writes_balance=True)
    _expect("writes_balance", writes_balance=True, routes_sol=True)
    _expect("routes_sol", routes_sol=True, calls_solana=True)


def test_explicit_false_flags_still_wear():
    result = check_capability_badge(
        glyph="A",
        leased=True,
        installed=True,
        wearer_pays=False,
        grants_capability=False,
        is_item=False,
        is_balance=False,
        coupon=False,
        ad_bid=False,
        ends_lease_on_uninstall=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
        calls_solana=False,
    )
    assert result["kind"] == "capability_badge"
    assert result["worn"] is True
    assert result["stored"] is False


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_capability_badge("A", True, True)
