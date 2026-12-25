"""Observe inspect.get.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md sections 7.5 and 14.1.
The wider design names a room, an object, a permission surface, or the
plugin context. The light client does not implement that operation. A
claim that it does is unsupported_op. This check does not inspect.
It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SURFACES = {
    "room": frozenset({"room_id"}),
    "object": frozenset({"object_id"}),
    "permission_surface": frozenset({"room_id", "node_id"}),
    "plugin_context": frozenset({"plugin_id"}),
}


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _target(surface: str, value: object) -> str:
    if type(value) is not dict or len(value) != 1:
        raise ObservationError("bad_target")
    key, named = next(iter(value.items()))
    if key not in _SURFACES[surface] or type(named) is not str or named == "":
        raise ObservationError("bad_target")
    return key


def check_plugin_inspect(
    *,
    plugin_id: str,
    surface_kind: str,
    target: dict[str, str],
    implemented: bool = False,
    inspects: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one inspect claim. The light client does not perform it."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    if type(surface_kind) is not str or surface_kind not in _SURFACES:
        raise ObservationError("bad_surface")
    key = _target(surface_kind, target)
    if _bool(implemented, "implemented") is True:
        raise ObservationError("unsupported_op")
    _refuse(inspects, "inspects", "does_not_inspect")
    _refuse(joins, "joins", "does_not_join")
    _refuse(stores, "stores", "does_not_store")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_inspect",
        "readable": True,
        "stored": False,
        "joins": False,
        "implemented": False,
        "inspects": False,
        "plugin_id": plugin,
        "surface_kind": surface_kind,
        "target_key": key,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
