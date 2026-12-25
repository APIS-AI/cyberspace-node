"""Observe one public upgrade or one entire replacement.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 19.
When a surface can get better, the public may upgrade it
or replace it entirely. An upgrade keeps the plugin id and changes the
version. A replacement is a different plugin id. The new plugin does not
take the old private store. A backend function is not this act. This check
does not install a plugin and does not move a function. It writes nothing,
stores nothing, calls no Solana, and keeps no balance.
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
_CHANGES = frozenset({"upgrade", "replace", "none"})


def _text(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _optional(value: object, code: str) -> str | None:
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, code: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(code)
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if type(value) is not bool or value is True:
        raise ObservationError(code)


def check_plugin_succession(
    *,
    surface: str,
    plugin_id: str,
    change: str,
    improves_with_technology: bool,
    by_public: bool,
    next_plugin_id: str | None = None,
    version: str | None = None,
    next_version: str | None = None,
    copies_private_store: bool = False,
    touches_backend: bool = False,
    becomes_base: bool = False,
    installs: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one act. An upgrade keeps the id. A replacement names another."""
    label = _text(surface, "name_missing")
    plugin = _text(plugin_id, "id_missing")
    if label in _BACKEND:
        raise ObservationError("backend_stays")
    if type(change) is not str or change not in _CHANGES:
        raise ObservationError("bad_change")
    improves = _bool(improves_with_technology, "improves_with_technology")
    public = _bool(by_public, "by_public")
    _refuse_when_true(copies_private_store, "store_stays")
    _refuse_when_true(touches_backend, "backend_not_a_plugin")
    _refuse_when_true(becomes_base, "not_base")
    _refuse_when_true(installs, "does_not_install")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    nxt_plugin = _optional(next_plugin_id, "id_missing")
    current = _optional(version, "version_missing")
    nxt_version = _optional(next_version, "version_missing")
    if change == "none":
        if public or nxt_plugin is not None or current is not None or nxt_version is not None:
            raise ObservationError("no_change")
        landed_id = None
        landed_version = None
    elif not improves:
        raise ObservationError("does_not_improve")
    elif not public:
        raise ObservationError("public_does_it")
    elif change == "upgrade":
        if nxt_plugin is not None:
            raise ObservationError("second_plugin")
        if current is None or nxt_version is None or current == nxt_version:
            raise ObservationError("version_changes")
        landed_id = plugin
        landed_version = nxt_version
    else:
        if nxt_plugin is None or nxt_plugin == plugin:
            raise ObservationError("another_plugin")
        if nxt_version is not None:
            raise ObservationError("id_is_the_change")
        landed_id = nxt_plugin
        landed_version = None
    return {
        "kind": "plugin_succession",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "surface": label,
        "place": "plugin",
        "plugin_id": plugin,
        "next_plugin_id": landed_id,
        "change": change,
        "improves_with_technology": improves,
        "by_public": public,
        "public_may_upgrade": improves,
        "public_may_replace": improves,
        "version": current,
        "next_version": landed_version,
        "id_kept": change != "replace",
        "old_store_kept": True,
        "copies_private_store": False,
        "touches_backend": False,
        "becomes_base": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
