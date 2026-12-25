"""Store one live runtime subscription claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_subscription accepts it.
This module does not copy those rules.
The check returns the accepted bit, the channel, the subscribed bit, and
stored false.
A missing stored bit still records the row.
The row does not have a stored column.
The check does not return a kind or a readable bit.
Those stay off the returned dict.
The row records the kind, the channel, the subscribed bit, the accepted
bit, and that the row is readable.
The kind on the row is runtime_subscription.
The channel column is channel.
The subscribed column is subscribed.
The accepted bit is true.
Section 3 Subscription enforcement is the runtime subscription claim.
After connect, event delivery is channel-gated.
An unsubscribed channel is not pushed, relayed, or mirrored.
Accepted channels are voice_chat, objects, and plugin.
Those three channels are three rows.
Uniqueness is the channel.
The same channel does not write again.
The subscribed bit is on the row.
It may be true or false.
A channel is a row when the check accepts it.
A subscribed true claim is a row whether pushed, relayed, and mirrored
are true or false.
A subscribed false claim is a row only when pushed, relayed, and mirrored
are all false.
pushed, relayed, and mirrored stay off the row.
The same channel does not write again, including when pushed, relayed,
or mirrored differ and the check still accepts it.
A different subscribed bit for that channel is history_rewrite and leaves
the row.
The check returns stored false on an accepted claim.
A stored bit that is false still records the row.
A stored bit that is true is history_rewrite.
A stored bit that is not a bool returns without a write.
An empty channel or a channel whose type is not str is channel_missing.
That is checked first.
The check uses type is str, not isinstance.
A string subclass is channel_missing.
A string subclass of an empty channel is channel_missing.
A string subclass of voice_chat, objects, or plugin is channel_missing.
It is not a row.
The store does not add a stricter input rule.
A bit that is not exactly True and not exactly False is dishonest_claim.
The order of the bits is subscribed, then pushed, then relayed, then
mirrored.
A channel that is not voice_chat, objects, or plugin is channel_unknown.
subscribed false with pushed true, relayed true, or mirrored true is
unsubscribed_delivery.
Those are not rows.
The order is channel_missing, then dishonest_claim for subscribed, then
dishonest_claim for pushed, then dishonest_claim for relayed, then
dishonest_claim for mirrored, then channel_unknown, then
unsubscribed_delivery.
A bad subscribed bit is dishonest_claim even when the channel is unknown
and even when a delivery bit is bad.
A bad pushed bit is dishonest_claim even when the channel is unknown and
even when relayed or mirrored is bad.
A bad relayed bit is dishonest_claim even when the channel is unknown and
even when mirrored is bad.
An unknown channel with subscribed false and pushed true is
channel_unknown, not unsubscribed_delivery.
voice_chat with subscribed false and pushed true is unsubscribed_delivery.
voice_chat with subscribed false and relayed true is unsubscribed_delivery.
voice_chat with subscribed false and mirrored true is
unsubscribed_delivery.
objects and plugin follow that same rule.
The check returns the channel it was given, subscribed equal to the
subscribed bit, and stored false.
A returned channel that is missing, not a string, empty, a string
subclass, or not one of the three channels is history_rewrite.
Changing the result channel to another word, including
runtime_subscription, is history_rewrite.
It does not return without a write.
A plain channel of voice_chat, objects, or plugin is that row.
A returned subscribed bit that is missing or not a bool is
history_rewrite.
True and false are both accepted on a first row.
A kind that is not runtime subscription returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime subscription returns
without a write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime subscription is
history_rewrite.
A plain kind of runtime subscription on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A different accepted bit for that channel is history_rewrite and leaves
the row.
A different readable bit for that channel is history_rewrite and leaves
the row.
A different subscribed bit for that channel is history_rewrite and leaves
the row.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
pushed, relayed, and mirrored on the result stay off the row.
The returned stored bit stays off the row.
A missing channel, a dishonest claim, an unknown channel, and an
unsubscribed delivery write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not deliver an event.
It does not store a private key.
The claim is readable.
The channel is one section 3 subscription channel.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_subscription import (
    ObservationError,
    check_runtime_subscription,
)

_TABLE = "live_runtime_subscription"
_KIND = "runtime_subscription"
_CHANNELS = frozenset({"voice_chat", "objects", "plugin"})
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
CREATE TABLE IF NOT EXISTS live_runtime_subscription (
    kind TEXT NOT NULL,
    channel TEXT NOT NULL,
    subscribed INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, channel)
)
"""

_INSERT = """
INSERT INTO live_runtime_subscription (
    kind, channel, subscribed, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, channel, subscribed, accepted, readable
FROM live_runtime_subscription
WHERE kind = ? AND channel = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_subscription table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_subscription_no_update",
        """
        CREATE TRIGGER live_runtime_subscription_no_update
        BEFORE UPDATE ON live_runtime_subscription
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_subscription_no_delete",
        """
        CREATE TRIGGER live_runtime_subscription_no_delete
        BEFORE DELETE ON live_runtime_subscription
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


def _subscription_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    channel = accepted.get("channel")
    if type(channel) is not str or channel not in _CHANNELS:
        raise ObservationError("history_rewrite")
    subscribed = accepted.get("subscribed")
    if type(subscribed) is not bool:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        channel,
        1 if subscribed else 0,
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


def store_runtime_subscription(
    conn: sqlite3.Connection,
    *,
    channel: object,
    subscribed: object,
    pushed: object,
    relayed: object,
    mirrored: object,
) -> dict[str, object]:
    """Store one accepted subscription channel. The same channel does not write again."""
    accepted = check_runtime_subscription(
        channel=channel,
        subscribed=subscribed,
        pushed=pushed,
        relayed=relayed,
        mirrored=mirrored,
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
    key = _subscription_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
