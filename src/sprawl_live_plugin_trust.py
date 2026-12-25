"""Store one live plugin-trust claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_trust accepts it.
This module does not copy those rules.
The row records the kind, the plugin id, the tier, whether it is escalated,
whether it is the default class, that it is local only, and that the row is
readable.
The check returns the plugin id, the tier, the escalated bit, the default
bit, and the local-only bit, so those stay on the row.
The signed flag, the marked-untrusted flag, the cross-node flag, the
execution class, and the trust-tier input stay off the row.
Uniqueness is the plugin id, the tier, and the escalated bit.
The same plugin id, the same tier, and the same escalated bit do not write
again.
A false flag does not change the row.
A local dev claim that is signed and a local dev claim that is not signed
are the same row.
A self-hosted claim that is marked untrusted and a self-hosted claim that
is not marked are the same row.
A different plugin id is another row.
A different tier is another row.
An executable class is another row from a manifest-only class.
An unmarked local dev claim is not a row.
An unsigned self-hosted claim is not a row.
An unsigned distributable claim is not a row.
A cross-node claim is not a row.
A different default bit for that triple is history_rewrite and leaves the
row.
A different local-only bit for that triple is history_rewrite and leaves
the row.
A different readable bit for that triple is history_rewrite and leaves the
row.
A kind that is not plugin trust returns without a write.
A plugin id that is missing, not a string, or empty is history_rewrite.
A tier that is missing, not a string, or not one of the three tiers is
history_rewrite.
An escalated bit that is missing or not a bool is history_rewrite.
A default bit that is missing, not a bool, or not the opposite of the
escalated bit is history_rewrite.
A local-only bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a signature, an untrusted mark, cross-node governance,
an execution class, or a trust-tier input is history_rewrite.
A bad plugin id, a bad tier, a bad class, an unmarked local dev claim, an
unsigned hosted claim, a cross-node claim, a dishonest flag, and a hold of
SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not sign a plugin and it does not install a plugin.
It does not store a private key.
It does not read, write, or generate a private key.
A manifest-only class is the default.
An executable class is escalated.
Trust stays local.
A plugin does not govern another node.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_trust import (
    ObservationError,
    check_plugin_trust,
)

_TABLE = "live_plugin_trust"
_KIND = "plugin_trust"
_TIERS = ("local_dev", "self_hosted", "distributable")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "signed",
    "marked_untrusted",
    "cross_node_governance",
    "execution_class",
    "trust_tier",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_trust (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    tier TEXT NOT NULL,
    escalated INTEGER NOT NULL,
    "default" INTEGER NOT NULL,
    local_only INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, plugin_id, tier, escalated)
)
"""

_INSERT = """
INSERT INTO live_plugin_trust (
    kind, plugin_id, tier, escalated, "default", local_only, readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, plugin_id, tier, escalated, "default", local_only, readable
FROM live_plugin_trust
WHERE kind = ? AND plugin_id = ? AND tier = ? AND escalated = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_trust table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_trust_no_update",
        """
        CREATE TRIGGER live_plugin_trust_no_update
        BEFORE UPDATE ON live_plugin_trust
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_trust_no_delete",
        """
        CREATE TRIGGER live_plugin_trust_no_delete
        BEFORE DELETE ON live_plugin_trust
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


def _trust_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    plugin_id = accepted.get("plugin_id")
    if type(plugin_id) is not str or plugin_id == "":
        raise ObservationError("history_rewrite")
    tier = accepted.get("tier")
    if type(tier) is not str or tier not in _TIERS:
        raise ObservationError("history_rewrite")
    escalated = _bool_bit(accepted, "escalated")
    default = _bool_bit(accepted, "default")
    if default is escalated:
        raise ObservationError("history_rewrite")
    local_only = _bool_bit(accepted, "local_only")
    if local_only is not True:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        plugin_id,
        tier,
        1 if escalated else 0,
        1 if default else 0,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2], key[3])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_trust(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    trust_tier: object,
    execution_class: object,
    signed: object = False,
    marked_untrusted: object = False,
    cross_node_governance: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same plugin id, tier, and class do not write again."""
    accepted = check_plugin_trust(
        plugin_id=plugin_id,
        trust_tier=trust_tier,
        execution_class=execution_class,
        signed=signed,
        marked_untrusted=marked_untrusted,
        cross_node_governance=cross_node_governance,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _trust_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
