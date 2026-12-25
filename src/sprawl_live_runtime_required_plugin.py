"""Store one live runtime required-plugin claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_required_plugin accepts it.
This module does not copy those rules.
The check returns the accepted bit, the enforcement, and blocked false.
It does not return stored.
A missing stored bit still records the row.
blocked false still records the row.
It is the check's own return, so the store does not treat it as
history_rewrite.
The row does not have a blocked column.
The row does not have a stored column.
The check does not return a kind, a readable bit, installed, or trusted.
Those stay off the row.
The row records the kind, the enforcement, the accepted bit, and that
the row is readable.
The kind is runtime_required_plugin.
The accepted bit is true.
Section 3 Required Plugins is the runtime required-plugin claim.
Enforcement values that can be rows are off and active.
Off accepts either installed bit and either trusted bit.
Active is a row only when installed is true and trusted is true.
Any other active pair is missing_required_plugins.
It is not a row.
An unknown enforcement is enforcement_unknown.
An empty enforcement or an enforcement that is not a string is
enforcement_missing.
An installed bit that is not exactly True and not exactly False is
dishonest_claim.
A trusted bit that is not exactly True and not exactly False is
dishonest_claim.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the enforcement.
Those two enforcements are two rows.
The same enforcement does not write again.
A different installed bit or trusted bit for off is the same row.
A different accepted bit for that enforcement is history_rewrite and
leaves the row.
A different readable bit for that enforcement is history_rewrite and
leaves the row.
The check uses isinstance on the enforcement.
A string subclass is a string for the check.
An empty enforcement, including a string subclass of an empty
enforcement, is enforcement_missing.
That refusal is checked before the bools.
A string subclass of off passes the check, and the returned enforcement
is the literal off.
A string subclass of active with both bits true passes the check, and
the returned enforcement is the literal active.
The store does not add a stricter input rule.
A string subclass of an unknown enforcement is enforcement_unknown.
The order is enforcement_missing, then dishonest_claim for installed,
then dishonest_claim for trusted, then enforcement_unknown, then the
off accept, then the active accept, then missing_required_plugins.
A bad installed bit is dishonest_claim even when trusted is bad and even
when enforcement is unknown.
A bad trusted bit is dishonest_claim even when enforcement is unknown.
Active with installed false is missing_required_plugins after the bools
are exact.
The check returns blocked false.
A returned enforcement that is missing, not a string, empty, a string
subclass, or not off or active is history_rewrite.
A blocked bit that is true is history_rewrite.
A blocked bit that is missing still records the row.
A blocked bit that is not a bool returns without a write.
A blocked bit that is false still records the row and stays off it.
A kind that is not runtime required plugin returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime required plugin returns
without a write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime required plugin is
history_rewrite.
A plain kind of runtime required plugin on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
An installed bit or a trusted bit on the result stays off the row.
A missing enforcement, a dishonest claim, an unknown enforcement, and a
missing required plugin write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not install a plugin.
It does not block a real login.
It does not store a private key.
The claim is readable.
The enforcement is one section 3 required-plugin enforcement.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_required_plugin import (
    ObservationError,
    check_runtime_required_plugin,
)

_TABLE = "live_runtime_required_plugin"
_KIND = "runtime_required_plugin"
_ENFORCEMENTS = frozenset({"off", "active"})
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_runtime_required_plugin (
    kind TEXT NOT NULL,
    enforcement TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, enforcement)
)
"""

_INSERT = """
INSERT INTO live_runtime_required_plugin (
    kind, enforcement, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, enforcement, accepted, readable
FROM live_runtime_required_plugin
WHERE kind = ? AND enforcement = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_required_plugin table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_required_plugin_no_update",
        """
        CREATE TRIGGER live_runtime_required_plugin_no_update
        BEFORE UPDATE ON live_runtime_required_plugin
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_required_plugin_no_delete",
        """
        CREATE TRIGGER live_runtime_required_plugin_no_delete
        BEFORE DELETE ON live_runtime_required_plugin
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _plugin_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    enforcement = accepted.get("enforcement")
    if type(enforcement) is not str or enforcement not in _ENFORCEMENTS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        enforcement,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_runtime_required_plugin(
    conn: sqlite3.Connection,
    *,
    enforcement: object,
    installed: object,
    trusted: object,
) -> dict[str, object]:
    """Store one accepted enforcement. The same one does not write again."""
    accepted = check_runtime_required_plugin(
        enforcement=enforcement,
        installed=installed,
        trusted=trusted,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for name in ("stored", "readable", "blocked"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    if "blocked" in accepted and accepted["blocked"] is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _plugin_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
