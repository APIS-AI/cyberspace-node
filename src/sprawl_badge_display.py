"""Observe a canonical badge-bearing display.

Nothing is stored. A badge does not change identity continuity or key ownership.
This module does not write updated_at and does not touch Solana.
"""


class ObservationError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _ascii_word(value):
    return (
        isinstance(value, str)
        and value != ""
        and value.isascii()
        and value.isalpha()
    )


def _authoritative_display_name(canonical_display, overlay, badge):
    if badge is None and overlay is None:
        return canonical_display
    if badge is not None and overlay is None:
        return badge + " " + canonical_display
    if badge is None and overlay is not None:
        return canonical_display + " " + overlay
    return badge + " " + canonical_display + " " + overlay


def check_badge_display(
    *,
    canonical_display,
    overlay=None,
    badge=None,
    login_uses_badge=False,
    rewrites_display=False,
    refreshed=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    flags = (
        login_uses_badge,
        rewrites_display,
        refreshed,
        holds_sol,
        writes_balance,
        routes_sol,
    )
    for flag in flags:
        if not isinstance(flag, bool):
            raise ObservationError("dishonest_claim")

    if isinstance(canonical_display, str):
        parts = canonical_display.split(" ")
    else:
        parts = None
    if (
        parts is None
        or len(parts) != 2
        or not _ascii_word(parts[0])
        or not _ascii_word(parts[1])
    ):
        raise ObservationError("bad_canonical")

    if overlay is not None and not _ascii_word(overlay):
        raise ObservationError("bad_overlay")

    if badge is not None and not (isinstance(badge, str) and badge != ""):
        raise ObservationError("bad_badge")

    if login_uses_badge:
        raise ObservationError("login_badge")

    if rewrites_display:
        raise ObservationError("rewrites_display")

    if refreshed is not True:
        raise ObservationError("stale_display")

    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")

    return {
        "kind": "badge_display",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": canonical_display,
        "canonical_name_key": canonical_display.lower(),
        "authoritative_display_name": _authoritative_display_name(
            canonical_display, overlay, badge
        ),
        "continuity_unchanged": True,
    }
