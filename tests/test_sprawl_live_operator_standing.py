"""An operator standing is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_operator_standing as live  # noqa: E402
import sprawl_operator_standing as standing  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "scope",
    "accepted",
    "standing",
    "readable",
]

SCOPES = (
    "canonical",
    "private_node",
    "private_fork",
    "noncanonical_client",
)

UNCONTROLLED = (
    "private_node",
    "private_fork",
    "noncanonical_client",
)

CANONICAL = (
    "operator_standing",
    "canonical",
    1,
    "conditional",
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-operator-standing-")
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


def _subject(scope: str) -> bool:
    return scope == "canonical"


def _standing_name(scope: str) -> str:
    if scope == "canonical":
        return "conditional"
    return "uncontrolled"


def _fields(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "scope": "canonical",
        "subject_to_terms": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_operator_standing(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, scope, accepted, standing, readable
            FROM live_operator_standing
            ORDER BY scope
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except standing.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    scope: str = "canonical",
    name: str = "conditional",
) -> None:
    assert result == {
        "accepted": True,
        "scope": scope,
        "standing": name,
    }
    assert type(result["scope"]) is str
    assert type(result["standing"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "subject_to_terms" not in result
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
    assert "standing-secret" not in rendered
    assert "standing-unstored" not in rendered
    assert "standing-subclass-print" not in rendered


def _row(scope: str) -> tuple[object, ...]:
    return (
        "operator_standing",
        scope,
        1,
        _standing_name(scope),
        1,
    )


def _stays_off(dumped: str) -> None:
    assert "standing-secret" not in dumped
    assert "standing-unstored" not in dumped
    assert "standing-subclass-print" not in dumped
    assert "scope_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "standing_mismatch" not in dumped
    assert "scope_unknown" not in dumped
    assert "subject_to_terms" not in dumped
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
    _refuses(conn, "scope_missing", scope="")
    _refuses(conn, "scope_missing", scope="", subject_to_terms=None)
    _refuses(conn, "scope_missing", scope="", subject_to_terms=False)
    _refuses(conn, "scope_missing", scope="", subject_to_terms=1)
    _refuses(conn, "scope_missing", scope=None)
    _refuses(conn, "scope_missing", scope=0)
    _refuses(conn, "scope_missing", scope=True)
    _refuses(conn, "scope_missing", scope=b"canonical")
    _refuses(conn, "scope_missing", scope=_Text(""))
    _refuses(conn, "scope_missing", scope=_Text(" "))
    _refuses(conn, "scope_missing", scope=_Text("canonical"))
    _refuses(conn, "scope_missing", scope=_Text("private_node"))
    for scope in SCOPES:
        _refuses(conn, "scope_missing", scope=_Text(scope))
    _refuses(conn, "dishonest_claim", subject_to_terms=None)
    _refuses(conn, "dishonest_claim", subject_to_terms=1)
    _refuses(conn, "dishonest_claim", subject_to_terms=0)
    _refuses(conn, "dishonest_claim", subject_to_terms="true")
    _refuses(conn, "dishonest_claim", subject_to_terms="True")
    _refuses(conn, "dishonest_claim", subject_to_terms=b"1")
    _refuses(conn, "dishonest_claim", subject_to_terms=_Text("True"))
    _refuses(conn, "dishonest_claim", scope=" ", subject_to_terms=None)
    _refuses(conn, "dishonest_claim", scope="relay", subject_to_terms=None)
    _refuses(conn, "standing_mismatch", subject_to_terms=False)
    for scope in UNCONTROLLED:
        _refuses(conn, "standing_mismatch", scope=scope, subject_to_terms=True)
        _refuses(conn, "dishonest_claim", scope=scope, subject_to_terms=1)
    _refuses(conn, "scope_unknown", scope=" ")
    _refuses(conn, "scope_unknown", scope=" ", subject_to_terms=False)
    _refuses(conn, "scope_unknown", scope="CANONICAL")
    _refuses(conn, "scope_unknown", scope="canonical ")
    _refuses(
        conn,
        "scope_unknown",
        scope="Private_node",
        subject_to_terms=True,
    )
    _refuses(conn, "scope_unknown", scope="relay", subject_to_terms=False)
    _refuses(conn, "scope_unknown", scope="relay", subject_to_terms=True)
    _refuses(conn, "scope_unknown", scope="standing-secret")


def test_a_standing_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [CANONICAL]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    mismatched = None
    try:
        _store(conn, subject_to_terms=False)
    except standing.ObservationError as exc:
        mismatched = exc.code
    assert mismatched == "standing_mismatch"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CANONICAL]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_operator_standing)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_operator_standing"]


def test_each_scope_is_another_row() -> None:
    conn = _private()
    seen = []
    for scope in SCOPES:
        created = _store(
            conn,
            scope=scope,
            subject_to_terms=_subject(scope),
        )
        _claim(created, scope, _standing_name(scope))
        seen.append(_row(scope))
    assert _rows(conn) == sorted(seen)
    before = _dump(conn)
    changes = conn.total_changes
    for scope in SCOPES:
        _store(conn, scope=scope, subject_to_terms=_subject(scope))
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert len(_rows(conn)) == 4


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
    assert _rows(conn) == [CANONICAL]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_operator_standing
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_operator_standing = other
    try:
        created = _store(conn)
    finally:
        live.check_operator_standing = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_operator_standing_writes_nothing() -> None:
    original = live.check_operator_standing
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "badge_operator"
        return result

    live.check_operator_standing = other
    try:
        created = _store(conn)
    finally:
        live.check_operator_standing = original
    assert created["kind"] == "badge_operator"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [CANONICAL]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_operator_standing
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_operator_standing = missing
    try:
        created = _store(conn)
    finally:
        live.check_operator_standing = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [CANONICAL]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_operator_standing
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_operator_standing = clear
    try:
        created = _store(conn)
    finally:
        live.check_operator_standing = original
    assert created["stored"] is False
    assert created["scope"] == "canonical"
    assert created["standing"] == "conditional"
    assert created["accepted"] is True
    assert _rows(conn) == [CANONICAL]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_operator_standing
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_operator_standing = noisy
    try:
        created = _store(conn)
    finally:
        live.check_operator_standing = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_operator_standing
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_operator_standing = missing
    try:
        created = _store(conn)
    finally:
        live.check_operator_standing = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [CANONICAL]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_operator_standing
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_operator_standing = noisy
    try:
        created = _store(conn)
    finally:
        live.check_operator_standing = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_operator_standing

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_operator_standing = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_operator_standing = original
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
        result["kind"] = _KindName("operator_standing")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_standing_writes_nothing() -> None:
    original = live.check_operator_standing
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("badge_operator")
        return result

    live.check_operator_standing = other
    try:
        created = _store(conn)
    finally:
        live.check_operator_standing = original
    assert created["kind"] == "badge_operator"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_scope_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("scope", None)

    _swap(conn, dropped)


def test_an_empty_scope_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["scope"] = ""

    _swap(conn, empty)


def test_a_scope_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["scope"] = 1

    _swap(conn, number)


def test_a_returned_scope_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["scope"] = _Text("canonical")

    _swap(conn, named)


def test_a_scope_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["scope"] = "relay"

    _swap(conn, other)


def test_a_missing_standing_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("standing", None)

    _swap(conn, dropped)


def test_an_empty_standing_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["standing"] = ""

    _swap(conn, empty)


def test_a_standing_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["standing"] = 1

    _swap(conn, number)


def test_a_returned_standing_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["standing"] = _Text("conditional")

    _swap(conn, named)


def test_a_standing_that_does_not_match_the_scope_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["standing"] = "uncontrolled"

    _swap(conn, other)
    other_conn = _private()

    def conditional(result: dict[str, object]) -> None:
        result["standing"] = "conditional"

    original = live.check_operator_standing

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        conditional(result)
        return result

    live.check_operator_standing = wrapped
    try:
        _refuses(
            other_conn,
            "history_rewrite",
            scope="private_node",
            subject_to_terms=False,
        )
    finally:
        live.check_operator_standing = original
    assert _tables(other_conn) == []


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
        "subject_to_terms",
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


def test_a_subject_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["subject_to_terms"] = "standing-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("standing-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_operator_standing
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_to_terms"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_operator_standing = marked
    try:
        created = _store(conn)
    finally:
        live.check_operator_standing = original
    assert created["subject_to_terms"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["scope"] == "canonical"
    assert created["standing"] == "conditional"
    assert created["accepted"] is True
    assert _rows(conn) == [CANONICAL]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "subject_to_terms" not in dumped
    assert "fee" not in dumped
    assert "standing-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_operator_standing (
            kind, scope, accepted, standing, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_scope_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, CANONICAL)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CANONICAL]
    _stays_off(before)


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
    _planted_differs(
        conn,
        (
            "operator_standing",
            "canonical",
            0,
            "conditional",
            1,
        ),
    )


def test_a_planted_standing_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "operator_standing",
            "canonical",
            1,
            "uncontrolled",
            1,
        ),
    )


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "operator_standing",
            "canonical",
            1,
            "conditional",
            0,
        ),
    )


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_operator_standing
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "standing-secret"
        result["note"] = "standing-unstored"
        result["subject_to_terms"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_operator_standing = leaked
    try:
        created = _store(conn, scope="private_node", subject_to_terms=False)
        other = _store(conn, scope="private_fork", subject_to_terms=False)
    finally:
        live.check_operator_standing = original
    assert created["scope"] == "private_node"
    assert created["standing"] == "uncontrolled"
    assert created["accepted"] is True
    assert other["scope"] == "private_fork"
    assert _rows(conn) == [
        _row("private_fork"),
        _row("private_node"),
    ]
    dumped = _dump(conn)
    assert "standing-secret" not in dumped
    assert "standing-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "subject_to_terms" not in dumped
    assert "fee" not in dumped
    assert "operator_standing" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_operator_standing
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "standing-secret"
        return result

    live.check_operator_standing = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_operator_standing = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CANONICAL]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_operator_standing SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_operator_standing")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CANONICAL]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_operator_standing(  # type: ignore[call-arg]
            conn,
            **_fields(body="standing-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_operator_standing(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_operator_standing(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_operator_standing(  # type: ignore[call-arg]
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
        live.store_operator_standing(  # type: ignore[misc]
            conn,
            "canonical",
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
        live.store_operator_standing(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []


def test_a_missing_subject_is_type_error() -> None:
    conn = _private()
    try:
        live.store_operator_standing(  # type: ignore[call-arg]
            conn,
            scope="canonical",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("subject_to_terms")
    assert _tables(conn) == []


def test_a_missing_scope_argument_is_type_error() -> None:
    conn = _private()
    try:
        live.store_operator_standing(  # type: ignore[call-arg]
            conn,
            subject_to_terms=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("scope")
    assert _tables(conn) == []
