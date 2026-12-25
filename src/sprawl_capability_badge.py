"""Observe a capability badge. Do not lease a glyph or move SOL.

Recorded, not implemented. See
protocol/specs/SPRAWL_CAPABILITY_BADGE_SPEC_V1.md.

Nothing is stored. This module does no I/O and does not call Solana.
Bee and crown stay with APIS. Shield and star stay out of the rentable set.
The rent is SOL in a program account. This check does not hold it.
"""


class ObservationError(Exception):
    """Refusal of a capability-badge observation."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


_FE0F = 0xFE0F
_RESERVED = (0x1F41D, 0x1F451)  # BEE, CROWN
_HELD_BACK = (0x1F6E1, 0x2B50)  # SHIELD, STAR


def _refuse_unless_false(flag, code):
    if flag is True:
        raise ObservationError(code)
    if flag is not False:
        raise ObservationError("dishonest_claim")


def check_capability_badge(
    *,
    glyph,
    leased,
    installed,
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
):
    """Return the worn-badge observation, or refuse with ObservationError.

    Keyword-only. A trailing U+FE0F is ignored when classifying the glyph.
    Both leased and installed must be true to wear. Taking the plugin off
    takes the glyph off and does not end the lease.
    """
    if not isinstance(glyph, str) or glyph == "":
        raise ObservationError("bad_glyph")
    codes = [ord(ch) for ch in glyph]
    if codes[-1] == _FE0F:
        del codes[-1]
    if not codes:
        raise ObservationError("bad_glyph")
    if len(codes) == 1 and codes[0] in _RESERVED:
        raise ObservationError("reserved")
    if len(codes) == 1 and codes[0] in _HELD_BACK:
        raise ObservationError("held_back")

    if not isinstance(leased, bool) or not isinstance(installed, bool):
        raise ObservationError("dishonest_claim")
    if leased is False:
        raise ObservationError("no_lease")
    if installed is False:
        raise ObservationError("not_installed")

    _refuse_unless_false(ends_lease_on_uninstall, "uninstall_keeps_lease")
    _refuse_unless_false(wearer_pays, "wearer_pays")
    _refuse_unless_false(grants_capability, "not_a_grant")
    _refuse_unless_false(is_item, "not_an_item")
    _refuse_unless_false(is_balance, "not_a_balance")
    _refuse_unless_false(coupon, "coupon")
    _refuse_unless_false(ad_bid, "ad_bid")
    _refuse_unless_false(holds_sol, "holds_sol")
    _refuse_unless_false(writes_balance, "writes_balance")
    _refuse_unless_false(routes_sol, "routes_sol")
    _refuse_unless_false(calls_solana, "calls_solana")

    return {
        "kind": "capability_badge",
        "readable": True,
        "stored": False,
        "worn": True,
        "grants": False,
        "balance": False,
        "calls_solana": False,
        "glyph": glyph,
    }
