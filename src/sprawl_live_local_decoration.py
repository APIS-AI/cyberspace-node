"""Store one live local decoration after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A decoration is written only after check_local_decoration accepts it.
This module does not copy those rules.
The check returns the accepted bit, the kind, and the scope, so those stay
on the row.
profile_scope is the argument name.
The returned key is scope.
The row records the kind, the scope, the accepted bit, and that the row is
readable.
The accepted bit is true.
Section 3.3 is local decoration.
A local decoration is allowed when it is not presented as a canonical badge
and is visually or semantically distinguishable.
Profile inventory visibility needs local scope.
The house example is a node-owner mark shown only while present on a node
they own.
This store does not decide shield rent.
presented_as_canonical and distinguishable stay off the row.
They are not the row.
A kind is house, title, label, or theme.
A scope is local or none.
presented_as_canonical exactly False and distinguishable exactly True are
the only accepted flags.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the kind and the scope.
Those eight pairs are eight rows.
The same pair does not write again.
A different presented bit does not write that pair.
A different distinguishable bit does not write that pair.
An empty kind is not a row.
An empty scope is not a row.
A case-different kind is not a row.
A case-different scope is not a row.
A different accepted bit for that pair is history_rewrite and leaves the
row.
A different readable bit for that pair is history_rewrite and leaves the
row.
The check uses isinstance on the kind and on the profile scope.
A non-empty string subclass is not kind_missing and is not scope_missing.
An empty kind, including a string subclass of an empty kind, is
kind_missing.
That refusal is checked before the scope.
An empty scope, including a string subclass of an empty scope, is
scope_missing.
That refusal is checked before the flags.
The store does not add a stricter input rule.
The check returns the kind and the scope it was given.
A non-empty string subclass of an accepted kind is returned as that same
object.
A non-empty string subclass of an accepted scope is returned as that same
object.
A returned kind that is a string subclass of house, title, label, or theme
is the check's result.
It is stored as that text.
It is not history_rewrite.
A returned scope that is a string subclass of local or none is the check's
result.
It is stored as that text.
It is not history_rewrite.
A later plain string of the same kind and scope does not write again.
A returned kind that is missing, not a string, empty, or not one of the
four is history_rewrite.
A returned scope that is missing, not a string, empty, or not local or none
is history_rewrite.
A string subclass is a string.
The store does not add a subclass rule that refuses an accepted value.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names presented_as_canonical, distinguishable, a balance, a
SOL hold, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A refusal is kind_missing, scope_missing, dishonest_claim, kind_unknown,
canonical_spoof, not_distinguishable, scope_spoof, or scope_unknown.
dishonest_claim checks presented_as_canonical first, then distinguishable.
That refusal is checked after both strings are non-empty and before
kind_unknown.
A presented bit of 1 is dishonest_claim even when the kind is shield.
A presented bit of True with a distinguishable bit that is not an exact bool
is dishonest_claim, not canonical_spoof.
A known kind with presented_as_canonical True and distinguishable exactly
False is canonical_spoof.
That refusal is checked before not_distinguishable.
house with presented True and distinguishable False is canonical_spoof.
A known kind with presented False and distinguishable False is
not_distinguishable.
That refusal is checked before scope_spoof.
profile_scope canonical with the accepted flags is scope_spoof.
That refusal is checked before scope_unknown.
profile_scope canonical with presented True is canonical_spoof, not
scope_spoof.
A scope of profile with the accepted flags is scope_unknown.
A scope of profile with presented True is canonical_spoof, not
scope_unknown.
shield and star are kind_unknown.
That refusal is checked before canonical_spoof.
A case-different house is kind_unknown, and that is checked before
canonical_spoof.
This check does not decide shield rent.
The check uses isinstance on the kind and the scope.
It accepts a non-empty string subclass.
The check uses identity on the two flags.
It accepts only True or False.
It does not accept 1.
The store does not add a looser rule.
The store does not add a stricter input rule.
A missing kind, a missing scope, a dishonest claim, an unknown kind, a
canonical presentation, a decoration that is not distinguishable, a
canonical profile scope, and an unknown scope write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not present a local decoration as a canonical badge.
It does not store the presented bit.
It does not store the distinguishable bit.
It does not store a private key.
The claim is readable.
The kind is house, title, label, or theme.
The scope is local or none.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_local_decoration import (
    ObservationError,
    check_local_decoration,
)

_TABLE = "live_local_decoration"
_KINDS = frozenset({"house", "title", "label", "theme"})
_SCOPES = frozenset({"local", "none"})
_CLOSED = (
    "presented_as_canonical",
    "distinguishable",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_local_decoration (
    kind TEXT NOT NULL,
    scope TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, scope)
)
"""

_INSERT = """
INSERT INTO live_local_decoration (
    kind, scope, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, scope, accepted, readable
FROM live_local_decoration
WHERE kind = ? AND scope = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_local_decoration table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_local_decoration_no_update",
        """
        CREATE TRIGGER live_local_decoration_no_update
        BEFORE UPDATE ON live_local_decoration
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_local_decoration_no_delete",
        """
        CREATE TRIGGER live_local_decoration_no_delete
        BEFORE DELETE ON live_local_decoration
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


def _plain(value: str) -> str:
    if type(value) is str:
        return value
    copied = str.__getitem__(value, slice(None))
    if type(copied) is not str or copied != value:
        raise ObservationError("history_rewrite")
    return copied


def _pair_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if not isinstance(kind, str) or kind not in _KINDS:
        raise ObservationError("history_rewrite")
    scope = accepted.get("scope")
    if not isinstance(scope, str) or scope not in _SCOPES:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        _plain(kind),
        _plain(scope),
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


def store_local_decoration(
    conn: sqlite3.Connection,
    *,
    kind: object,
    presented_as_canonical: object,
    distinguishable: object,
    profile_scope: object,
) -> dict[str, object]:
    """Store one accepted pair. The same pair does not write again."""
    accepted = check_local_decoration(
        kind=kind,
        presented_as_canonical=presented_as_canonical,
        distinguishable=distinguishable,
        profile_scope=profile_scope,
    )
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _pair_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
