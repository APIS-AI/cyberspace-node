"""Observe language translation as a plugin.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 22.
Translation of what people say stays a plugin. A small model plugin can do
that. The original speech stays. A translation does
not open speech the user cannot already read, and it does not take ownership
of what was said. The protocol does not translate between base models. This
check does not run a model and does not emit a translation. It writes nothing,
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
_SCOPES = frozenset({"self", "node"})


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _require(value: object, field: str, code: str) -> None:
    if _bool(value, field) is not True:
        raise ObservationError(code)


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def check_translation(
    *,
    node_id: str,
    user_id: str,
    handler: str,
    scope: str,
    small_ai_model: bool,
    improves_with_technology: bool,
    public_may_replace: bool,
    stays_in_base: bool,
    rewrites_speech: bool,
    opens_unreadable: bool,
    takes_ownership: bool,
    runs_model: bool,
    translates: bool,
    between_base_models: bool,
    dictates_movement: bool,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one translation surface. Nothing is translated."""
    node = _present_id(node_id, "node_id_missing")
    user = _present_id(user_id, "user_id_missing")
    who = _present_id(handler, "handler_missing")
    if who in _BACKEND:
        raise ObservationError("backend_stays")
    if who != "plugin":
        raise ObservationError("plugin_handles_it")
    if type(scope) is not str or scope not in _SCOPES:
        raise ObservationError("bad_scope")
    model = _bool(small_ai_model, "small_ai_model")
    _require(improves_with_technology, "improves_with_technology", "does_not_improve")
    _require(public_may_replace, "public_may_replace", "public_replaces")
    _refuse(stays_in_base, "stays_in_base", "not_base")
    _refuse(rewrites_speech, "rewrites_speech", "speech_stays")
    _refuse(opens_unreadable, "opens_unreadable", "privacy")
    _refuse(takes_ownership, "takes_ownership", "ownership")
    _refuse(runs_model, "runs_model", "does_not_run")
    _refuse(translates, "translates", "does_not_translate")
    _refuse(between_base_models, "between_base_models", "not_base_models")
    _refuse(dictates_movement, "dictates_movement", "does_not_dictate")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "translation",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "node_id": node,
        "user_id": user,
        "handler": "plugin",
        "place": "plugin",
        "scope": scope,
        "for_self": scope == "self",
        "covers_connected": scope == "node",
        "small_ai_model": model,
        "improves_with_technology": True,
        "public_may_replace": True,
        "stays_in_base": False,
        "rewrites_speech": False,
        "opens_unreadable": False,
        "takes_ownership": False,
        "runs_model": False,
        "translates": False,
        "between_base_models": False,
        "dictates_movement": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
