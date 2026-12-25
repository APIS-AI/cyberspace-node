"""Observe one topology field a plugin may see.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 4.7.
A plugin may read a topology field through an ordinary host surface
and a permission check. Seeing the field does not grant topology
authority. A portal fee is a field. It is not collected here.
This check does not read the world. It writes nothing, calls no
Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_FIELDS = frozenset(
    {
        "room_geometry",
        "zone_membership",
        "portal_placement",
        "portal_visibility",
        "portal_access",
        "portal_cooldown",
        "portal_capacity",
        "portal_fee",
        "portal_fail_state",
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


def _require(value: object, field: str, code: str) -> None:
    if _bool(value, field) is not True:
        raise ObservationError(code)


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def check_plugin_topology_view(
    *,
    plugin_id: str,
    field: str,
    through_host: bool,
    permission_checked: bool,
    bypass: bool = False,
    authority: bool = False,
    collects_fee: bool = False,
    reads: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one visible field. Authority stays where it was."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    if type(field) is not str or field not in _FIELDS:
        raise ObservationError("bad_field")
    _require(through_host, "through_host", "not_a_host_surface")
    _require(permission_checked, "permission_checked", "permission_unchecked")
    _refuse(bypass, "bypass", "permission_bypass")
    _refuse(authority, "authority", "no_authority")
    _refuse(collects_fee, "collects_fee", "does_not_collect")
    _refuse(reads, "reads", "does_not_read")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_topology_view",
        "readable": True,
        "stored": False,
        "joins": False,
        "reads": False,
        "authority": False,
        "collects_fee": False,
        "plugin_id": plugin,
        "field": field,
        "through_host": True,
        "permission_checked": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
