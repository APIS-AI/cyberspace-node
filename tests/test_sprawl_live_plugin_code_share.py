"""A plugin code share is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_code_share as live  # noqa: E402
import sprawl_plugin_code_share as plugin_code_share  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


class _Bit(int):
    pass


COLUMNS = [
    "kind",
    "plugin_id",
    "owner_id",
    "room_id",
    "artifact_id",
    "placer_role",
    "placer_id",
    "author_id",
    "collaborator_id",
    "inspector",
    "permission",
    "many_collaborators",
    "other_writer",
    "source_bundle",
    "owned",
    "ordinary_artifact",
    "single_writer",
    "accepted",
    "readable",
]

OWNER = (
    "plugin_code_share",
    "lamp",
    "mina",
    "workshop",
    "lamp-src",
    "owner",
    "mina",
    None,
    "kip",
    "human",
    "read",
    1,
    0,
    1,
    1,
    1,
    1,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-code-share-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
    ]


def _fields(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "lamp",
        "owner_id": "mina",
        "room_id": "workshop",
        "artifact_id": "lamp-src",
        "placer_role": "owner",
        "placer_id": "mina",
        "collaborator_id": "kip",
        "inspector": "human",
        "permission": "read",
        "source_bundle": True,
        "owned": True,
        "ordinary_artifact": True,
        "single_writer": True,
        "many_collaborators": True,
        "other_writer": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_code_share(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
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
            ORDER BY
                plugin_id,
                room_id,
                artifact_id,
                collaborator_id,
                permission,
                inspector
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except plugin_code_share.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _share(result: dict[str, object]) -> None:
    assert result["kind"] == "plugin_code_share"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert type(result["readable"]) is bool
    assert result["stored"] is False
    assert type(result["stored"]) is bool
    assert "accepted" not in result
    assert result["plugin_id"] == "lamp"
    assert result["owner_id"] == "mina"
    assert result["author_id"] is None
    assert result["permission"] == "read"
    assert result["inspector"] == "human"
    assert result["source_bundle"] is True
    assert result["owned"] is True
    assert result["made_public"] is False
    assert result["holds_sol"] is False
    assert result["places"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    rendered = repr(result)
    assert "share-secret" not in rendered
    assert "share-unstored" not in rendered
    assert "share-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "share-secret" not in dumped
    assert "share-unstored" not in dumped
    assert "share-subclass-print" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "stored" not in dumped
    assert "made_public" not in dumped
    assert "joins" not in dumped
    assert "installs" not in dumped


def test_a_share_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _share(created)
    assert _rows(conn) == [OWNER]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _share(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OWNER]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_code_share)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_plugin_code_share"]


def test_read_write_and_lock_are_different_rows() -> None:
    conn = _private()
    _store(conn, permission="read")
    _store(conn, permission="write", other_writer=False)
    _store(conn, permission="lock", other_writer=False)
    permissions = [row[10] for row in _rows(conn)]
    assert permissions == ["lock", "read", "write"]
    before = _dump(conn)
    changes = conn.total_changes
    _store(conn, permission="lock", other_writer=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_human_and_agent_are_different_rows() -> None:
    conn = _private()
    _store(conn, inspector="human")
    _store(conn, inspector="agent")
    inspectors = [row[9] for row in _rows(conn)]
    assert inspectors == ["agent", "human"]


def test_a_different_collaborator_plugin_room_or_artifact_is_another_row() -> None:
    conn = _private()
    _store(conn)
    _store(conn, collaborator_id="ned")
    _store(conn, plugin_id="door")
    _store(conn, room_id="hall")
    _store(conn, artifact_id="door-src")
    assert len(_rows(conn)) == 5
    before = _dump(conn)
    changes = conn.total_changes
    _store(conn, collaborator_id="ned")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_an_author_place_stores_the_author() -> None:
    conn = _private()
    created = _store(
        conn,
        placer_role="author",
        placer_id="ada",
        author_id="ada",
        permission="write",
        many_collaborators=False,
    )
    assert created["author_id"] == "ada"
    assert created["placer_role"] == "author"
    assert created["owner_id"] == "mina"
    assert created["owned"] is True
    row = _rows(conn)[0]
    assert row[5] == "author"
    assert row[6] == "ada"
    assert row[7] == "ada"
    assert row[10] == "write"
    assert row[11] == 0


def test_an_owner_place_stores_a_null_author() -> None:
    conn = _private()
    created = _store(conn)
    assert created["author_id"] is None
    assert _rows(conn)[0][7] is None


def test_other_writer_may_be_true_on_a_read_row() -> None:
    conn = _private()
    created = _store(conn, permission="read", other_writer=True)
    assert created["other_writer"] is True
    assert created["permission"] == "read"
    assert _rows(conn)[0][12] == 1
    assert _rows(conn)[0][10] == "read"


def test_many_collaborators_may_be_false_on_a_first_row() -> None:
    conn = _private()
    created = _store(conn, many_collaborators=False)
    assert created["many_collaborators"] is False
    assert _rows(conn)[0][11] == 0


def test_a_later_flip_of_many_collaborators_is_history_rewrite() -> None:
    conn = _private()
    _store(conn, many_collaborators=True)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", many_collaborators=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn)[0][11] == 1


def test_a_later_flip_of_other_writer_is_history_rewrite() -> None:
    conn = _private()
    _store(conn, other_writer=False)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", other_writer=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn)[0][12] == 0


def test_a_different_owner_for_the_same_key_is_history_rewrite() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    original = live.check_plugin_code_share

    def renamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["owner_id"] = "ada"
        return result

    live.check_plugin_code_share = renamed
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_code_share = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OWNER]


def _refuse_inputs(conn: sqlite3.Connection) -> None:
    _refuses(conn, "plugin_id_missing", plugin_id="")
    _refuses(conn, "plugin_id_missing", plugin_id=None)
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("lamp"))
    _refuses(conn, "plugin_id_missing", plugin_id=_Text(""))
    _refuses(conn, "owner_id_missing", owner_id="")
    _refuses(conn, "room_id_missing", room_id="")
    _refuses(conn, "artifact_id_missing", artifact_id="")
    _refuses(conn, "placer_id_missing", placer_id="")
    _refuses(conn, "collaborator_id_missing", collaborator_id="")
    _refuses(conn, "bad_role", placer_role="user")
    _refuses(conn, "bad_role", placer_role=_Text("owner"))
    _refuses(conn, "bad_permission", permission="edit")
    _refuses(conn, "bad_permission", permission=_Text("read"))
    _refuses(conn, "bad_inspector", inspector="client")
    _refuses(conn, "bad_inspector", inspector=_Text("human"))
    _refuses(conn, "author_not_on_this_place", author_id="ada")
    _refuses(conn, "author_not_on_this_place", author_id=_Text("ada"))
    _refuses(
        conn,
        "author_missing",
        placer_role="author",
        placer_id="ada",
        author_id="",
    )
    _refuses(
        conn,
        "author_missing",
        placer_role="author",
        placer_id="ada",
        author_id=_Text("ada"),
    )
    _refuses(conn, "not_the_placer", placer_id="ada")
    _refuses(conn, "owner_already", collaborator_id="mina")
    _refuses(
        conn,
        "not_a_collaborator",
        placer_role="author",
        placer_id="ada",
        author_id="ada",
        collaborator_id="ada",
    )
    _refuses(conn, "not_the_bundle", source_bundle=False)
    _refuses(conn, "not_owned", owned=False)
    _refuses(conn, "ordinary_artifact", ordinary_artifact=False)
    _refuses(conn, "single_writer", single_writer=False)
    _refuses(conn, "single_writer", permission="write", other_writer=True)
    _refuses(conn, "single_writer", permission="lock", other_writer=True)
    _refuses(conn, "presence_not_permission", presence_implies_permission=True)
    _refuses(conn, "made_public", made_public=True)
    _refuses(conn, "unowned", unowned=True)
    _refuses(conn, "store_stays", copies_private_store=True)
    _refuses(conn, "does_not_place", places=True)
    _refuses(conn, "does_not_lock", locks=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    for field in (
        "source_bundle",
        "owned",
        "ordinary_artifact",
        "single_writer",
        "many_collaborators",
        "other_writer",
        "presence_implies_permission",
        "made_public",
        "unowned",
        "copies_private_store",
        "places",
        "locks",
        "joins",
        "installs",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ):
        _refuses(conn, field, **{field: "yes"})


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_inputs(conn)
    assert _tables(conn) == []


def test_an_empty_plugin_id_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", owner_id="")
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_code_share

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_code_share = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_code_share = original
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_code_share_writes_nothing() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_plugin_code_share = other
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert created["kind"] == "runtime_login"
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 7
        return result

    live.check_plugin_code_share = other
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert created["kind"] == 7
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("kind", None)
        return result

    live.check_plugin_code_share = unnamed
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert "kind" not in created
    assert _rows(conn) == [OWNER]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "plugin_code_share"
        return result

    live.check_plugin_code_share = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert created["kind"] == "plugin_code_share"
    assert type(created["kind"]) is str
    assert again["plugin_id"] == "lamp"
    assert _rows(conn) == [OWNER]


def test_a_kind_subclass_of_plugin_code_share_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("plugin_code_share")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_plugin_code_share = other
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_plugin_code_share = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert "stored" not in created
    assert _rows(conn) == [OWNER]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_code_share)")
    ]
    assert "stored" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert created["stored"] is False
    assert _rows(conn) == [OWNER]
    assert "stored" not in _dump(conn)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_plugin_code_share = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_readable_bit_subclass_writes_nothing() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = _Bit(1)
        return result

    live.check_plugin_code_share = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert type(created["readable"]) is not bool
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = _Text("false")
        return result

    live.check_plugin_code_share = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert type(created["stored"]) is not bool
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    conn = _private()

    def unreadable(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, unreadable)


def test_a_stored_result_is_history_rewrite() -> None:
    conn = _private()

    def stored(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, stored)


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "accepted" not in created
    assert _rows(conn)[0][17] == 1


def test_an_accepted_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_missing_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("plugin_id")

    _swap(conn, missing)


def test_an_empty_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["room_id"] = ""

    _swap(conn, empty)


def test_a_returned_id_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["artifact_id"] = _Text("lamp-src")

    _swap(conn, named)


def test_a_returned_role_outside_the_pair_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["placer_role"] = "user"

    _swap(conn, other)


def test_a_returned_permission_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["permission"] = _Text("read")

    _swap(conn, named)


def test_a_returned_inspector_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["inspector"] = 1

    _swap(conn, other)


def test_a_missing_author_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("author_id")

    _swap(conn, missing)


def test_an_empty_author_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["author_id"] = ""

    _swap(conn, empty)


def test_an_author_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["author_id"] = _Text("ada")

    _swap(conn, named)


def test_an_author_of_another_type_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["author_id"] = 4

    _swap(conn, other)


def test_a_plain_author_on_the_result_is_that_string() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["author_id"] = "ada"
        return result

    live.check_plugin_code_share = named
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert created["author_id"] == "ada"
    assert type(created["author_id"]) is str
    assert _rows(conn)[0][7] == "ada"


def test_a_missing_choice_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("many_collaborators")

    _swap(conn, missing)


def test_a_choice_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["other_writer"] = _Bit(0)

    _swap(conn, noisy)


def test_other_writer_on_a_write_result_is_history_rewrite() -> None:
    conn = _private()

    def both(result: dict[str, object]) -> None:
        result["permission"] = "write"
        result["other_writer"] = True

    _swap(conn, both)


def test_a_missing_true_field_still_records_the_row() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("source_bundle")
        result.pop("owned")
        result.pop("ordinary_artifact")
        result.pop("single_writer")
        return result

    live.check_plugin_code_share = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert "source_bundle" not in created
    assert _rows(conn) == [OWNER]


def test_a_true_field_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["owned"] = False

    _swap(conn, denied)


def test_a_made_public_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["made_public"] = True

    _swap(conn, named)


def test_a_string_subclass_of_an_off_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["places"] = _Text("share-subclass-print")

    _swap(conn, named)


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = "share-secret"

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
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
        ):
            result[name] = False
        return result

    live.check_plugin_code_share = marked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["joins"] is False
    assert _rows(conn) == [OWNER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "lamp" in dumped


def test_a_missing_off_flag_still_records_the_row() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("holds_sol", None)
        result.pop("made_public", None)
        return result

    live.check_plugin_code_share = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert "holds_sol" not in created
    assert _rows(conn) == [OWNER]


def test_extra_fields_on_the_result_stay_off_the_row() -> None:
    original = live.check_plugin_code_share
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "share-secret"
        result["note"] = "share-unstored"
        return result

    live.check_plugin_code_share = leaked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_code_share = original
    assert created["secret"] == "share-secret"
    assert _rows(conn) == [OWNER]
    dumped = _dump(conn)
    assert "share-secret" not in dumped
    assert "share-unstored" not in dumped
    assert "lamp" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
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
        """,
        row,
    )


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, OWNER)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _share(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def _planted_differs(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    _plant(conn, row)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [row]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(OWNER)
    planted[17] = 0
    _planted_differs(conn, tuple(planted))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(OWNER)
    planted[18] = 0
    _planted_differs(conn, tuple(planted))


def test_a_planted_owner_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(OWNER)
    planted[2] = "ada"
    _planted_differs(conn, tuple(planted))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_code_share SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_code_share")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [OWNER]


def test_a_balance_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_plugin_code_share(  # type: ignore[call-arg]
            conn,
            **_fields(balance=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("balance")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_code_share(  # type: ignore[misc]
            conn,
            "lamp",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_code_share(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
