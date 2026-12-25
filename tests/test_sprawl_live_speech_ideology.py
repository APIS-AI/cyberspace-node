"""A speech ideology is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_speech_ideology as live  # noqa: E402
import sprawl_speech_ideology as ideology  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "trigger",
    "accepted",
    "readable",
]

TRIGGERS = (
    "true_threat",
    "fraud",
    "infrastructure_attack",
)

IDEOLOGY = (
    "extremist_politics",
    "hateful_rhetoric",
    "group_exists",
)

THREAT = (
    "speech_ideology",
    "true_threat",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-speech-ideology-")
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
        "trigger": "true_threat",
        "legal_ground": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_speech_ideology(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, trigger, accepted, readable
            FROM live_speech_ideology
            ORDER BY trigger
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except ideology.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], trigger: str = "true_threat") -> None:
    assert result == {
        "accepted": True,
        "trigger": trigger,
    }
    assert type(result["trigger"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "legal_ground" not in result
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
    assert "ideology-secret" not in rendered
    assert "ideology-unstored" not in rendered
    assert "ideology-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "ideology-secret" not in dumped
    assert "ideology-unstored" not in dumped
    assert "ideology-subclass-print" not in dumped
    assert "trigger_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "ideology_not_trigger" not in dumped
    assert "ground_missing" not in dumped
    assert "trigger_unknown" not in dumped
    assert "extremist_politics" not in dumped
    assert "hateful_rhetoric" not in dumped
    assert "group_exists" not in dumped
    assert "legal_ground" not in dumped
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
    assert "fee" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "trigger_missing", trigger="")
    _refuses(conn, "trigger_missing", trigger="", legal_ground=False)
    _refuses(conn, "trigger_missing", trigger="", legal_ground=None)
    _refuses(conn, "trigger_missing", trigger="", legal_ground=1)
    _refuses(conn, "trigger_missing", trigger=None)
    _refuses(conn, "trigger_missing", trigger=0)
    _refuses(conn, "trigger_missing", trigger=True)
    _refuses(conn, "trigger_missing", trigger=b"true_threat")
    _refuses(conn, "trigger_missing", trigger=_Text(""))
    _refuses(conn, "trigger_missing", trigger=_Text(" "))
    _refuses(conn, "trigger_missing", trigger=_Text("true_threat"))
    for trigger in TRIGGERS:
        _refuses(conn, "trigger_missing", trigger=_Text(trigger))
    for trigger in IDEOLOGY:
        _refuses(conn, "trigger_missing", trigger=_Text(trigger))
    _refuses(conn, "dishonest_claim", legal_ground=None)
    _refuses(conn, "dishonest_claim", legal_ground=1)
    _refuses(conn, "dishonest_claim", legal_ground=0)
    _refuses(conn, "dishonest_claim", legal_ground="true")
    _refuses(conn, "dishonest_claim", legal_ground="True")
    _refuses(conn, "dishonest_claim", legal_ground=b"1")
    _refuses(conn, "dishonest_claim", legal_ground=_Text("True"))
    _refuses(
        conn,
        "dishonest_claim",
        trigger="extremist_politics",
        legal_ground=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        trigger="extremist_politics",
        legal_ground=1,
    )
    _refuses(conn, "dishonest_claim", trigger=" ", legal_ground=None)
    _refuses(conn, "dishonest_claim", trigger="TRUE_THREAT", legal_ground=None)
    for trigger in IDEOLOGY:
        _refuses(conn, "ideology_not_trigger", trigger=trigger, legal_ground=True)
        _refuses(conn, "ideology_not_trigger", trigger=trigger, legal_ground=False)
    for trigger in TRIGGERS:
        _refuses(conn, "ground_missing", trigger=trigger, legal_ground=False)
    _refuses(conn, "trigger_unknown", trigger=" ")
    _refuses(conn, "trigger_unknown", trigger=" ", legal_ground=False)
    _refuses(conn, "trigger_unknown", trigger="TRUE_THREAT")
    _refuses(conn, "trigger_unknown", trigger="TRUE_THREAT", legal_ground=False)
    _refuses(conn, "trigger_unknown", trigger="true_threat ")
    _refuses(conn, "trigger_unknown", trigger="True_threat")
    _refuses(conn, "trigger_unknown", trigger="EXTREMIST_POLITICS")
    _refuses(conn, "trigger_unknown", trigger="extremist_politics ")
    _refuses(conn, "trigger_unknown", trigger="dislike")
    _refuses(conn, "trigger_unknown", trigger="ideology-secret")
    _refuses(conn, "trigger_unknown", trigger="mere_offense")


def test_an_ideology_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [THREAT]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = _store(conn, legal_ground=True)
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [THREAT]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_speech_ideology)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_speech_ideology"]


def test_each_trigger_is_another_row() -> None:
    conn = _private()
    seen = []
    for trigger in TRIGGERS:
        created = _store(conn, trigger=trigger)
        _claim(created, trigger)
        seen.append(("speech_ideology", trigger, 1, 1))
        again = _store(conn, trigger=trigger)
        _claim(again, trigger)
    assert _rows(conn) == sorted(seen)
    before = _dump(conn)
    changes = conn.total_changes
    for trigger in TRIGGERS:
        _store(conn, trigger=trigger)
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
    assert _rows(conn) == [THREAT]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_speech_ideology
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_speech_ideology = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_ideology = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_speech_ideology_writes_nothing() -> None:
    original = live.check_speech_ideology
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "speech_sovereignty"
        return result

    live.check_speech_ideology = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_ideology = original
    assert created["kind"] == "speech_sovereignty"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [THREAT]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_speech_ideology
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_speech_ideology = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_ideology = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [THREAT]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_speech_ideology
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_speech_ideology = clear
    try:
        created = _store(conn)
    finally:
        live.check_speech_ideology = original
    assert created["stored"] is False
    assert created["trigger"] == "true_threat"
    assert created["accepted"] is True
    assert _rows(conn) == [THREAT]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_ideology
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_speech_ideology = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_ideology = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_speech_ideology
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_speech_ideology = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_ideology = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [THREAT]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_ideology
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_speech_ideology = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_ideology = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_speech_ideology

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_speech_ideology = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_ideology = original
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
        result["kind"] = _KindName("speech_ideology")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_ideology_writes_nothing() -> None:
    original = live.check_speech_ideology
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("speech_sovereignty")
        return result

    live.check_speech_ideology = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_ideology = original
    assert created["kind"] == "speech_sovereignty"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_trigger_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("trigger", None)

    _swap(conn, dropped)


def test_an_empty_trigger_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["trigger"] = ""

    _swap(conn, empty)


def test_a_trigger_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["trigger"] = 1

    _swap(conn, number)


def test_a_returned_trigger_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["trigger"] = _Text("true_threat")

    _swap(conn, named)


def test_a_trigger_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["trigger"] = "ideology-secret"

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
        "legal_ground",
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


def test_a_legal_ground_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["legal_ground"] = "ideology-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("ideology-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_speech_ideology
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["legal_ground"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_ideology = marked
    try:
        created = _store(conn)
    finally:
        live.check_speech_ideology = original
    assert created["legal_ground"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["trigger"] == "true_threat"
    assert created["accepted"] is True
    assert _rows(conn) == [THREAT]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "legal_ground" not in dumped
    assert "fee" not in dumped
    assert "ideology-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_speech_ideology (
            kind, trigger, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_trigger_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, THREAT)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_speech_ideology(conn, **_fields())
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [THREAT]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "speech_ideology",
        "true_threat",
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
        "speech_ideology",
        "true_threat",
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
    original = live.check_speech_ideology
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "ideology-secret"
        result["note"] = "ideology-unstored"
        result["legal_ground"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_ideology = leaked
    try:
        created = _store(conn, trigger="fraud")
        other = _store(conn, trigger="infrastructure_attack")
    finally:
        live.check_speech_ideology = original
    assert created["trigger"] == "fraud"
    assert created["accepted"] is True
    assert other["trigger"] == "infrastructure_attack"
    assert _rows(conn) == [
        ("speech_ideology", "fraud", 1, 1),
        ("speech_ideology", "infrastructure_attack", 1, 1),
    ]
    dumped = _dump(conn)
    assert "ideology-secret" not in dumped
    assert "ideology-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "legal_ground" not in dumped
    assert "fee" not in dumped
    assert "speech_ideology" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_speech_ideology
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "ideology-secret"
        return result

    live.check_speech_ideology = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_ideology = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [THREAT]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_speech_ideology SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_speech_ideology")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [THREAT]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_speech_ideology(  # type: ignore[call-arg]
            conn,
            **_fields(body="ideology-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_speech_ideology(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_speech_ideology(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_speech_ideology(  # type: ignore[call-arg]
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
        live.store_speech_ideology(  # type: ignore[misc]
            conn,
            "true_threat",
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
        live.store_speech_ideology(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []


def test_a_missing_legal_ground_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_ideology(  # type: ignore[call-arg]
            conn,
            trigger="true_threat",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("legal_ground")
    assert _tables(conn) == []
