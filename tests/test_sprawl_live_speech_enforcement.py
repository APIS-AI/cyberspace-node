"""A speech enforcement is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_speech_enforcement as live  # noqa: E402
import sprawl_speech_enforcement as enforcement  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "conduct",
    "accepted",
    "readable",
]

CONDUCTS = (
    "true_threat",
    "unlawful_incitement",
    "fraud",
    "coercion",
    "impersonation",
    "trust_surface_abuse",
    "infrastructure_attack",
    "illegal_trafficking",
    "other_unlawful",
)

THREAT = (
    "speech_enforcement",
    "true_threat",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-speech-enforcement-")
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
        "conduct": "true_threat",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_speech_enforcement(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, conduct, accepted, readable
            FROM live_speech_enforcement
            ORDER BY conduct
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except enforcement.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], conduct: str = "true_threat") -> None:
    assert result == {
        "accepted": True,
        "conduct": conduct,
    }
    assert type(result["conduct"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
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
    assert "mere_offense" not in result
    assert "culture_police" not in result
    rendered = repr(result)
    assert "enforcement-secret" not in rendered
    assert "enforcement-unstored" not in rendered
    assert "enforcement-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "enforcement-secret" not in dumped
    assert "enforcement-unstored" not in dumped
    assert "enforcement-subclass-print" not in dumped
    assert "conduct_missing" not in dumped
    assert "not_enforcement" not in dumped
    assert "conduct_unknown" not in dumped
    assert "mere_offense" not in dumped
    assert "culture_police" not in dumped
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
    _refuses(conn, "conduct_missing", conduct="")
    _refuses(conn, "conduct_missing", conduct=None)
    _refuses(conn, "conduct_missing", conduct=0)
    _refuses(conn, "conduct_missing", conduct=True)
    _refuses(conn, "conduct_missing", conduct=False)
    _refuses(conn, "conduct_missing", conduct=b"true_threat")
    _refuses(conn, "conduct_missing", conduct=_Text(""))
    _refuses(conn, "conduct_missing", conduct=_Text(" "))
    _refuses(conn, "conduct_missing", conduct=_Text("true_threat"))
    _refuses(conn, "conduct_missing", conduct=_Text("mere_offense"))
    _refuses(conn, "conduct_missing", conduct=_Text("culture_police"))
    for conduct in CONDUCTS:
        _refuses(conn, "conduct_missing", conduct=_Text(conduct))
    _refuses(conn, "not_enforcement", conduct="mere_offense")
    _refuses(conn, "not_enforcement", conduct="culture_police")
    _refuses(conn, "conduct_unknown", conduct=" ")
    _refuses(conn, "conduct_unknown", conduct="TRUE_THREAT")
    _refuses(conn, "conduct_unknown", conduct="true_threat ")
    _refuses(conn, "conduct_unknown", conduct="True_threat")
    _refuses(conn, "conduct_unknown", conduct="MERE_OFFENSE")
    _refuses(conn, "conduct_unknown", conduct="mere_offense ")
    _refuses(conn, "conduct_unknown", conduct="culture_police ")
    _refuses(conn, "conduct_unknown", conduct="CULTURE_POLICE")
    _refuses(conn, "conduct_unknown", conduct="enforcement-secret")
    _refuses(conn, "conduct_unknown", conduct="offense")


def test_an_enforcement_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [THREAT]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [THREAT]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_speech_enforcement)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_speech_enforcement"]


def test_each_conduct_is_another_row() -> None:
    conn = _private()
    seen = []
    for conduct in CONDUCTS:
        created = _store(conn, conduct=conduct)
        _claim(created, conduct)
        seen.append(("speech_enforcement", conduct, 1, 1))
        again = _store(conn, conduct=conduct)
        _claim(again, conduct)
    assert _rows(conn) == sorted(seen)
    before = _dump(conn)
    changes = conn.total_changes
    for conduct in CONDUCTS:
        _store(conn, conduct=conduct)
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
    original = live.check_speech_enforcement
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_speech_enforcement = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_enforcement = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_speech_enforcement_writes_nothing() -> None:
    original = live.check_speech_enforcement
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "speech_ideology"
        return result

    live.check_speech_enforcement = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_enforcement = original
    assert created["kind"] == "speech_ideology"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [THREAT]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_speech_enforcement
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_speech_enforcement = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_enforcement = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [THREAT]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_speech_enforcement
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_speech_enforcement = clear
    try:
        created = _store(conn)
    finally:
        live.check_speech_enforcement = original
    assert created["stored"] is False
    assert created["conduct"] == "true_threat"
    assert created["accepted"] is True
    assert _rows(conn) == [THREAT]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_enforcement
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_speech_enforcement = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_enforcement = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_speech_enforcement
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_speech_enforcement = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_enforcement = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [THREAT]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_enforcement
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_speech_enforcement = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_enforcement = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_speech_enforcement

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_speech_enforcement = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_enforcement = original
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
        result["kind"] = _KindName("speech_enforcement")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_enforcement_writes_nothing() -> None:
    original = live.check_speech_enforcement
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("speech_ideology")
        return result

    live.check_speech_enforcement = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_enforcement = original
    assert created["kind"] == "speech_ideology"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_conduct_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("conduct", None)

    _swap(conn, dropped)


def test_an_empty_conduct_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["conduct"] = ""

    _swap(conn, empty)


def test_a_conduct_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["conduct"] = 1

    _swap(conn, number)


def test_a_returned_conduct_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["conduct"] = _Text("true_threat")

    _swap(conn, named)


def test_a_conduct_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["conduct"] = "enforcement-secret"

    _swap(conn, other)


def test_a_returned_mere_offense_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["conduct"] = "mere_offense"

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


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("enforcement-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_speech_enforcement
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_enforcement = marked
    try:
        created = _store(conn)
    finally:
        live.check_speech_enforcement = original
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["conduct"] == "true_threat"
    assert created["accepted"] is True
    assert _rows(conn) == [THREAT]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "fee" not in dumped
    assert "enforcement-secret" not in dumped
    assert "mere_offense" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_speech_enforcement (
            kind, conduct, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_conduct_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, THREAT)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_speech_enforcement(conn, **_fields())
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [THREAT]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "speech_enforcement",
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
        "speech_enforcement",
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
    original = live.check_speech_enforcement
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "enforcement-secret"
        result["note"] = "enforcement-unstored"
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_enforcement = leaked
    try:
        created = _store(conn, conduct="fraud")
        other = _store(conn, conduct="coercion")
    finally:
        live.check_speech_enforcement = original
    assert created["conduct"] == "fraud"
    assert created["accepted"] is True
    assert other["conduct"] == "coercion"
    assert _rows(conn) == [
        ("speech_enforcement", "coercion", 1, 1),
        ("speech_enforcement", "fraud", 1, 1),
    ]
    dumped = _dump(conn)
    assert "enforcement-secret" not in dumped
    assert "enforcement-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "fee" not in dumped
    assert "mere_offense" not in dumped
    assert "speech_enforcement" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_speech_enforcement
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "enforcement-secret"
        return result

    live.check_speech_enforcement = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_enforcement = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [THREAT]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_speech_enforcement SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_speech_enforcement")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [THREAT]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_speech_enforcement(  # type: ignore[call-arg]
            conn,
            **_fields(body="enforcement-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_speech_enforcement(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_speech_enforcement(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_speech_enforcement(  # type: ignore[call-arg]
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
        live.store_speech_enforcement(  # type: ignore[misc]
            conn,
            "true_threat",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_enforcement(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
