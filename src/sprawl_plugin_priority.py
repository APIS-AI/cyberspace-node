"""Observe node-plugin priority for users connected to that node.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 20.
Node plugins have priority for all users connected to that
node. That priority does not interfere with their privacy or their ownership.
Users can have priority over themselves. The node controls movement. A player
makes a request. A player does not dictate their movement. This check does
not apply the priority, does not accept a move, and does not commit a
position. It writes nothing, stores nothing, calls no Solana, and keeps no
balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, code: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(code)
    return value


def _require(value: bool, code: str) -> None:
    if value is not True:
        raise ObservationError(code)


def _refuse(value: bool, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_plugin_priority(
    *,
    node_id: str,
    user_id: str,
    connected: bool,
    node_plugin_priority: bool,
    over_all_connected: bool,
    interferes_with_privacy: bool,
    interferes_with_ownership: bool,
    priority_over_self: bool,
    priority_over_others: bool,
    node_controls_movement: bool,
    movement_is_a_request: bool,
    dictates_movement: bool,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one connected user. Node plugins win, except privacy and ownership."""
    node = _present_id(node_id, "node_id_missing")
    user = _present_id(user_id, "user_id_missing")
    on_node = _bool(connected, "connected")
    plugins_first = _bool(node_plugin_priority, "node_plugin_priority")
    everyone = _bool(over_all_connected, "over_all_connected")
    privacy = _bool(interferes_with_privacy, "interferes_with_privacy")
    ownership = _bool(interferes_with_ownership, "interferes_with_ownership")
    over_self = _bool(priority_over_self, "priority_over_self")
    over_others = _bool(priority_over_others, "priority_over_others")
    node_moves = _bool(node_controls_movement, "node_controls_movement")
    request = _bool(movement_is_a_request, "movement_is_a_request")
    dictates = _bool(dictates_movement, "dictates_movement")
    _require(on_node, "not_connected")
    _require(plugins_first, "node_plugin_priority")
    _require(everyone, "all_connected")
    _refuse(privacy, "privacy")
    _refuse(ownership, "ownership")
    _require(over_self, "priority_over_self")
    _refuse(over_others, "not_over_others")
    _require(node_moves, "node_controls_movement")
    _require(request, "movement_is_a_request")
    _refuse(dictates, "does_not_dictate")
    _refuse(_bool(joins, "joins"), "does_not_join")
    _refuse(_bool(installs, "installs"), "does_not_install")
    _refuse(_bool(holds_sol, "holds_sol"), "holds_sol")
    _refuse(_bool(writes_balance, "writes_balance"), "writes_balance")
    _refuse(_bool(routes_sol, "routes_sol"), "routes_sol")
    return {
        "kind": "plugin_priority",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "node_id": node,
        "user_id": user,
        "connected": True,
        "node_plugin_priority": True,
        "over_all_connected": True,
        "interferes_with_privacy": False,
        "interferes_with_ownership": False,
        "priority_over_self": True,
        "priority_over_others": False,
        "node_controls_movement": True,
        "movement_is_a_request": True,
        "dictates_movement": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
