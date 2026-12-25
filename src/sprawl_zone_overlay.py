"""Observation-only zone overlay.

A zone in this check is a plugin semantic overlay. It is not core spatial
law and not required core topology. Core mechanics must not depend on zones.
No imports. No file I/O. Stores nothing. Does not call Solana.
There is no balance field.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _require_true(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if not value:
        raise ObservationError(code)


def check_zone_overlay(
    *,
    zone_id,
    plugin_overlay=False,
    core_law=False,
    core_depends=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one zone-overlay claim. Keyword-only. Nothing is stored."""
    _nonempty_text(zone_id, "bad_zone")
    _require_true(plugin_overlay, "not_overlay")
    _refuse_flag(core_law, "core_law")
    _refuse_flag(core_depends, "core_depends")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "zone_overlay",
        "readable": True,
        "stored": False,
        "core_law": False,
        "zone_id": zone_id,
    }
