"""Store one live speech participation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An action and a target are written only after check_speech_participation
accepts them.
This module does not copy those rules.
The check returns the action, the target, the accepted bit, registry_presence
false, canonical_search false, relay_eligible false, and private_world_remains
true, so those stay on the row.
The check does not return a kind, a ground, a readable bit, or a stored bit.
The row records the kind, the action, the target, the accepted bit,
registry_presence, canonical_search, relay_eligible, private_world_remains,
and that the row is readable.
The kind is speech_participation.
The accepted bit is true.
registry_presence is false.
canonical_search is false.
relay_eligible is false.
private_world_remains is true.
Section 6 is canonical speech participation.
Canonical suspension removes registry presence, canonical search, and relay
eligibility.
A private world remains.
This is infrastructure governance, not ideology governance.
This store does not suspend, delist, or ban anything.
An action is suspend, delist, or ban.
A target is node, identity, group, or relay.
A ground is infrastructure_abuse, lawful_boundary, or operational_boundary.
The ground stays off the row.
It is not the row.
The accepted private world remains exactly True.
Ideology is not a ground.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the action and the target.
The same action and target does not write again.
A different ground does not write that pair again.
A different action is another row.
A different target is another row.
An action of only spaces is not a row.
A case-different action is not a row.
An empty action is not a row.
A target of only spaces is not a row.
A case-different target is not a row.
An empty target is not a row.
A different accepted bit for that pair is history_rewrite and leaves the row.
A different registry_presence for that pair is history_rewrite and leaves
the row.
A different canonical_search for that pair is history_rewrite and leaves
the row.
A different relay_eligible for that pair is history_rewrite and leaves the
row.
A different private_world_remains for that pair is history_rewrite and leaves
the row.
A different readable bit for that pair is history_rewrite and leaves the row.
A kind that is not speech participation returns without a write.
A missing kind still records the row.
A kind that is not a string and is not speech participation returns without a
write.
A kind that is a string subclass of speech participation is history_rewrite.
A returned action that is missing, not a string, empty, a string subclass, or
not one of the three is history_rewrite.
A returned target that is missing, not a string, empty, a string subclass, or
not one of the four is history_rewrite.
A string subclass is not a string.
A string subclass of an action does not pass the check.
It is action_missing.
A string subclass of a target does not pass the check.
It is target_missing.
A string subclass of a ground does not pass the check.
It is ground_missing.
The check does not return a string subclass.
A returned action that is a string subclass is history_rewrite.
A returned target that is a string subclass is history_rewrite.
The store does not add a subclass rule.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A registry_presence that is missing, not a bool, or not false is
history_rewrite.
A canonical_search that is missing, not a bool, or not false is
history_rewrite.
A relay_eligible that is missing, not a bool, or not false is history_rewrite.
A private_world_remains that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a ground, a balance, a SOL hold, an internal economy,
plugin object semantics, or a fee is history_rewrite when that value is not
false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
An action that is not a string or is empty is action_missing.
That refusal is checked before the target, the ground, and the private world.
A string subclass of an action is action_missing.
A string subclass of suspend is action_missing.
A string subclass of mute is action_missing.
An empty action is action_missing even when the private world is not True or
False.
An empty action is action_missing even when the target is empty.
An empty action is action_missing even when the ground is ideology.
A target that is not a string or is empty is target_missing.
That refusal is checked after the action is a non-empty string and before the
ground.
A string subclass of a target is target_missing.
A string subclass of node is target_missing.
An empty target is target_missing even when the ground is empty.
An empty target is target_missing even when the private world is not True or
False.
A ground that is not a string or is empty is ground_missing.
That refusal is checked after the target is a non-empty string and before the
private world.
A string subclass of a ground is ground_missing.
A string subclass of ideology is ground_missing, not
ideology_governance_refused.
A string subclass of infrastructure_abuse is ground_missing.
An empty ground is ground_missing even when the private world is not True or
False.
An empty ground is ground_missing even when the private world is False.
A private world that is not exactly True and not exactly False is
dishonest_claim.
That refusal is checked after the three strings are non-empty and before the
action set.
A private world of None is dishonest_claim.
A private world of 1 is dishonest_claim.
A private world of 0 is dishonest_claim.
A private world that is a string is dishonest_claim.
A string subclass of a private world is dishonest_claim.
mute with a private world of None is dishonest_claim, not action_unknown.
room with a private world of None is dishonest_claim, not target_unknown.
ideology with a private world of None is dishonest_claim, not
ideology_governance_refused.
offense with a private world of None is dishonest_claim, not ground_unknown.
A private world of False with an accepted action, target, and ground is
private_world_erased.
An action that is not one of the three is action_unknown.
That refusal is checked before the target set.
mute with a target of room is action_unknown, not target_unknown.
An action of only spaces is action_unknown when the private world is True or
False.
A case-different action is action_unknown.
A trailing space on suspend is action_unknown.
A target that is not one of the four is target_unknown.
That refusal is checked before ideology.
room with a ground of ideology is target_unknown, not
ideology_governance_refused.
A target of only spaces is target_unknown.
A case-different target is target_unknown.
A trailing space on node is target_unknown.
ideology is ideology_governance_refused.
That refusal is checked before ground_unknown and before a false private
world.
ideology with a private world of False is ideology_governance_refused, not
private_world_erased.
A case-different ideology is ground_unknown.
A trailing space on ideology is ground_unknown.
A ground that is not one of the three and is not ideology is ground_unknown.
That refusal is checked before a false private world.
offense with a private world of False is ground_unknown, not
private_world_erased.
A ground of only spaces is ground_unknown when the private world is True or
False.
A case-different ground is ground_unknown.
A trailing space on infrastructure_abuse is ground_unknown.
Any other ground is ground_unknown.
A private world of False is private_world_erased when the action, the target,
and the ground are accepted.
The check uses type identity on the action, the target, and the ground.
It does not accept a string subclass.
The check uses identity on the private world.
It accepts only True or False.
It does not accept 1.
The store does not add a looser rule.
A missing action, a missing target, a missing ground, a dishonest claim, an
unknown action, an unknown target, ideology governance, an unknown ground, and
an erased private world write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when the
result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not suspend.
It does not delist.
It does not ban.
It does not store the ground.
It does not store a private key.
The claim is readable.
The action is one section 6 action the check returned.
The target is one section 6 target the check returned.
Registry presence, canonical search, and relay eligibility are false.
A private world remains.
Ideology is not a ground.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_speech_participation import (
    ObservationError,
    check_speech_participation,
)

_TABLE = "live_speech_participation"
_KIND = "speech_participation"
_ACTIONS = frozenset(
    {
        "suspend",
        "delist",
        "ban",
    }
)
_TARGETS = frozenset(
    {
        "node",
        "identity",
        "group",
        "relay",
    }
)
_CLOSED = (
    "ground",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_speech_participation (
    kind TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    registry_presence INTEGER NOT NULL,
    canonical_search INTEGER NOT NULL,
    relay_eligible INTEGER NOT NULL,
    private_world_remains INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, action, target)
)
"""

_INSERT = """
INSERT INTO live_speech_participation (
    kind,
    action,
    target,
    accepted,
    registry_presence,
    canonical_search,
    relay_eligible,
    private_world_remains,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    action,
    target,
    accepted,
    registry_presence,
    canonical_search,
    relay_eligible,
    private_world_remains,
    readable
FROM live_speech_participation
WHERE kind = ? AND action = ? AND target = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_speech_participation table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_speech_participation_no_update",
        """
        CREATE TRIGGER live_speech_participation_no_update
        BEFORE UPDATE ON live_speech_participation
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_speech_participation_no_delete",
        """
        CREATE TRIGGER live_speech_participation_no_delete
        BEFORE DELETE ON live_speech_participation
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


def _false_bit(accepted: dict[str, object], name: str) -> None:
    value = accepted.get(name)
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")


def _participation_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    action = accepted.get("action")
    if type(action) is not str or action not in _ACTIONS:
        raise ObservationError("history_rewrite")
    target = accepted.get("target")
    if type(target) is not str or target not in _TARGETS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    _false_bit(accepted, "registry_presence")
    _false_bit(accepted, "canonical_search")
    _false_bit(accepted, "relay_eligible")
    remains = accepted.get("private_world_remains")
    if type(remains) is not bool or remains is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        action,
        target,
        1,
        0,
        0,
        0,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_speech_participation(
    conn: sqlite3.Connection,
    *,
    action: object,
    target: object,
    ground: object,
    private_world_remains: object,
) -> dict[str, object]:
    """Store one accepted action and target. The same pair does not write again."""
    accepted = check_speech_participation(
        action=action,
        target=target,
        ground=ground,
        private_world_remains=private_world_remains,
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
    key = _participation_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
