"""Store one live plugin-install claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_install accepts it.
This module does not copy those rules.
The row records the kind, the policy, that nothing was installed, that
nothing was enabled, whether features are blocked, and that the row is
readable.
The check returns the policy, the installed bit, the enabled bit, and
the features-blocked bit, so those stay on the row.
The required flag, the signature flag, the operator flag, the auto-install
flag, the silent-execute flag, the alters-protocol flag, the headless
flag, the trust flag, the sandbox flag, and the policy-permits flag stay
off the row.
Uniqueness is the policy and the features-blocked bit.
The same policy and the same features-blocked bit do not write again.
A headless accept is the same row.
A plugin that is not required is the open row.
A different policy is another row.
A different features-blocked bit is another row.
A different installed bit, enabled bit, or readable bit for that pair is
history_rewrite and leaves the row.
A kind that is not a plugin install returns without a write.
A policy that is missing, not a string, or not one of the three is
history_rewrite.
An installed bit that is missing, not a bool, or not false is
history_rewrite.
An enabled bit that is missing, not a bool, or not false is
history_rewrite.
A features-blocked bit that is missing or not a bool is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a required flag, a signature, an operator enable, an
auto install, a silent execute, a protocol change, a headless accept, a
trust match, a sandbox, or a policy that permits auto is history_rewrite.
An auto install, a silent execute, a protocol change, a bad policy, a
headless accept that is not trusted, sandboxed, and permitted, a dishonest
flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not install a plugin and it does not enable one.
It does not store a private key.
It does not read, write, or generate a private key.
A plugin is not installed and not enabled.
A headless accept does not enable the plugin.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_install import (
    ObservationError,
    check_plugin_install,
)

_TABLE = "live_plugin_install"
_KIND = "plugin_install"
_POLICIES = ("refuse_connect", "connect_read_only", "escalate_to_operator")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "required",
    "signature_ok",
    "operator_enables",
    "auto_install",
    "silent_execute",
    "alters_protocol",
    "headless_auto",
    "trust_match",
    "sandboxed",
    "policy_permits_auto",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_install (
    kind TEXT NOT NULL,
    policy TEXT NOT NULL,
    installed INTEGER NOT NULL,
    enabled INTEGER NOT NULL,
    features_blocked INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, policy, features_blocked)
)
"""

_INSERT = """
INSERT INTO live_plugin_install (
    kind, policy, installed, enabled, features_blocked, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, policy, installed, enabled, features_blocked, readable
FROM live_plugin_install
WHERE kind = ? AND policy = ? AND features_blocked = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_install table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_install_no_update",
        """
        CREATE TRIGGER live_plugin_install_no_update
        BEFORE UPDATE ON live_plugin_install
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_install_no_delete",
        """
        CREATE TRIGGER live_plugin_install_no_delete
        BEFORE DELETE ON live_plugin_install
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )


def _ensure_trigger(conn: sqlite3.Connection, name: str, sql: str) -> None:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND name = ?",
        (name,),
    ).fetchone()
    if found is None:
        conn.execute(sql)


def _table_exists(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (_TABLE,),
    ).fetchone()
    return found is not None


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _install_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    policy = accepted.get("policy")
    if type(policy) is not str or policy not in _POLICIES:
        raise ObservationError("history_rewrite")
    installed = _bool_bit(accepted, "installed")
    enabled = _bool_bit(accepted, "enabled")
    blocked = _bool_bit(accepted, "features_blocked")
    readable = _bool_bit(accepted, "readable")
    if installed is not False or enabled is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, policy, 0, 0, 1 if blocked else 0, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[4])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_install(
    conn: sqlite3.Connection,
    *,
    required: object,
    signature_ok: object,
    operator_enables: object,
    policy: object,
    auto_install: object = False,
    silent_execute: object = False,
    alters_protocol: object = False,
    headless_auto: object = False,
    trust_match: object = False,
    sandboxed: object = False,
    policy_permits_auto: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same policy and features-blocked bit do not write again."""
    accepted = check_plugin_install(
        required=required,
        signature_ok=signature_ok,
        operator_enables=operator_enables,
        policy=policy,
        auto_install=auto_install,
        silent_execute=silent_execute,
        alters_protocol=alters_protocol,
        headless_auto=headless_auto,
        trust_match=trust_match,
        sandboxed=sandboxed,
        policy_permits_auto=policy_permits_auto,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _install_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
