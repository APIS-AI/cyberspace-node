"""Store one live speech ideology after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A trigger is written only after check_speech_ideology accepts it.
This module does not copy those rules.
The check returns the trigger and the accepted bit, so those stay on the row.
The check does not return a kind, a legal ground, a readable bit, or a stored bit.
The row records the kind, the trigger, the accepted bit, and that the row is
readable.
The kind is speech_ideology.
The accepted bit is true.
Section 4 is the ideology boundary.
The canonical grid does not delist, ban, or suppress a person, group, or node
merely because of its ideology.
Extremist politics, hateful rhetoric, and a group existing are not triggers.
Ideology alone is not a delist, ban, or suppression trigger.
A trigger is true_threat, fraud, or infrastructure_attack.
The legal ground stays off the row.
It is not the row.
The accepted legal ground is True.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the trigger.
The same trigger does not write again.
A legal ground of True does not write it again.
A different trigger is another row.
A trigger of only spaces is not a row.
A case-different trigger is not a row.
An empty trigger is not a row.
A different accepted bit for that trigger is history_rewrite and leaves
the row.
A different readable bit for that trigger is history_rewrite and leaves
the row.
A kind that is not speech ideology returns without a write.
A missing kind still records the row.
A kind that is not a string and is not speech ideology returns without a
write.
A kind that is a string subclass of speech ideology is history_rewrite.
A returned trigger that is missing, not a string, empty, a string subclass,
or not one of the three is history_rewrite.
A string subclass is not a string.
A string subclass of a trigger does not pass the check.
It is trigger_missing.
The check does not return a string subclass.
A returned trigger that is a string subclass is history_rewrite.
The store does not add a subclass rule.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a legal ground, a balance, a SOL hold, an internal
economy, plugin object semantics, or a fee is history_rewrite when that
value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A trigger that is not a string or is empty is trigger_missing.
That refusal is checked before the legal ground.
A string subclass of a trigger is trigger_missing.
A string subclass of extremist_politics is trigger_missing.
A string subclass of true_threat is trigger_missing.
An empty trigger is trigger_missing even when the legal ground is not True
or False.
An empty trigger is trigger_missing even when the legal ground is False.
A legal ground that is not exactly True and not exactly False is
dishonest_claim.
That refusal is checked after the trigger is a non-empty string and before
the ideology set.
A legal ground of None is dishonest_claim.
A legal ground of 1 is dishonest_claim.
A legal ground of 0 is dishonest_claim.
A legal ground that is a string is dishonest_claim.
A string subclass of a legal ground is dishonest_claim.
extremist_politics with a legal ground of None is dishonest_claim, not
ideology_not_trigger.
true_threat with a legal ground of None is dishonest_claim, not
ground_missing.
A trigger of only spaces with a legal ground of None is dishonest_claim,
not trigger_unknown.
extremist_politics, hateful_rhetoric, and group_exists are
ideology_not_trigger.
That refusal is checked for a legal ground of True and a legal ground of
False.
A case-different extremist_politics is trigger_unknown.
A trailing space on extremist_politics is trigger_unknown.
true_threat, fraud, and infrastructure_attack with a legal ground of False
are ground_missing.
A case-different true_threat with a legal ground of False is
trigger_unknown, not ground_missing.
A trailing space on true_threat is trigger_unknown.
A trigger of only spaces is trigger_unknown when the legal ground is True
or False.
A case-different trigger is trigger_unknown.
Any other trigger is trigger_unknown.
The check uses type identity on the trigger.
It does not accept a string subclass.
The check uses identity on the legal ground.
It accepts only True or False.
It does not accept 1.
The store does not add a looser rule.
A missing trigger, a dishonest claim, an ideology that is not a trigger, a
missing ground, and an unknown trigger write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not delist.
It does not ban.
It does not suppress.
It does not treat ideology as a trigger.
It does not store the legal ground.
It does not store a private key.
The claim is readable.
The trigger is one section 4 trigger the check returned.
Ideology alone is not a delist, ban, or suppression trigger.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_speech_ideology import (
    ObservationError,
    check_speech_ideology,
)

_TABLE = "live_speech_ideology"
_KIND = "speech_ideology"
_TRIGGERS = frozenset(
    {
        "true_threat",
        "fraud",
        "infrastructure_attack",
    }
)
_CLOSED = (
    "legal_ground",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_speech_ideology (
    kind TEXT NOT NULL,
    trigger TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, trigger)
)
"""

_INSERT = """
INSERT INTO live_speech_ideology (
    kind, trigger, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, trigger, accepted, readable
FROM live_speech_ideology
WHERE kind = ? AND trigger = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_speech_ideology table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_speech_ideology_no_update",
        """
        CREATE TRIGGER live_speech_ideology_no_update
        BEFORE UPDATE ON live_speech_ideology
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_speech_ideology_no_delete",
        """
        CREATE TRIGGER live_speech_ideology_no_delete
        BEFORE DELETE ON live_speech_ideology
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


def _ideology_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    trigger = accepted.get("trigger")
    if type(trigger) is not str or trigger not in _TRIGGERS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        trigger,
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


def store_speech_ideology(
    conn: sqlite3.Connection,
    *,
    trigger: object,
    legal_ground: object,
) -> dict[str, object]:
    """Store one accepted trigger. The same trigger does not write again."""
    accepted = check_speech_ideology(
        trigger=trigger,
        legal_ground=legal_ground,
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
    key = _ideology_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
