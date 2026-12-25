"""A speech position is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_speech_position as live  # noqa: E402
import sprawl_speech_position as position  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "utterance",
    "accepted",
    "readable",
]

UTTERANCES = (
    "offensive",
    "hateful",
    "blasphemous",
    "politically_extreme",
    "socially_repugnant",
    "disliked",
)

OFFENSIVE = (
    "speech_position",
    "offensive",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-speech-position-")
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
        "utterance": "offensive",
        "category": "none",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_speech_position(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, utterance, accepted, readable
            FROM live_speech_position
            ORDER BY utterance
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except position.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], utterance: str = "offensive") -> None:
    assert result == {
        "accepted": True,
        "utterance": utterance,
    }
    assert type(result["utterance"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "category" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "position-secret" not in rendered
    assert "position-unstored" not in rendered
    assert "position-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "position-secret" not in dumped
    assert "position-unstored" not in dumped
    assert "position-subclass-print" not in dumped
    assert "utterance_missing" not in dumped
    assert "category_missing" not in dumped
    assert "utterance_unknown" not in dumped
    assert "category_refused" not in dumped
    assert "category_unknown" not in dumped
    assert "hate_speech" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "category" not in dumped
    assert "fee" not in dumped
    assert "none" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "utterance_missing", utterance="")
    _refuses(conn, "utterance_missing", utterance="", category="hate_speech")
    _refuses(conn, "utterance_missing", utterance="", category="")
    _refuses(conn, "utterance_missing", utterance="", category="none")
    _refuses(conn, "utterance_missing", utterance=None)
    _refuses(conn, "utterance_missing", utterance=0)
    _refuses(conn, "utterance_missing", utterance=True)
    _refuses(conn, "utterance_missing", utterance=b"offensive")
    _refuses(conn, "utterance_missing", utterance=_Text(""))
    _refuses(conn, "utterance_missing", utterance=_Text(" "))
    _refuses(conn, "utterance_missing", utterance=_Text("offensive"))
    for utterance in UTTERANCES:
        _refuses(conn, "utterance_missing", utterance=_Text(utterance))
    _refuses(conn, "category_missing", category="")
    _refuses(conn, "category_missing", utterance=" ", category="")
    _refuses(conn, "category_missing", utterance="position-secret", category="")
    _refuses(conn, "category_missing", category=None)
    _refuses(conn, "category_missing", category=0)
    _refuses(conn, "category_missing", category=True)
    _refuses(conn, "category_missing", category=False)
    _refuses(conn, "category_missing", category=b"none")
    _refuses(conn, "category_missing", category=_Text(""))
    _refuses(conn, "category_missing", category=_Text("none"))
    _refuses(conn, "category_missing", category=_Text("hate_speech"))
    _refuses(conn, "utterance_unknown", utterance=" ")
    _refuses(conn, "utterance_unknown", utterance=" ", category="hate_speech")
    _refuses(conn, "utterance_unknown", utterance=" ", category="NONE")
    _refuses(conn, "utterance_unknown", utterance="OFFENSIVE")
    _refuses(conn, "utterance_unknown", utterance="offensive ")
    _refuses(conn, "utterance_unknown", utterance="Offensive")
    _refuses(conn, "utterance_unknown", utterance="position-secret")
    _refuses(conn, "utterance_unknown", utterance="hate_speech")
    _refuses(conn, "category_refused", category="hate_speech")
    for utterance in UTTERANCES:
        _refuses(
            conn,
            "category_refused",
            utterance=utterance,
            category="hate_speech",
        )
    _refuses(conn, "category_unknown", category="NONE")
    _refuses(conn, "category_unknown", category=" none")
    _refuses(conn, "category_unknown", category="none ")
    _refuses(conn, "category_unknown", category="Hate_speech")
    _refuses(conn, "category_unknown", category="hate_speech ")
    _refuses(conn, "category_unknown", category=" ")
    _refuses(conn, "category_unknown", category="position-secret")


def test_a_position_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [OFFENSIVE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OFFENSIVE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_speech_position)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_speech_position"]


def test_each_utterance_is_another_row() -> None:
    conn = _private()
    seen = []
    for utterance in UTTERANCES:
        created = _store(conn, utterance=utterance)
        _claim(created, utterance)
        seen.append(("speech_position", utterance, 1, 1))
        again = _store(conn, utterance=utterance)
        _claim(again, utterance)
    assert _rows(conn) == sorted(seen)
    before = _dump(conn)
    changes = conn.total_changes
    for utterance in UTTERANCES:
        _store(conn, utterance=utterance)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OFFENSIVE]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_speech_position
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_speech_position = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_position = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_speech_position_writes_nothing() -> None:
    original = live.check_speech_position
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "speech_enforcement"
        return result

    live.check_speech_position = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_position = original
    assert created["kind"] == "speech_enforcement"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [OFFENSIVE]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_speech_position
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_speech_position = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_position = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [OFFENSIVE]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_speech_position
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_speech_position = clear
    try:
        created = _store(conn)
    finally:
        live.check_speech_position = original
    assert created["stored"] is False
    assert created["utterance"] == "offensive"
    assert created["accepted"] is True
    assert _rows(conn) == [OFFENSIVE]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_position
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_speech_position = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_position = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_speech_position
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_speech_position = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_position = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [OFFENSIVE]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_position
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_speech_position = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_position = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_speech_position

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_speech_position = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_position = original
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


def test_a_kind_that_is_a_string_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("speech_position")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_position_writes_nothing() -> None:
    original = live.check_speech_position
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("speech_enforcement")
        return result

    live.check_speech_position = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_position = original
    assert created["kind"] == "speech_enforcement"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_utterance_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("utterance", None)

    _swap(conn, dropped)


def test_an_empty_utterance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["utterance"] = ""

    _swap(conn, empty)


def test_an_utterance_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["utterance"] = 1

    _swap(conn, number)


def test_a_returned_utterance_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["utterance"] = _Text("offensive")

    _swap(conn, named)


def test_an_utterance_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["utterance"] = "position-secret"

    _swap(conn, other)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _swap(conn, dropped)


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, number)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "category",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "internal_economy",
        "plugin_object_semantics",
        "fee",
    ):

        def present(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, present)


def test_a_category_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["category"] = "position-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("position-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_speech_position
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["category"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_position = marked
    try:
        created = _store(conn)
    finally:
        live.check_speech_position = original
    assert created["category"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["utterance"] == "offensive"
    assert created["accepted"] is True
    assert _rows(conn) == [OFFENSIVE]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "category" not in dumped
    assert "fee" not in dumped
    assert "position-secret" not in dumped
    assert "none" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_speech_position (
            kind, utterance, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_utterance_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, OFFENSIVE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_speech_position(conn, **_fields())
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OFFENSIVE]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "speech_position",
        "offensive",
        0,
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "speech_position",
        "offensive",
        1,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_speech_position
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "position-secret"
        result["note"] = "position-unstored"
        result["category"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_position = leaked
    try:
        created = _store(conn, utterance="hateful")
        other = _store(conn, utterance="disliked")
    finally:
        live.check_speech_position = original
    assert created["utterance"] == "hateful"
    assert created["accepted"] is True
    assert other["utterance"] == "disliked"
    assert _rows(conn) == [
        ("speech_position", "disliked", 1, 1),
        ("speech_position", "hateful", 1, 1),
    ]
    dumped = _dump(conn)
    assert "position-secret" not in dumped
    assert "position-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "category" not in dumped
    assert "fee" not in dumped
    assert "none" not in dumped
    assert "speech_position" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_speech_position
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "position-secret"
        return result

    live.check_speech_position = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_position = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OFFENSIVE]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_speech_position SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_speech_position")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [OFFENSIVE]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_speech_position(  # type: ignore[call-arg]
            conn,
            **_fields(body="position-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_speech_position(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_speech_position(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_speech_position(  # type: ignore[call-arg]
            conn,
            **_fields(routes_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("routes_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_position(  # type: ignore[misc]
            conn,
            "offensive",
            "none",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_position(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []


def test_a_missing_category_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_position(  # type: ignore[call-arg]
            conn,
            utterance="offensive",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("category")
    assert _tables(conn) == []
