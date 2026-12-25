"""A runtime message claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_message as live  # noqa: E402
import sprawl_runtime_message as message  # noqa: E402


class _Text(str):
    pass


class _Bit(int):
    pass


COLUMNS = [
    "kind",
    "message_kind",
    "body_stored",
    "accepted",
    "readable",
]

ROOM = (
    "runtime_message",
    "room",
    1,
    1,
    1,
)

DIRECT = (
    "runtime_message",
    "direct",
    0,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-message-")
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
        "kind": "room",
        "stores_readable_body": True,
        "auth_valid": True,
    }
    fields.update(overrides)
    return fields


def _direct(**overrides: object) -> dict[str, object]:
    fields = _fields(
        kind="direct",
        stores_readable_body=False,
        auth_valid=True,
    )
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_message(conn, **_fields(**overrides))


def _store_direct(
    conn: sqlite3.Connection,
    **overrides: object,
) -> dict[str, object]:
    return live.store_runtime_message(conn, **_direct(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, message_kind, body_stored, accepted, readable
            FROM live_runtime_message
            ORDER BY message_kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except message.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    kind: str = "room",
    *,
    body_stored: bool = True,
) -> None:
    assert result == {
        "accepted": True,
        "kind": kind,
        "body_stored": body_stored,
    }
    assert type(result["kind"]) is str
    assert type(result["body_stored"]) is bool
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert result["kind"] != "runtime_message"
    assert "stored" not in result
    assert "readable" not in result
    assert "message_kind" not in result
    assert "auth_valid" not in result
    assert "stores_readable_body" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "message-secret" not in rendered
    assert "message-unstored" not in rendered
    assert "message-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "message-secret" not in dumped
    assert "message-unstored" not in dumped
    assert "message-subclass-print" not in dumped
    assert "kind_missing" not in dumped
    assert "kind_unknown" not in dumped
    assert "dishonest_claim" not in dumped
    assert "auth_required" not in dumped
    assert "room_not_persisted" not in dumped
    assert "body_persisted" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "auth_valid" not in dumped
    assert "stores_readable_body" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "kind_missing", kind="")
    _refuses(conn, "kind_missing", kind=_Text(""))
    _refuses(conn, "kind_missing", kind=None)
    _refuses(conn, "kind_missing", kind=0)
    _refuses(conn, "kind_missing", kind=True)
    _refuses(conn, "kind_missing", kind=b"room")
    _refuses(
        conn,
        "kind_missing",
        kind="",
        stores_readable_body=_Bit(1),
        auth_valid=_Bit(0),
    )
    _refuses(
        conn,
        "dishonest_claim",
        kind="plugin",
        stores_readable_body=_Bit(1),
        auth_valid=_Bit(0),
    )
    _refuses(
        conn,
        "dishonest_claim",
        kind="plugin",
        stores_readable_body=False,
        auth_valid=_Bit(0),
    )
    _refuses(
        conn,
        "dishonest_claim",
        kind="room",
        stores_readable_body=1,
        auth_valid=True,
    )
    _refuses(
        conn,
        "dishonest_claim",
        kind="room",
        stores_readable_body=True,
        auth_valid=0,
    )
    _refuses(
        conn,
        "kind_unknown",
        kind="plugin",
        stores_readable_body=False,
        auth_valid=False,
    )
    _refuses(
        conn,
        "kind_unknown",
        kind=_Text("plugin"),
        stores_readable_body=False,
        auth_valid=True,
    )
    _refuses(
        conn,
        "kind_unknown",
        kind="stream",
        stores_readable_body=True,
        auth_valid=True,
    )
    _refuses(
        conn,
        "kind_unknown",
        kind="Room",
        stores_readable_body=True,
        auth_valid=True,
    )
    _refuses(
        conn,
        "auth_required",
        kind="room",
        stores_readable_body=False,
        auth_valid=False,
    )
    _refuses(
        conn,
        "auth_required",
        kind="direct",
        stores_readable_body=True,
        auth_valid=False,
    )
    _refuses(
        conn,
        "room_not_persisted",
        kind="room",
        stores_readable_body=False,
        auth_valid=True,
    )
    _refuses(
        conn,
        "body_persisted",
        kind="direct",
        stores_readable_body=True,
        auth_valid=True,
    )
    _refuses(
        conn,
        "history_rewrite",
        kind=_Text("room"),
        stores_readable_body=True,
        auth_valid=True,
    )
    _refuses(
        conn,
        "history_rewrite",
        kind=_Text("direct"),
        stores_readable_body=False,
        auth_valid=True,
    )


def test_a_room_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [ROOM]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROOM]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_message)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_message"]


def test_room_and_direct_are_two_rows() -> None:
    conn = _private()
    room = _store(conn)
    direct = _store_direct(conn)
    _claim(room)
    _claim(direct, "direct", body_stored=False)
    assert _rows(conn) == [DIRECT, ROOM]
    before = _dump(conn)
    changes = conn.total_changes
    again_room = _store(conn)
    again_direct = _store_direct(conn)
    _claim(again_room)
    _claim(again_direct, "direct", body_stored=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DIRECT, ROOM]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_plain_room_kind_is_the_room_row() -> None:
    original = live.check_runtime_message
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "room"
        return result

    live.check_runtime_message = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_message = original
    _claim(created)
    _claim(again)
    assert _rows(conn) == [ROOM]


def test_a_plain_direct_kind_is_the_direct_row() -> None:
    original = live.check_runtime_message
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "direct"
        result["body_stored"] = False
        return result

    live.check_runtime_message = named
    try:
        created = _store_direct(conn)
        again = _store_direct(conn)
    finally:
        live.check_runtime_message = original
    _claim(created, "direct", body_stored=False)
    _claim(again, "direct", body_stored=False)
    assert _rows(conn) == [DIRECT]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_message

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_message = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_message = original
    assert _tables(conn) == []


def test_a_returned_kind_of_runtime_message_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "runtime_message"

    _swap(conn, named)


def test_another_word_on_the_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "runtime_login"

    _swap(conn, named)


def test_a_kind_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = 1

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("runtime_login")

    _swap(conn, named)


def test_a_kind_subclass_of_room_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("room")

    _swap(conn, named)


def test_a_missing_kind_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("kind")

    _swap(conn, missing)


def test_an_empty_kind_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["kind"] = ""

    _swap(conn, empty)


def test_a_missing_body_stored_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("body_stored")

    _swap(conn, missing)


def test_a_body_stored_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["body_stored"] = 1

    _swap(conn, noisy)


def test_a_room_body_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def flipped(result: dict[str, object]) -> None:
        result["body_stored"] = False

    _swap(conn, flipped)


def test_a_direct_body_that_is_true_is_history_rewrite() -> None:
    original = live.check_runtime_message
    conn = _private()

    def flipped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["body_stored"] = True
        return result

    live.check_runtime_message = flipped
    try:
        try:
            _store_direct(conn)
        except message.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_runtime_message = original
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "stored" not in created
    assert _rows(conn) == [ROOM]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_message)")
    ]
    assert "stored" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_runtime_message
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_runtime_message = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_message = original
    assert created["stored"] is False
    assert created["kind"] == "room"
    assert _rows(conn) == [ROOM]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_message
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_message = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_message = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_message
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_message = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_message = original
    assert created["stored"] == 0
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


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("accepted")

    _swap(conn, missing)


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


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = "message-secret"

    _swap(conn, named)


def test_a_sol_hold_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, named)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, named)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, named)


def test_an_internal_economy_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["internal_economy"] = True

    _swap(conn, named)


def test_plugin_object_semantics_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_object_semantics"] = True

    _swap(conn, named)


def test_a_fee_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = True

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = _Text("message-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_message
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "balance",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "internal_economy",
            "plugin_object_semantics",
            "fee",
        ):
            result[name] = False
        return result

    live.check_runtime_message = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_message = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["kind"] == "room"
    assert _rows(conn) == [ROOM]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped


def test_auth_and_the_input_body_bit_stay_off_the_row() -> None:
    original = live.check_runtime_message
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["auth_valid"] = True
        result["stores_readable_body"] = True
        result["secret"] = "message-secret"
        result["note"] = "message-unstored"
        return result

    live.check_runtime_message = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_message = original
    assert created["kind"] == "room"
    assert created["auth_valid"] is True
    assert created["stores_readable_body"] is True
    assert created["secret"] == "message-secret"
    assert _rows(conn) == [ROOM]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "room" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_message (
            kind, message_kind, body_stored, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_kind_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROOM)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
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


def test_a_planted_body_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_message", "room", 0, 1, 1))


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_message", "room", 1, 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_message", "room", 1, 1, 0))


def test_a_changed_kind_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_message
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_message"
        return result

    live.check_runtime_message = named
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_message = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROOM]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_message SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_message")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROOM]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_message(  # type: ignore[call-arg]
            conn,
            **_fields(body="message-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_message(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_message(  # type: ignore[misc]
            conn,
            "room",
            True,
            True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_message(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
