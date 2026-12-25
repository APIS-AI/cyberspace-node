"""Observe the Executable Bouncer path, its lifecycle, and the acceptance bar.

protocol/specs/SPRAWL_EXECUTABLE_BOUNCER_PLUGIN_SPEC_V1.md sections 10, 11,
15, and 16. The happy path is ten steps. inspect.get is not one of them.
room.on_join may follow event.ack in the spec. The light client does not
deliver it. A missing step is step_skipped. This check does not run the path.

A revoked permission stops new decisions. A terminated subscription stops
that stream, and a resubscribe needs the permission. Disable flushes, closes
the SQLite, and exits inside the window. A sandbox warning reduces work and
still finishes the current request. Section 15 refuses a hidden call, an
undocumented signal, core database access, unsandboxed execution, and a side
channel. Section 16 is not built here. Nothing is stored and no balance is kept.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STEPS = (
    "sandbox",
    "host.get_context",
    "host.get_permissions",
    "state.sqlite",
    "room.on_join_request",
    "signal.event",
    "evaluate",
    "host_action",
    "admission_log",
    "event.ack",
)
_ACTIONS = frozenset({"room.allow_join", "room.deny_join"})
_CONFIRM = "room.on_join"
_REVOKED = "plugin.on_permission_revoked"
_TERMINATED = "plugin.on_subscription_terminated"
_DISABLE = "plugin.on_disable"
_WARNING = "plugin.on_sandbox_warning"
_EVENTS = frozenset({_REVOKED, _TERMINATED, _DISABLE, _WARNING})
_NEXT = ("manifest", "skeleton", "host_tasks")


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _steps(steps: object, confirmation: bool) -> None:
    if type(steps) is not tuple or len(steps) == 0:
        raise ObservationError("bad_steps")
    if any(step == "inspect.get" for step in steps):
        raise ObservationError("unsupported_op")
    if any(step == _CONFIRM for step in steps[:-1]) or steps.count(_CONFIRM) > 1:
        raise ObservationError("confirmation_order")
    tail = steps[-1] == _CONFIRM
    if confirmation is not tail:
        raise ObservationError("confirmation_order")
    actual = steps[:-1] if tail else steps
    if actual == _STEPS:
        return
    known = set(_STEPS)
    if any(type(step) is not str or step not in known for step in actual):
        raise ObservationError("bad_step")
    if len(actual) < len(_STEPS):
        raise ObservationError("step_skipped")
    raise ObservationError("step_order")


def check_bouncer_flow(
    *,
    steps: tuple[str, ...],
    action_id: str,
    confirmation: bool = False,
    delivered: bool = False,
    executes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read the happy path. It does not run."""
    _refuse(executes, "executes", "does_not_run")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    if _bool(delivered, "delivered") is True:
        raise ObservationError("unsupported_signal")
    _steps(steps, _bool(confirmation, "confirmation"))
    if type(action_id) is not str or action_id not in _ACTIONS:
        raise ObservationError("bad_action")
    return {
        "kind": "bouncer_flow",
        "readable": True,
        "stored": False,
        "executed": False,
        "joins": False,
        "steps": _STEPS,
        "action_id": action_id,
        "confirmation": _CONFIRM if confirmation else "",
        "confirmation_delivered": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def check_bouncer_lifecycle(
    *,
    event_kind: str,
    keeps_acting: bool = False,
    resubscribes: bool = False,
    permission_ready: bool = False,
    flushes: bool = False,
    closes_sqlite: bool = False,
    exits_in_window: bool = False,
    reduces: bool = False,
    finishes_current: bool = False,
    expensive: bool = False,
    runs_unsandboxed: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one bouncer lifecycle reaction. The plugin is not stopped here."""
    if type(event_kind) is not str or event_kind not in _EVENTS:
        raise ObservationError("bad_event")
    _refuse(runs_unsandboxed, "runs_unsandboxed", "unsandboxed")
    _refuse(keeps_acting, "keeps_acting", "still_acting")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    ready = _bool(permission_ready, "permission_ready")
    again = _bool(resubscribes, "resubscribes")
    flush = _bool(flushes, "flushes")
    closed = _bool(closes_sqlite, "closes_sqlite")
    window = _bool(exits_in_window, "exits_in_window")
    reduced = _bool(reduces, "reduces")
    finish = _bool(finishes_current, "finishes_current")
    heavy = _bool(expensive, "expensive")
    if event_kind != _TERMINATED and ready:
        raise ObservationError("not_this_event")
    if event_kind != _WARNING and heavy:
        raise ObservationError("not_this_event")
    if event_kind == _REVOKED:
        if again:
            raise ObservationError("resubscribe")
        if flush or closed or window or reduced or finish:
            raise ObservationError("not_this_event")
        idle, exited, resubscribed = True, False, False
    elif event_kind == _TERMINATED:
        if flush or closed or window or reduced or finish:
            raise ObservationError("not_this_event")
        if again and ready is not True:
            raise ObservationError("resubscribe")
        idle, exited, resubscribed = True, False, again
    elif event_kind == _DISABLE:
        if again or reduced or finish or heavy:
            raise ObservationError("not_this_event" if not again else "resubscribe")
        if flush is not True:
            raise ObservationError("not_flushed")
        if closed is not True:
            raise ObservationError("sqlite_open")
        if window is not True:
            raise ObservationError("cleanup_window")
        idle, exited, resubscribed, reduced = False, True, False, False
    else:
        if again:
            raise ObservationError("resubscribe")
        if flush or closed or window:
            raise ObservationError("not_this_event")
        if heavy:
            raise ObservationError("reduce_work")
        if reduced is not True:
            raise ObservationError("not_reduced")
        if finish is not True:
            raise ObservationError("drop_current")
        idle, exited, resubscribed = False, False, False
        reduced = True
    return {
        "kind": "bouncer_lifecycle",
        "readable": True,
        "stored": False,
        "joins": False,
        "event_kind": event_kind,
        "acting": False,
        "idle": idle,
        "exited": exited,
        "reduced": reduced,
        "resubscribed": resubscribed,
        "flushed": event_kind == _DISABLE,
        "sqlite_closed": event_kind == _DISABLE,
        "unsandboxed": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def check_bouncer_acceptance(
    *,
    hidden_call: bool = False,
    undocumented_signal: bool = False,
    core_database: bool = False,
    unsandboxed: bool = False,
    side_channel: bool = False,
    implemented: bool = False,
    builds: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read the acceptance bar. The next artifact is not built here."""
    _refuse(hidden_call, "hidden_call", "hidden_call")
    _refuse(undocumented_signal, "undocumented_signal", "undocumented_signal")
    _refuse(core_database, "core_database", "core_database")
    _refuse(unsandboxed, "unsandboxed", "unsandboxed")
    _refuse(side_channel, "side_channel", "side_channel")
    _refuse(implemented, "implemented", "not_implemented")
    _refuse(builds, "builds", "does_not_build")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "bouncer_acceptance",
        "readable": True,
        "stored": False,
        "joins": False,
        "sufficient": True,
        "implemented": False,
        "built": False,
        "next": _NEXT,
        "hidden_call": False,
        "undocumented_signal": False,
        "core_database": False,
        "unsandboxed": False,
        "side_channel": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
