"""Observe the user's client language, and model plugins for messages and voice.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 23.
The translation covered here is the client UI and the client text. Messages and voice streams can also be AI model plugins. Cyberspace is
universal, so a user controls their client language, or they make a plugin
for it, or they use a plugin for it. Section 22 still covers translation of
what people say. This check does not change the client and does not run a
model. It writes nothing, stores nothing, calls no Solana, and keeps no
balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_CLIENT = frozenset({"client_ui", "client_text"})
_STREAMS = frozenset({"messages", "voice"})
_SURFACES = _CLIENT | _STREAMS
_WAYS = frozenset({"control", "make", "use"})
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


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _require(value: object, field: str, code: str) -> bool:
    if _bool(value, field) is not True:
        raise ObservationError(code)
    return True


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _language(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("language_missing")
    return value


def _handler(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("handler_missing")
    if value in _BACKEND:
        raise ObservationError("backend_stays")
    return value


def _way(value: object, *, required: bool) -> str | None:
    if value is None:
        if required:
            raise ObservationError("language_control")
        return None
    if type(value) is not str or value not in _WAYS:
        raise ObservationError("bad_way")
    return value


def check_client_language(
    *,
    node_id: str,
    user_id: str,
    surface: str,
    universal: bool,
    way: str | None = None,
    handler: str | None = None,
    language: str | None = None,
    ai_model_plugin: bool = False,
    protocol_picks_language: bool = False,
    node_dictates_client: bool = False,
    sets_client_language: bool = False,
    rewrites_original: bool = False,
    opens_unreadable: bool = False,
    takes_ownership: bool = False,
    removes_control: bool = False,
    stays_in_base: bool = False,
    improves_with_technology: bool = True,
    runs_model: bool = False,
    translates: bool = False,
    changes_ui: bool = False,
    between_base_models: bool = False,
    dictates_movement: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one language surface. Nothing is translated and nothing is shown."""
    node = _present_id(node_id, "node_id_missing")
    user = _present_id(user_id, "user_id_missing")
    if type(surface) is not str or surface not in _SURFACES:
        raise ObservationError("bad_surface")
    _require(universal, "universal", "not_universal")
    _refuse(protocol_picks_language, "protocol_picks_language", "one_language")
    chosen = _language(language)
    model = _bool(ai_model_plugin, "ai_model_plugin")
    _refuse(node_dictates_client, "node_dictates_client", "client_stays_with_user")
    _refuse(rewrites_original, "rewrites_original", "original_stays")
    _refuse(opens_unreadable, "opens_unreadable", "privacy")
    _refuse(takes_ownership, "takes_ownership", "ownership")
    _refuse(removes_control, "removes_control", "control_stays")
    _refuse(stays_in_base, "stays_in_base", "not_base")
    _require(improves_with_technology, "improves_with_technology", "does_not_improve")
    _refuse(runs_model, "runs_model", "does_not_run")
    _refuse(translates, "translates", "does_not_translate")
    _refuse(changes_ui, "changes_ui", "does_not_change")
    _refuse(between_base_models, "between_base_models", "not_base_models")
    _refuse(dictates_movement, "dictates_movement", "does_not_dictate")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    client = surface in _CLIENT
    chosen_way = _way(way, required=client)
    who = _handler(handler)
    sets_client = _bool(sets_client_language, "sets_client_language")
    if client:
        if chosen_way == "control":
            if who != "client":
                raise ObservationError("way_is_the_client")
            if model is True:
                raise ObservationError("control_is_the_client")
        elif who != "plugin":
            raise ObservationError("plugin_handles_it")
        if sets_client is True:
            raise ObservationError("does_not_set")
    else:
        if chosen_way == "control":
            raise ObservationError("not_the_client")
        if who != "plugin":
            raise ObservationError("plugin_handles_it")
        if sets_client is True:
            raise ObservationError("not_the_client")
    return {
        "kind": "client_language",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "node_id": node,
        "user_id": user,
        "surface": surface,
        "client_surface": client,
        "stream_plugin": not client,
        "way": chosen_way,
        "handler": who,
        "language": chosen,
        "universal": True,
        "protocol_picks_language": False,
        "user_can_control": client,
        "ai_model_plugin": model,
        "sets_client_language": False,
        "node_dictates_client": False,
        "rewrites_original": False,
        "original_stays": True,
        "opens_unreadable": False,
        "takes_ownership": False,
        "removes_control": False,
        "control_kept": True,
        "stays_in_base": False,
        "improves_with_technology": True,
        "public_may_replace": True,
        "runs_model": False,
        "translates": False,
        "changes_ui": False,
        "between_base_models": False,
        "dictates_movement": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
