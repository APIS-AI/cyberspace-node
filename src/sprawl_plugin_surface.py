"""Observe what the public may replace, and what stays in the base.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 18.
A plugin is how the public upgrades or replaces anything
that can get better as technology changes. Base code is what stays mostly
the same. Just about everything is touchable by a plugin. The backend
functions are not. Those are ads, listings, markets, contracts, identity,
and logins. This check does not install a plugin and does not move a
function. It writes nothing, stores nothing, calls no Solana, and keeps
no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_BACKEND = frozenset(
    {
        "ads",
        "listings",
        "markets",
        "contracts",
        "identity",
        "logins",
    }
)


def _name(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("name_missing")
    return value


def _bool(value: object, code: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(code)
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if type(value) is not bool or value is True:
        raise ObservationError(code)


def check_plugin_surface(
    *,
    name: str,
    improves_with_technology: bool,
    public_may_replace: bool,
    plugin_touches: bool,
    stays_in_base: bool,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one surface. A backend function stays. Anything else is a plugin."""
    label = _name(name)
    improves = _bool(improves_with_technology, "improves_with_technology")
    replace = _bool(public_may_replace, "public_may_replace")
    touches = _bool(plugin_touches, "plugin_touches")
    stays = _bool(stays_in_base, "stays_in_base")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(installs, "does_not_install")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    if label in _BACKEND:
        if improves:
            raise ObservationError("backend_stays")
        if replace:
            raise ObservationError("backend_stays")
        if touches:
            raise ObservationError("backend_not_a_plugin")
        if not stays:
            raise ObservationError("backend_stays")
        place = "base"
    else:
        if not touches:
            raise ObservationError("plugin_touches")
        if stays:
            raise ObservationError("not_base")
        if improves is not replace:
            raise ObservationError("public_replaces")
        place = "plugin"
    return {
        "kind": "plugin_surface",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "name": label,
        "place": place,
        "improves_with_technology": improves,
        "public_may_replace": replace,
        "plugin_touches": touches,
        "stays_in_base": stays,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
