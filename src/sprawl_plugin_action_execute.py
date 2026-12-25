"""Observe the wider action.execute shape.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 7.6.
The wider design names action_id, a target object, and an arguments
object. The call may finish later. The response names the same
request_id. Immediate finality is refused. The id and the field values
are not kept. The two bouncer names stay in
node/sprawl_plugin_host_action.py. The light client reads params
instead of target and arguments, in section 14. This check does not
execute the action, does not join, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(field)
    if value is True:
        raise ObservationError(code)


def _target_keys(target: object) -> tuple[str, ...]:
    if target is None:
        raise ObservationError("target_missing")
    if type(target) is not dict or len(target) == 0:
        raise ObservationError("bad_target")
    keys: list[str] = []
    for key, named in target.items():
        if type(key) is not str or key == "":
            raise ObservationError("bad_target")
        if type(named) is not str or named == "":
            raise ObservationError("bad_target")
        keys.append(key)
    return tuple(sorted(keys))


def check_plugin_action_execute(
    *,
    action_id: str,
    target: dict[str, str],
    arguments: dict[str, object],
    request_id: str,
    may_be_async: bool = True,
    assumes_final: bool = False,
    executes: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one execute claim. The action does not run."""
    named = _present(action_id, "action_id_missing")
    keys = _target_keys(target)
    if arguments is None:
        raise ObservationError("arguments_missing")
    if type(arguments) is not dict:
        raise ObservationError("bad_arguments")
    _present(request_id, "not_correlated")
    if type(may_be_async) is not bool:
        raise ObservationError("may_be_async")
    if may_be_async is not True:
        raise ObservationError("must_be_sync")
    _refuse(assumes_final, "assumes_final", "not_final")
    _refuse(executes, "executes", "does_not_execute")
    _refuse(joins, "joins", "does_not_join")
    _refuse(stores, "stores", "does_not_store")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_action_execute",
        "readable": True,
        "stored": False,
        "joins": False,
        "executed": False,
        "final": False,
        "async_allowed": True,
        "correlated": True,
        "action_id": named,
        "target_keys": keys,
        "arguments_present": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
