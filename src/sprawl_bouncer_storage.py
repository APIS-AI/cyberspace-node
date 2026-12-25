"""Observe the Executable Bouncer local tables.

protocol/specs/SPRAWL_EXECUTABLE_BOUNCER_PLUGIN_SPEC_V1.md section 8.
The file is state.sqlite under plugins/installed/sprawl.executable_bouncer/data.
The tables are room_rules, identity_allowlist, identity_denylist, and
admission_log. admission_log is not a host audit. confirmed_join_at is a
column. The light client does not deliver room.on_join, so a recorded
confirmation from that signal is unsupported_signal.

default_mode is allow or deny. capacity_limit is a nullable integer.
A bool is not an integer. This check does not open the file, does not
create a table, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PLUGIN_ID = "sprawl.executable_bouncer"
_FILE = "state.sqlite"
_UNSET = object()
_TABLES = {
    "room_rules": ("room_id", "default_mode", "capacity_limit", "updated_at"),
    "identity_allowlist": ("room_id", "identity_id", "note", "created_at"),
    "identity_denylist": ("room_id", "identity_id", "reason", "created_at"),
    "admission_log": (
        "join_request_id",
        "room_id",
        "identity_id",
        "decision",
        "reason",
        "decided_at",
        "confirmed_join_at",
    ),
}
_MODES = frozenset({"allow", "deny"})
_ALLOW_REASONS = frozenset({"allowlist_match", "default_allow"})
_DENY_REASONS = frozenset(
    {
        "denylist_match",
        "capacity_limit_reached",
        "default_deny",
        "permission_unavailable",
        "plugin_unavailable",
    }
)


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _mode(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str or value not in _MODES:
        raise ObservationError("bad_mode")
    return value


def _capacity(value: object) -> int | None:
    if value is _UNSET or value is None:
        return None
    if type(value) is not int:
        raise ObservationError("bad_capacity")
    return value


def _decision(decision: object, reason: object) -> tuple[str | None, str | None]:
    if decision is None and reason is None:
        return None, None
    if decision is None:
        raise ObservationError("decision_missing")
    if reason is None:
        raise ObservationError("reason_missing")
    if type(decision) is not str or decision not in _MODES:
        raise ObservationError("bad_decision")
    allowed = _ALLOW_REASONS if decision == "allow" else _DENY_REASONS
    if type(reason) is not str or reason not in allowed:
        if type(reason) is str and reason in _ALLOW_REASONS | _DENY_REASONS:
            raise ObservationError("reason_mismatch")
        raise ObservationError("bad_reason")
    return decision, reason


def check_bouncer_storage(
    *,
    table: str,
    plugin_id: str,
    data_dir: str,
    file_name: str = _FILE,
    columns: tuple[str, ...] | None = None,
    default_mode: str | None = None,
    capacity_limit: object = _UNSET,
    decision: str | None = None,
    reason: str | None = None,
    host_audit: bool = False,
    core_table: bool = False,
    opens: bool = False,
    creates: bool = False,
    outside_storage: bool = False,
    confirms_join: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one bouncer table. The file stays closed."""
    if type(table) is not str or table not in _TABLES:
        raise ObservationError("bad_table")
    if type(plugin_id) is not str or plugin_id != _PLUGIN_ID:
        raise ObservationError("bad_plugin")
    if type(file_name) is not str or file_name != _FILE:
        raise ObservationError("bad_file")
    needle = "plugins/installed/" + _PLUGIN_ID + "/data"
    if type(data_dir) is not str or needle not in data_dir or ".." in data_dir:
        raise ObservationError("bad_dir")
    _refuse(host_audit, "host_audit", "not_host_audit")
    _refuse(core_table, "core_table", "core_table")
    _refuse(opens, "opens", "does_not_open")
    _refuse(creates, "creates", "does_not_create")
    _refuse(outside_storage, "outside_storage", "outside_storage")
    _refuse(confirms_join, "confirms_join", "unsupported_signal")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    if columns is not None and (type(columns) is not tuple or columns != _TABLES[table]):
        raise ObservationError("bad_columns")
    rules = table == "room_rules"
    logged = table == "admission_log"
    if not rules and (default_mode is not None or capacity_limit is not _UNSET):
        raise ObservationError("not_this_table")
    if not logged and (decision is not None or reason is not None):
        raise ObservationError("not_this_table")
    mode = _mode(default_mode) if rules else None
    capacity = _capacity(capacity_limit) if rules else None
    named_decision, named_reason = _decision(decision, reason) if logged else (None, None)
    return {
        "kind": "bouncer_storage",
        "readable": True,
        "stored": False,
        "opened": False,
        "created": False,
        "joins": False,
        "plugin_id": _PLUGIN_ID,
        "file": _FILE,
        "table": table,
        "columns": _TABLES[table],
        "host_audit": False,
        "default_mode": mode,
        "capacity_limit": capacity,
        "capacity_nullable": rules,
        "decision": named_decision,
        "reason": named_reason,
        "confirmation_delivered": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
