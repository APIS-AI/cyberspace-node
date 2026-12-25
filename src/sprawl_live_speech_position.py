"""Store one live speech position after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A position is written only after check_speech_position accepts it.
This module does not copy those rules.
The check returns the utterance and the accepted bit, so those stay on the row.
The check does not return a kind, a category, a readable bit, or a stored bit.
The row records the kind, the utterance, the accepted bit, and that the row is
readable.
The kind is speech_position.
The accepted bit is true.
Sections 1 and 2 are the speech position.
Section 1 is the purpose.
The baseline is the canonical cyberspace.bot grid.
It does not bind a sovereign node.
Section 2 is the core position.
The canonical grid has no hate-speech category and does not punish mere
offense.
An utterance is offensive, hateful, blasphemous, politically_extreme,
socially_repugnant, or disliked.
The category stays off the row.
It is not the row.
The accepted category is none.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the utterance.
The same utterance does not write again.
A category of none does not write it again.
A different utterance is another row.
An utterance of only spaces is not a row.
A case-different utterance is not a row.
An empty utterance is not a row.
A different accepted bit for that utterance is history_rewrite and leaves
the row.
A different readable bit for that utterance is history_rewrite and leaves
the row.
A kind that is not speech position returns without a write.
A missing kind still records the row.
A kind that is not a string and is not speech position returns without a
write.
A kind that is a string subclass of speech position is history_rewrite.
A returned utterance that is missing, not a string, empty, a string
subclass, or not one of the six is history_rewrite.
A string subclass is not a string.
A string subclass of an utterance does not pass the check.
It is utterance_missing.
The check does not return a string subclass.
A returned utterance that is a string subclass is history_rewrite.
The store does not add a subclass rule.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a category, a balance, a SOL hold, an internal economy,
plugin object semantics, or a fee is history_rewrite when that value is not
false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
An utterance that is not a string or is empty is utterance_missing.
That refusal is checked before the category.
A string subclass of an utterance is utterance_missing.
An empty utterance is utterance_missing even when the category is
hate_speech.
An empty category is category_missing.
A category that is not a string is category_missing.
A string subclass of a category is category_missing.
That refusal is checked after the utterance is a non-empty string and before
the utterance set.
An empty category is category_missing even when the utterance is not in the
set.
An utterance of only spaces is utterance_unknown when the category is a
non-empty string.
A case-different utterance is utterance_unknown.
An utterance that is not in the set is utterance_unknown even when the
category is hate_speech.
A category of hate_speech is category_refused.
That refusal is checked after the utterance is in the set.
Any other category is category_unknown.
A category of only spaces is category_unknown.
A case-different category is category_unknown.
The check uses type identity on the utterance and on the category.
It does not accept a string subclass.
A category that is not a string is not a row.
The store does not add a looser rule.
A missing utterance, a missing category, an unknown utterance, a hate-speech
category, and an unknown category write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that speech is punishable.
It does not punish speech.
It does not store a category.
It does not store a private key.
The claim is readable.
The utterance is one section 2 utterance the check returned.
The category is none and stays off the row.
There is no hate-speech category.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_speech_position import (
    ObservationError,
    check_speech_position,
)

_TABLE = "live_speech_position"
_KIND = "speech_position"
_UTTERANCES = frozenset(
    {
        "offensive",
        "hateful",
        "blasphemous",
        "politically_extreme",
        "socially_repugnant",
        "disliked",
    }
)
_CLOSED = (
    "category",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_speech_position (
    kind TEXT NOT NULL,
    utterance TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, utterance)
)
"""

_INSERT = """
INSERT INTO live_speech_position (
    kind, utterance, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, utterance, accepted, readable
FROM live_speech_position
WHERE kind = ? AND utterance = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_speech_position table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_speech_position_no_update",
        """
        CREATE TRIGGER live_speech_position_no_update
        BEFORE UPDATE ON live_speech_position
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_speech_position_no_delete",
        """
        CREATE TRIGGER live_speech_position_no_delete
        BEFORE DELETE ON live_speech_position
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


def _position_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    utterance = accepted.get("utterance")
    if type(utterance) is not str or utterance not in _UTTERANCES:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        utterance,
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


def store_speech_position(
    conn: sqlite3.Connection,
    *,
    utterance: object,
    category: object,
) -> dict[str, object]:
    """Store one accepted utterance. The same utterance does not write again."""
    accepted = check_speech_position(
        utterance=utterance,
        category=category,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _position_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
