"""A runtime artifact claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_artifact as live  # noqa: E402
import sprawl_runtime_artifact as runtime_artifact  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


class _Bit(int):
    pass


COLUMNS = [
    "kind",
    "action",
    "accepted",
    "readable",
]

SHARE = ("runtime_artifact", "share", 1, 1)
INSPECT = ("runtime_artifact", "inspect", 1, 1)
ACQUIRE = ("runtime_artifact", "acquire_lock", 1, 1)
RELEASE = ("runtime_artifact", "release_lock", 1, 1)
TIMEOUT = ("runtime_artifact", "release_timeout", 1, 1)
WRITE = ("runtime_artifact", "write", 1, 1)

SIX = [ACQUIRE, INSPECT, RELEASE, TIMEOUT, SHARE, WRITE]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-artifact-")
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
        "action": "share",
        "lock_held": False,
        "presence_implies_write": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_artifact(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, action, accepted, readable
            FROM live_runtime_artifact
            ORDER BY action
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except runtime_artifact.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], action: str = "share") -> None:
    assert result == {
        "accepted": True,
        "action": action,
        "stored": False,
    }
    assert type(result["action"]) is str
    assert type(result["stored"]) is bool
    assert result["stored"] is False
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert result["action"] != "runtime_artifact"
    assert "kind" not in result
    assert "readable" not in result
    assert "lock_held" not in result
    assert "presence_implies_write" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "artifact-secret" not in rendered
    assert "artifact-unstored" not in rendered
    assert "artifact-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "artifact-secret" not in dumped
    assert "artifact-unstored" not in dumped
    assert "artifact-subclass-print" not in dumped
    assert "action_missing" not in dumped
    assert "action_unknown" not in dumped
    assert "dishonest_claim" not in dumped
    assert "presence_not_write" not in dumped
    assert "single_writer" not in dumped
    assert "lock_held" not in dumped
    assert "presence_implies_write" not in dumped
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


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "action_missing", action="")
    _refuses(conn, "action_missing", action=_Text(""))
    _refuses(conn, "action_missing", action=None)
    _refuses(conn, "action_missing", action=0)
    _refuses(conn, "action_missing", action=True)
    _refuses(conn, "action_missing", action=b"share")
    _refuses(
        conn,
        "action_missing",
        action="",
        lock_held=_Bit(1),
        presence_implies_write=_Bit(1),
    )
    _refuses(
        conn,
        "dishonest_claim",
        action="plugin",
        lock_held=_Bit(1),
        presence_implies_write=_Bit(1),
    )
    _refuses(
        conn,
        "dishonest_claim",
        action="plugin",
        lock_held=False,
        presence_implies_write=_Bit(1),
    )
    _refuses(
        conn,
        "dishonest_claim",
        action="share",
        lock_held=_Bit(0),
        presence_implies_write=False,
    )
    _refuses(
        conn,
        "dishonest_claim",
        action="write",
        lock_held=True,
        presence_implies_write=_Bit(0),
    )
    _refuses(
        conn,
        "action_unknown",
        action="plugin",
        lock_held=False,
        presence_implies_write=True,
    )
    _refuses(
        conn,
        "action_unknown",
        action=_Text("plugin"),
        lock_held=False,
        presence_implies_write=False,
    )
    _refuses(conn, "action_unknown", action="Write")
    _refuses(conn, "action_unknown", action="share ")
    _refuses(conn, "action_unknown", action=" ")
    _refuses(
        conn,
        "presence_not_write",
        action="write",
        lock_held=False,
        presence_implies_write=True,
    )
    _refuses(
        conn,
        "presence_not_write",
        action="share",
        lock_held=True,
        presence_implies_write=True,
    )
    _refuses(
        conn,
        "single_writer",
        action="write",
        lock_held=False,
        presence_implies_write=False,
    )


def test_an_action_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [SHARE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, lock_held=True)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [SHARE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_artifact)")
    ]
    assert columns == COLUMNS
    assert "stored" not in columns
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_artifact"]


def test_six_actions_are_six_rows() -> None:
    conn = _private()
    created = _store(conn, action="share", lock_held=False)
    _claim(created, "share")
    inspected = _store(conn, action="inspect", lock_held=True)
    _claim(inspected, "inspect")
    acquired = _store(conn, action="acquire_lock", lock_held=False)
    _claim(acquired, "acquire_lock")
    released = _store(conn, action="release_lock", lock_held=True)
    _claim(released, "release_lock")
    timed = _store(conn, action="release_timeout", lock_held=False)
    _claim(timed, "release_timeout")
    written = _store(conn, action="write", lock_held=True)
    _claim(written, "write")
    assert _rows(conn) == SIX
    before = _dump(conn)
    changes = conn.total_changes
    again_share = _store(conn, action="share", lock_held=True)
    again_inspect = _store(conn, action="inspect", lock_held=False)
    again_write = _store(conn, action="write", lock_held=True)
    _claim(again_share, "share")
    _claim(again_inspect, "inspect")
    _claim(again_write, "write")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == SIX
    _stays_off(before)


def test_write_without_the_lock_is_not_a_row() -> None:
    conn = _private()
    _refuses(
        conn,
        "single_writer",
        action="write",
        lock_held=False,
    )
    assert _tables(conn) == []
    created = _store(conn, action="write", lock_held=True)
    _claim(created, "write")
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "single_writer",
        action="write",
        lock_held=False,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [WRITE]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_string_subclass_of_an_accepted_action_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", action=_Text("share"))
    assert _tables(conn) == []


def test_each_accepted_subclass_is_history_rewrite() -> None:
    conn = _private()
    for action in (
        "share",
        "inspect",
        "acquire_lock",
        "release_lock",
        "release_timeout",
        "write",
    ):
        lock_held = action == "write"
        _refuses(
            conn,
            "history_rewrite",
            action=_Text(action),
            lock_held=lock_held,
        )
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_artifact_writes_nothing() -> None:
    original = live.check_runtime_artifact
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_artifact = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_artifact = original
    assert created["kind"] == "runtime_login"
    assert created["action"] == "share"
    assert created["stored"] is False
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_artifact
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 7
        return result

    live.check_runtime_artifact = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_artifact = original
    assert created["kind"] == 7
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [SHARE]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_artifact
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_artifact"
        return result

    live.check_runtime_artifact = named
    try:
        created = _store(conn)
        again = _store(conn, lock_held=True)
    finally:
        live.check_runtime_artifact = original
    assert created["kind"] == "runtime_artifact"
    assert type(created["kind"]) is str
    assert created["action"] == "share"
    assert created["stored"] is False
    assert again["action"] == "share"
    assert _rows(conn) == [SHARE]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_artifact

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_artifact = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_artifact = original
    assert _tables(conn) == []


def test_a_kind_subclass_of_runtime_artifact_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_artifact")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_artifact
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_artifact = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_artifact = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_runtime_artifact
    conn = _private()

    def dropped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_runtime_artifact = dropped
    try:
        created = _store(conn)
    finally:
        live.check_runtime_artifact = original
    assert "stored" not in created
    assert created["action"] == "share"
    assert _rows(conn) == [SHARE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_artifact)")
    ]
    assert "stored" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert created["stored"] is False
    assert type(created["stored"]) is bool
    assert created["action"] == "share"
    assert _rows(conn) == [SHARE]
    assert "stored" not in _dump(conn)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_artifact
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_artifact = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_artifact = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_artifact
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_artifact = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_artifact = original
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


def test_a_missing_action_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("action", None)

    _swap(conn, missing)


def test_an_empty_action_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["action"] = ""

    _swap(conn, empty)


def test_an_action_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["action"] = 1

    _swap(conn, other)


def test_a_returned_action_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["action"] = _Text("share")

    _swap(conn, named)


def test_a_returned_action_outside_the_six_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["action"] = "plugin"

    _swap(conn, other)


def test_a_returned_action_of_runtime_artifact_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["action"] = "runtime_artifact"

    _swap(conn, other)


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
        result["balance"] = "artifact-secret"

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
        result["balance"] = _Text("artifact-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_artifact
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

    live.check_runtime_artifact = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_artifact = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["action"] == "share"
    assert created["stored"] is False
    assert _rows(conn) == [SHARE]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped


def test_input_bits_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_artifact
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["lock_held"] = False
        result["presence_implies_write"] = False
        return result

    live.check_runtime_artifact = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_artifact = original
    assert created["lock_held"] is False
    assert created["presence_implies_write"] is False
    assert created["action"] == "share"
    assert created["stored"] is False
    assert _rows(conn) == [SHARE]
    dumped = _dump(conn)
    assert "lock_held" not in dumped
    assert "presence_implies_write" not in dumped


def test_extra_fields_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_artifact
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "artifact-secret"
        result["note"] = "artifact-unstored"
        return result

    live.check_runtime_artifact = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_artifact = original
    assert created["action"] == "share"
    assert created["secret"] == "artifact-secret"
    assert _rows(conn) == [SHARE]
    dumped = _dump(conn)
    assert "artifact-secret" not in dumped
    assert "artifact-unstored" not in dumped
    assert "share" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_artifact (
            kind, action, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_action_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, SHARE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, lock_held=True)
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


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_artifact", "share", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_artifact", "share", 1, 0))


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_artifact
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "artifact-secret"
        return result

    live.check_runtime_artifact = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_artifact = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [SHARE]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_artifact SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_artifact")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [SHARE]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_artifact(  # type: ignore[call-arg]
            conn,
            **_fields(body="artifact-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_artifact(  # type: ignore[call-arg]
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
        live.store_runtime_artifact(  # type: ignore[misc]
            conn,
            "share",
            False,
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_artifact(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
