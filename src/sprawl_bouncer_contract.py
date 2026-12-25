"""Observe the Executable Bouncer contract.

protocol/specs/SPRAWL_EXECUTABLE_BOUNCER_PLUGIN_SPEC_V1.md sections 1, 3, 5, 6, and 7.
The plugin inspects one room join, consults plugin-local rules, and allows
or denies. It is the acceptance plugin for the host API and the signal
catalog. It is not a moderation console, a room governance system, a group
federation, a banlist UI, or a cross-node reputation system.

The identity is sprawl.executable_bouncer, type node, mode
subprocess_json_pipe. The light client answers host.get_context,
host.get_permissions, signal.subscribe, action.execute, and event.ack.
signal.unsubscribe is resident-only. inspect.get is listed in section 6
and the light client returns unsupported_op. The happy path does not call it.

The required signal is room.on_join_request for one room_id.
room.on_join is optional here and the light client does not deliver it.
The required permission is room.join_request_inspect.
room.membership_inspect is not required. A message or object permission
is broader than the basic function. The actions are room.allow_join and
room.deny_join. They are not final. This check does not install, does not
subscribe, does not decide, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PLUGIN_ID = "sprawl.executable_bouncer"
_PLUGIN_TYPE = "node"
_MODE = "subprocess_json_pipe"
_DISPLAY = "Executable Bouncer"
_DESCRIPTION = (
    "Room admission plugin that allows or denies join requests using plugin-local rules."
)
_SURFACES = (
    "host.get_context",
    "host.get_permissions",
    "signal.subscribe",
    "action.execute",
    "event.ack",
)
_LIFECYCLE = (
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
)
_ACTIONS = ("room.allow_join", "room.deny_join")
_FIELDS = ("room_id", "join_request_id", "reason")
_BASIC = "room.join_request_inspect"
_OPTIONAL = "room.membership_inspect"
_BROADER = frozenset(
    {
        "room.message_inspect",
        "room.policy_inspect",
        "object.state_inspect",
        "object.position_inspect",
        "permission.inspect",
    }
)


def _text(value: object, code: str, expected: str) -> None:
    if type(value) is not str or value != expected:
        raise ObservationError(code)


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def check_bouncer_contract(
    *,
    plugin_id: str,
    plugin_type: str,
    execution_mode: str,
    display_name: str,
    description: str,
    session: str,
    minimum_permission: str = _BASIC,
    action_id: str = "room.allow_join",
    moderation_console: bool = False,
    full_governance: bool = False,
    group_federation: bool = False,
    banlist_ui: bool = False,
    reputation: bool = False,
    needs_inspect: bool = False,
    needs_unsubscribe: bool = False,
    delivers_confirmation: bool = False,
    assumes_final: bool = False,
    installs: bool = False,
    subscribes: bool = False,
    decides: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read the bouncer contract. Nothing is installed and nothing is decided."""
    _text(plugin_id, "bad_plugin", _PLUGIN_ID)
    _text(plugin_type, "bad_type", _PLUGIN_TYPE)
    _text(execution_mode, "bad_mode", _MODE)
    _text(display_name, "bad_display", _DISPLAY)
    _text(description, "bad_description", _DESCRIPTION)
    if type(session) is not str or session not in {"one_shot", "resident"}:
        raise ObservationError("bad_session")
    _refuse(moderation_console, "moderation_console", "not_a_console")
    _refuse(full_governance, "full_governance", "not_governance")
    _refuse(group_federation, "group_federation", "not_federation")
    _refuse(banlist_ui, "banlist_ui", "not_a_banlist_ui")
    _refuse(reputation, "reputation", "not_reputation")
    _refuse(assumes_final, "assumes_final", "not_final")
    _refuse(installs, "installs", "does_not_install")
    _refuse(subscribes, "subscribes", "does_not_subscribe")
    _refuse(decides, "decides", "does_not_decide")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    if type(minimum_permission) is not str or minimum_permission == "":
        raise ObservationError("bad_permission")
    if minimum_permission != _BASIC:
        if minimum_permission == _OPTIONAL:
            raise ObservationError("not_required")
        if minimum_permission in _BROADER:
            raise ObservationError("broader_than_basic")
        raise ObservationError("bad_permission")
    if type(action_id) is not str or action_id not in _ACTIONS:
        raise ObservationError("not_required")
    if _bool(needs_inspect, "needs_inspect") is True:
        raise ObservationError("unsupported_op")
    if _bool(needs_unsubscribe, "needs_unsubscribe") is True and session == "one_shot":
        raise ObservationError("unsupported_op")
    if _bool(delivers_confirmation, "delivers_confirmation") is True:
        raise ObservationError("unsupported_signal")
    return {
        "kind": "bouncer_contract",
        "readable": True,
        "stored": False,
        "installed": False,
        "subscribed": False,
        "decides": False,
        "joins": False,
        "final": False,
        "plugin_id": _PLUGIN_ID,
        "plugin_type": _PLUGIN_TYPE,
        "execution_mode": _MODE,
        "display_name": _DISPLAY,
        "description": _DESCRIPTION,
        "session": session,
        "surfaces": _SURFACES,
        "unsubscribe": "signal.unsubscribe" if session == "resident" else "unsupported_op",
        "inspect": "unsupported_op",
        "lifecycle": _LIFECYCLE,
        "signal": "room.on_join_request",
        "signal_scope": "room_id",
        "confirmation_signal": "room.on_join",
        "confirmation_delivered": False,
        "permission": _BASIC,
        "optional_permission": _OPTIONAL,
        "actions": _ACTIONS,
        "action_id": action_id,
        "action_fields": _FIELDS,
        "action_permission": "room.join_request_decide",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
