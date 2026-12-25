"""Observe whether required-plugin enforcement would block a login.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Required Plugins.

Observation only. Enforcement is optional. When enforcement is active, login is
blocked until the listed plugins are installed and trusted. The refusal code is
missing_required_plugins. When enforcement is off, a missing plugin does not
block. This function does not install a plugin, does not block a real login,
does not store anything, opens no file, socket, database, or clock, calls no
Solana, and returns no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Structured observation refusal. ``code`` is the stable refusal identifier."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_runtime_required_plugin(
    *,
    enforcement: str,
    installed: bool,
    trusted: bool,
) -> dict:
    """Return whether required-plugin enforcement would block a login.

    Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Required Plugins.
    Observation only: does not install a plugin, block a real login, store state,
    open a file, socket, database, or clock, call Solana, or return a balance.
    """
    if not isinstance(enforcement, str) or enforcement == "":
        raise ObservationError("enforcement_missing")
    if installed is not True and installed is not False:
        raise ObservationError("dishonest_claim")
    if trusted is not True and trusted is not False:
        raise ObservationError("dishonest_claim")
    if enforcement not in {"off", "active"}:
        raise ObservationError("enforcement_unknown")
    if enforcement == "off":
        return {"accepted": True, "enforcement": "off", "blocked": False}
    if enforcement == "active" and installed is True and trusted is True:
        return {"accepted": True, "enforcement": "active", "blocked": False}
    raise ObservationError("missing_required_plugins")
