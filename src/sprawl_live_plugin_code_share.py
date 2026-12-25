"""Store one live plugin code share after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A share is written only after check_plugin_code_share accepts it.
This module does not copy those rules.
The check returns kind plugin_code_share, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
The kind on the row is plugin_code_share.
A missing kind still records the row.
A plain kind of plugin_code_share is the same row.
A kind that is not plugin code share returns without a write.
A kind that is a string subclass of plugin_code_share is history_rewrite.
A kind that is a string subclass of another word returns without a write.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool returns without a write.
Section 16 is one share of owned plugin code as a room artifact.
An owner or an author places the source bundle.
A human or an agent may inspect it.
Read, write, and lock are explicit.
Room presence does not grant them.
The share does not make the plugin public and does not drop the owner.
One writer holds the lock.
The check does not place the bundle and does not take the lock.
The row records plugin_id, owner_id, room_id, artifact_id, placer_role,
placer_id, author_id, collaborator_id, inspector, permission,
many_collaborators, other_writer, source_bundle, owned,
ordinary_artifact, and single_writer, plus the accepted bit and that
the row is readable.
author_id is null when the check returns None, which is an owner place.
A returned author id that is a plain string is that string.
A returned author id that is empty, a string subclass, or any other
type is history_rewrite.
source_bundle, owned, ordinary_artifact, and single_writer are true
on the row.
A missing one of those four still records the row as true.
One that is not true is history_rewrite.
Uniqueness is plugin_id, room_id, artifact_id, collaborator_id,
permission, and inspector.
The same six do not write again.
read, write, and lock are different rows.
human and agent are different rows.
A different collaborator is another row.
A different plugin, room, or artifact is another row.
owner_id, placer_role, placer_id, author_id, many_collaborators, and
other_writer stay on the row and are not the key.
A different one of those for the same key is history_rewrite and
leaves the row.
many_collaborators may be true or false on a first row.
other_writer may be true only on a read row.
A later flip of either bit is history_rewrite.
The check uses type is str for the ids, the role, the permission,
and the inspector.
A string subclass is not a string.
An empty plugin id, or a plugin id whose type is not str, is
plugin_id_missing.
That is checked first.
owner_id, room_id, artifact_id, placer_id, and collaborator_id follow,
in that order.
The store does not add a stricter input rule.
made_public, unowned, presence_implies_permission, copies_private_store,
places, locks, joins, installs, holds_sol, writes_balance, routes_sol,
and stored stay off the row.
The check returns each of those false on an accepted share.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A stored bit that is not a bool returns without a write before that
rule.
A result that names a balance, an internal economy, plugin object
semantics, or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
A returned plugin id, owner id, room id, artifact id, placer id, or
collaborator id that is missing, not a plain string, or empty is
history_rewrite.
A returned role, permission, or inspector that is missing, not a plain
string, or not one of its accepted words is history_rewrite.
A returned many_collaborators or other_writer that is missing or not
a bool is history_rewrite.
The same planted key does not write again.
A planted accepted bit or readable bit that differs is history_rewrite
and leaves the row.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not place the bundle, does not take the lock, does not join,
does not install, and does not copy a private store.
It does not store a private key.
The claim is readable.
The bundle stays owned.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_code_share import (
    ObservationError,
    check_plugin_code_share,
)

_TABLE = "live_plugin_code_share"
_KIND = "plugin_code_share"
_ROLES = frozenset({"owner", "author"})
_PERMISSIONS = frozenset({"read", "write", "lock"})
_INSPECTORS = frozenset({"human", "agent"})
_OFF = (
    "made_public",
    "unowned",
    "presence_implies_permission",
    "copies_private_store",
    "places",
    "locks",
    "joins",
    "installs",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_code_share (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    room_id TEXT NOT NULL,
    artifact_id TEXT NOT NULL,
    placer_role TEXT NOT NULL,
    placer_id TEXT NOT NULL,
    author_id TEXT,
    collaborator_id TEXT NOT NULL,
    inspector TEXT NOT NULL,
    permission TEXT NOT NULL,
    many_collaborators INTEGER NOT NULL,
    other_writer INTEGER NOT NULL,
    source_bundle INTEGER NOT NULL,
    owned INTEGER NOT NULL,
    ordinary_artifact INTEGER NOT NULL,
    single_writer INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        plugin_id,
        room_id,
        artifact_id,
        collaborator_id,
        permission,
        inspector
    )
)
"""

_INSERT = """
INSERT INTO live_plugin_code_share (
    kind,
    plugin_id,
    owner_id,
    room_id,
    artifact_id,
    placer_role,
    placer_id,
    author_id,
    collaborator_id,
    inspector,
    permission,
    many_collaborators,
    other_writer,
    source_bundle,
    owned,
    ordinary_artifact,
    single_writer,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    owner_id,
    room_id,
    artifact_id,
    placer_role,
    placer_id,
    author_id,
    collaborator_id,
    inspector,
    permission,
    many_collaborators,
    other_writer,
    source_bundle,
    owned,
    ordinary_artifact,
    single_writer,
    accepted,
    readable
FROM live_plugin_code_share
WHERE plugin_id = ?
  AND room_id = ?
  AND artifact_id = ?
  AND collaborator_id = ?
  AND permission = ?
  AND inspector = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_code_share table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_code_share_no_update",
        """
        CREATE TRIGGER live_plugin_code_share_no_update
        BEFORE UPDATE ON live_plugin_code_share
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_code_share_no_delete",
        """
        CREATE TRIGGER live_plugin_code_share_no_delete
        BEFORE DELETE ON live_plugin_code_share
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
    for name in _OFF:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _plain(accepted: dict[str, object], name: str) -> str:
    if name not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[name]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _word(
    accepted: dict[str, object],
    name: str,
    allowed: frozenset[str],
) -> str:
    value = _plain(accepted, name)
    if value not in allowed:
        raise ObservationError("history_rewrite")
    return value


def _author(accepted: dict[str, object]) -> str | None:
    if "author_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["author_id"]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _required_true(accepted: dict[str, object], name: str) -> int:
    if name not in accepted:
        return 1
    if accepted[name] is not True:
        raise ObservationError("history_rewrite")
    return 1


def _choice(accepted: dict[str, object], name: str) -> int:
    if name not in accepted or type(accepted[name]) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if accepted[name] is True else 0


def _share_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    plugin_id = _plain(accepted, "plugin_id")
    owner_id = _plain(accepted, "owner_id")
    room_id = _plain(accepted, "room_id")
    artifact_id = _plain(accepted, "artifact_id")
    placer_role = _word(accepted, "placer_role", _ROLES)
    placer_id = _plain(accepted, "placer_id")
    author_id = _author(accepted)
    collaborator_id = _plain(accepted, "collaborator_id")
    inspector = _word(accepted, "inspector", _INSPECTORS)
    permission = _word(accepted, "permission", _PERMISSIONS)
    many_collaborators = _choice(accepted, "many_collaborators")
    other_writer = _choice(accepted, "other_writer")
    if other_writer == 1 and permission != "read":
        raise ObservationError("history_rewrite")
    source_bundle = _required_true(accepted, "source_bundle")
    owned = _required_true(accepted, "owned")
    ordinary_artifact = _required_true(accepted, "ordinary_artifact")
    single_writer = _required_true(accepted, "single_writer")
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    return (
        kind,
        plugin_id,
        owner_id,
        room_id,
        artifact_id,
        placer_role,
        placer_id,
        author_id,
        collaborator_id,
        inspector,
        permission,
        many_collaborators,
        other_writer,
        source_bundle,
        owned,
        ordinary_artifact,
        single_writer,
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
        (key[1], key[3], key[4], key[8], key[10], key[9]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_code_share(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    owner_id: object,
    room_id: object,
    artifact_id: object,
    placer_role: object,
    placer_id: object,
    collaborator_id: object,
    inspector: object,
    permission: object,
    source_bundle: object,
    owned: object,
    ordinary_artifact: object,
    single_writer: object,
    many_collaborators: object,
    other_writer: object,
    author_id: object = None,
    presence_implies_permission: object = False,
    made_public: object = False,
    unowned: object = False,
    copies_private_store: object = False,
    places: object = False,
    locks: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted share. The same six do not write again."""
    accepted = check_plugin_code_share(
        plugin_id=plugin_id,
        owner_id=owner_id,
        room_id=room_id,
        artifact_id=artifact_id,
        placer_role=placer_role,
        placer_id=placer_id,
        collaborator_id=collaborator_id,
        inspector=inspector,
        permission=permission,
        source_bundle=source_bundle,
        owned=owned,
        ordinary_artifact=ordinary_artifact,
        single_writer=single_writer,
        many_collaborators=many_collaborators,
        other_writer=other_writer,
        author_id=author_id,
        presence_implies_permission=presence_implies_permission,
        made_public=made_public,
        unowned=unowned,
        copies_private_store=copies_private_store,
        places=places,
        locks=locks,
        joins=joins,
        installs=installs,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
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
    key = _share_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
