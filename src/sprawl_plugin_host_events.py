"""Observe three host lifecycle events.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md sections 9.2, 9.3, and 9.4.
plugin.on_disable names a reason and a deadline_ms. The plugin stops new
work and flushes or closes local state. The host may terminate it after
that window. Terminating sooner is early_terminate. Requiring the
termination is must_terminate.

plugin.on_permission_revoked names a permission_id. reason_if_any may be
empty. The plugin stops that surface. The host may end a subscription or
deny a later request when it depends on that permission. Either one for
something else is unrelated.

plugin.on_subscription_terminated names a subscription_id and a reason.
The reasons include permission_removed, signal_unavailable,
target_inaccessible, and policy_change. That list is not closed. signal
stays on the catalog row and is not required here.

The coarse stop stays in node/sprawl_plugin_lifecycle.py. The catalog
fields stay in node/sprawl_plugin_signal_catalog.py. The bouncer reaction
stays in node/sprawl_bouncer_flow.py. This check does not emit the event,
does not join, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_DISABLE = "plugin.on_disable"
_REVOKED = "plugin.on_permission_revoked"
_TERMINATED = "plugin.on_subscription_terminated"
_REASONS = frozenset({
    "permission_removed",
    "signal_unavailable",
    "target_inaccessible",
    "policy_change",
})


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _text(value: object, code: str) -> str:
    if type(value) is not str or value.strip() == "":
        raise ObservationError(code)
    return value


def _quiet(
    *,
    emits: bool,
    joins: bool,
    stores: bool,
    holds_sol: bool,
    writes_balance: bool,
    routes_sol: bool,
) -> None:
    _refuse(emits, "emits", "does_not_emit")
    _refuse(joins, "joins", "does_not_join")
    _refuse(stores, "stores", "does_not_store")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")


def _tail() -> dict[str, object]:
    return {
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def check_plugin_on_disable(
    *,
    reason: str,
    deadline_ms: int,
    stops_new_work: bool = True,
    flushes: bool = True,
    closes: bool = False,
    terminates_before_window: bool = False,
    requires_termination: bool = False,
    emits: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one disable event. The plugin is not stopped here."""
    _quiet(
        emits=emits,
        joins=joins,
        stores=stores,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    named = _text(reason, "bad_reason")
    if type(deadline_ms) is not int or deadline_ms < 0:
        raise ObservationError("bad_deadline")
    if _bool(stops_new_work, "stops_new_work") is not True:
        raise ObservationError("still_working")
    flushed = _bool(flushes, "flushes")
    closed = _bool(closes, "closes")
    if flushed is not True and closed is not True:
        raise ObservationError("not_closed")
    _refuse(terminates_before_window, "terminates_before_window", "early_terminate")
    _refuse(requires_termination, "requires_termination", "must_terminate")
    return {
        "kind": "plugin_host_event",
        "readable": True,
        "stored": False,
        "emitted": False,
        "joins": False,
        "event_kind": _DISABLE,
        "reason": named,
        "deadline_ms": deadline_ms,
        "stops_new_work": True,
        "local_state_closed": True,
        "may_terminate_after_window": True,
        **_tail(),
    }


def check_plugin_on_permission_revoked(
    *,
    permission_id: str,
    reason_if_any: str = "",
    reason_required: bool = False,
    stops_surface: bool = True,
    ends_subscription: bool = False,
    denies_request: bool = False,
    depends: bool = True,
    emits: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one revocation event. The surface is not changed here."""
    _quiet(
        emits=emits,
        joins=joins,
        stores=stores,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    permission = _text(permission_id, "bad_permission")
    if type(reason_if_any) is not str:
        raise ObservationError("bad_reason")
    _refuse(reason_required, "reason_required", "reason_optional")
    if _bool(stops_surface, "stops_surface") is not True:
        raise ObservationError("still_using")
    ends = _bool(ends_subscription, "ends_subscription")
    denies = _bool(denies_request, "denies_request")
    named = _bool(depends, "depends")
    if (ends or denies) and named is not True:
        raise ObservationError("unrelated")
    return {
        "kind": "plugin_host_event",
        "readable": True,
        "stored": False,
        "emitted": False,
        "joins": False,
        "event_kind": _REVOKED,
        "permission_id": permission,
        "reason_if_any": reason_if_any,
        "reason_optional": True,
        "stops_surface": True,
        "ends_subscription": ends,
        "denies_request": denies,
        **_tail(),
    }


def check_plugin_on_subscription_terminated(
    *,
    subscription_id: str,
    reason: str,
    closed: bool = False,
    signal_required: bool = False,
    stays_valid: bool = False,
    emits: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one termination event. The subscription stays in place."""
    _quiet(
        emits=emits,
        joins=joins,
        stores=stores,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    subscription = _text(subscription_id, "bad_subscription")
    named = _text(reason, "bad_reason")
    _refuse(closed, "closed", "reasons_closed")
    _refuse(signal_required, "signal_required", "signal_not_required")
    _refuse(stays_valid, "stays_valid", "still_valid")
    return {
        "kind": "plugin_host_event",
        "readable": True,
        "stored": False,
        "emitted": False,
        "joins": False,
        "event_kind": _TERMINATED,
        "subscription_id": subscription,
        "reason": named,
        "reason_listed": named in _REASONS,
        "reasons_open": True,
        "signal_required": False,
        "valid": False,
        **_tail(),
    }
