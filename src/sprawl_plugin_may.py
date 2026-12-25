"""Observe one act a normal plugin may take.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 3.
One reading names one allowed act. An item class and an added definition
do not replace the class and do not destroy instances. A service token is
not a balance. A plugin does not get a balance from the node. A SOL
payment is SPRAWL_FEE_PROGRAM_SPEC_V1.md. This check does not perform the
act. The item reading stays in node/sprawl_plugin_item_definition.py.
Local data stays in node/sprawl_plugin_local_storage.py. It writes nothing,
stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTS = frozenset(
    {
        "manifest",
        "object_kind",
        "item_class",
        "item_addition",
        "control_surface",
        "room",
        "object",
        "channel",
        "position",
        "relay",
        "render",
        "client_command",
        "client_view",
        "subscribe",
        "local_data",
    }
)
_REFUSED = {
    "balance": "gets_balance",
    "service_token": "not_a_balance",
    "sol_payment": "fee_program",
    "payment": "fee_program",
    "core_table": "core_table",
    "custom_route": "custom_route",
    "private_transport": "private_transport",
    "kernel": "mutates_kernel",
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


def _act(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("bad_act")
    named = _REFUSED.get(value)
    if named is not None:
        raise ObservationError(named)
    if value not in _ACTS:
        raise ObservationError("bad_act")
    return value


def check_plugin_may(
    *,
    plugin_id: str,
    act: str,
    replaces_class: bool = False,
    destroys_instances: bool = False,
    gets_balance: bool = False,
    pays: bool = False,
    performs: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one allowed act. Nothing is performed."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    named = _act(act)
    _refuse(replaces_class, "replaces_class", "replaces_class")
    _refuse(destroys_instances, "destroys_instances", "destroys_instances")
    _refuse(gets_balance, "gets_balance", "gets_balance")
    _refuse(pays, "pays", "fee_program")
    _refuse(performs, "performs", "does_not_perform")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_may",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "performs": False,
        "plugin_id": plugin,
        "act": named,
        "replaces_class": False,
        "destroys_instances": False,
        "gets_balance": False,
        "pays": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
