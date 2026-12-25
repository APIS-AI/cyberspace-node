"""A runtime object claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_object as live  # noqa: E402
import sprawl_runtime_object as runtime_object  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


class _Bit(int):
    pass


COLUMNS = [
    "kind",
    "subject",
    "interpreted",
    "accepted",
    "readable",
]

OBJECT = (
    "runtime_object",
    "object",
    0,
    1,
    1,
)

POSITION = (
    "runtime_object",
    "position",
    0,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-object-")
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
        "subject": "object",
        "interprets_state": False,
        "applies_physics": False,
        "renders": False,
    }
    fields.update(overrides)
    return fields


def _position(**overrides: object) -> dict[str, object]:
    fields = _fields(subject="position")
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_object(conn, **_fields(**overrides))


def _store_position(
    conn: sqlite3.Connection,
    **overrides: object,
) -> dict[str, object]:
    return live.store_runtime_object(conn, **_position(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, subject, interpreted, accepted, readable
            FROM live_runtime_object
            ORDER BY subject
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except runtime_object.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], subject: str = "object") -> None:
    assert result == {
        "accepted": True,
        "subject": subject,
        "interpreted": False,
    }
    assert type(result["subject"]) is str
    assert type(result["interpreted"]) is bool
    assert result["interpreted"] is False
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "stored" not in result
    assert "kind" not in result
    assert "readable" not in result
    assert "interprets_state" not in result
    assert "applies_physics" not in result
    assert "renders" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "object-secret" not in rendered
    assert "object-unstored" not in rendered
    assert "object-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "object-secret" not in dumped
    assert "object-unstored" not in dumped
    assert "object-subclass-print" not in dumped
    assert "subject_missing" not in dumped
    assert "subject_unknown" not in dumped
    assert "dishonest_claim" not in dumped
    assert "state_opaque" not in dumped
    assert "physics_outside" not in dumped
    assert "rendering_outside" not in dumped
    assert "interprets_state" not in dumped
    assert "applies_physics" not in dumped
    assert "renders" not in dumped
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
    _refuses(conn, "subject_missing", subject="")
    _refuses(conn, "subject_missing", subject=_Text(""))
    _refuses(conn, "subject_missing", subject=None)
    _refuses(conn, "subject_missing", subject=0)
    _refuses(conn, "subject_missing", subject=True)
    _refuses(conn, "subject_missing", subject=b"object")
    _refuses(
        conn,
        "subject_missing",
        subject="",
        interprets_state=_Bit(1),
        applies_physics=_Bit(1),
        renders=_Bit(1),
    )
    _refuses(
        conn,
        "dishonest_claim",
        subject="lamp",
        interprets_state=_Bit(1),
        applies_physics=_Bit(1),
        renders=_Bit(1),
    )
    _refuses(
        conn,
        "dishonest_claim",
        subject="lamp",
        interprets_state=False,
        applies_physics=_Bit(1),
        renders=_Bit(1),
    )
    _refuses(
        conn,
        "dishonest_claim",
        subject="object",
        interprets_state=False,
        applies_physics=False,
        renders=_Bit(0),
    )
    _refuses(
        conn,
        "dishonest_claim",
        subject="object",
        interprets_state=1,
        applies_physics=False,
        renders=False,
    )
    _refuses(
        conn,
        "subject_unknown",
        subject="lamp",
        interprets_state=False,
        applies_physics=False,
        renders=False,
    )
    _refuses(
        conn,
        "subject_unknown",
        subject=_Text("lamp"),
        interprets_state=False,
        applies_physics=False,
        renders=False,
    )
    _refuses(conn, "subject_unknown", subject="Object")
    _refuses(conn, "subject_unknown", subject="object ")
    _refuses(conn, "subject_unknown", subject=" ")
    _refuses(
        conn,
        "state_opaque",
        subject="object",
        interprets_state=True,
        applies_physics=True,
        renders=True,
    )
    _refuses(
        conn,
        "state_opaque",
        subject="position",
        interprets_state=True,
        applies_physics=False,
        renders=False,
    )
    _refuses(
        conn,
        "physics_outside",
        subject="object",
        interprets_state=False,
        applies_physics=True,
        renders=True,
    )
    _refuses(
        conn,
        "physics_outside",
        subject="position",
        interprets_state=False,
        applies_physics=True,
        renders=False,
    )
    _refuses(
        conn,
        "rendering_outside",
        subject="object",
        interprets_state=False,
        applies_physics=False,
        renders=True,
    )
    _refuses(
        conn,
        "rendering_outside",
        subject="position",
        interprets_state=False,
        applies_physics=False,
        renders=True,
    )


def test_a_subject_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [OBJECT]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OBJECT]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_object)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_object"]


def test_two_subjects_are_two_rows() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    placed = _store_position(conn)
    _claim(placed, "position")
    assert _rows(conn) == [OBJECT, POSITION]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    again_position = _store_position(conn)
    _claim(again)
    _claim(again_position, "position")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OBJECT, POSITION]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_string_subclass_of_an_accepted_subject_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", subject=_Text("object"))
    assert _tables(conn) == []


def test_each_accepted_subclass_is_history_rewrite() -> None:
    conn = _private()
    for subject in ("object", "position"):
        _refuses(conn, "history_rewrite", subject=_Text(subject))
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_object_writes_nothing() -> None:
    original = live.check_runtime_object
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_object = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_object = original
    assert created["kind"] == "runtime_login"
    assert created["subject"] == "object"
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_object
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 7
        return result

    live.check_runtime_object = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_object = original
    assert created["kind"] == 7
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [OBJECT]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_object
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_object"
        return result

    live.check_runtime_object = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_object = original
    assert created["kind"] == "runtime_object"
    assert type(created["kind"]) is str
    assert created["subject"] == "object"
    assert created["interpreted"] is False
    assert again["subject"] == "object"
    assert _rows(conn) == [OBJECT]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_object

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_object = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_object = original
    assert _tables(conn) == []


def test_a_kind_subclass_of_runtime_object_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_object")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_object
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_object = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_object = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "stored" not in created
    assert _rows(conn) == [OBJECT]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_object)")
    ]
    assert "stored" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_runtime_object
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_runtime_object = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_object = original
    assert created["stored"] is False
    assert created["subject"] == "object"
    assert _rows(conn) == [OBJECT]
    assert "stored" not in _dump(conn)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_object
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_object = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_object = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_object
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_object = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_object = original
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


def test_a_missing_subject_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("subject", None)

    _swap(conn, missing)


def test_an_empty_subject_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["subject"] = ""

    _swap(conn, empty)


def test_a_subject_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["subject"] = 1

    _swap(conn, other)


def test_a_returned_subject_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["subject"] = _Text("object")

    _swap(conn, named)


def test_a_returned_subject_outside_the_two_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["subject"] = "lamp"

    _swap(conn, other)


def test_a_missing_interpreted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("interpreted")

    _swap(conn, missing)


def test_an_interpreted_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["interpreted"] = True

    _swap(conn, marked)


def test_an_interpreted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["interpreted"] = 0

    _swap(conn, noisy)


def test_an_interpreted_bit_subclass_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["interpreted"] = _Bit(0)

    _swap(conn, noisy)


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
        result["balance"] = "object-secret"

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
        result["balance"] = _Text("object-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_object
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

    live.check_runtime_object = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_object = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["subject"] == "object"
    assert created["interpreted"] is False
    assert _rows(conn) == [OBJECT]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped


def test_input_bits_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_object
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["interprets_state"] = False
        result["applies_physics"] = False
        result["renders"] = False
        return result

    live.check_runtime_object = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_object = original
    assert created["interprets_state"] is False
    assert created["applies_physics"] is False
    assert created["renders"] is False
    assert created["subject"] == "object"
    assert _rows(conn) == [OBJECT]
    dumped = _dump(conn)
    assert "interprets_state" not in dumped
    assert "applies_physics" not in dumped
    assert "renders" not in dumped


def test_extra_fields_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_object
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "object-secret"
        result["note"] = "object-unstored"
        return result

    live.check_runtime_object = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_object = original
    assert created["subject"] == "object"
    assert created["secret"] == "object-secret"
    assert _rows(conn) == [OBJECT]
    dumped = _dump(conn)
    assert "object-secret" not in dumped
    assert "object-unstored" not in dumped
    assert "object" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_object (
            kind, subject, interpreted, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_subject_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, OBJECT)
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


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_object", "object", 0, 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_object", "object", 0, 1, 0))


def test_a_planted_interpreted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_object", "object", 1, 1, 1))


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_object
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "object-secret"
        return result

    live.check_runtime_object = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_object = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OBJECT]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_object SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_object")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [OBJECT]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_object(  # type: ignore[call-arg]
            conn,
            **_fields(body="object-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_object(  # type: ignore[call-arg]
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
        live.store_runtime_object(  # type: ignore[misc]
            conn,
            "object",
            False,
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
        live.store_runtime_object(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
