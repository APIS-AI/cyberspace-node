"""A local decoration is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_local_decoration as decoration  # noqa: E402
import sprawl_live_local_decoration as live  # noqa: E402


class _Text(str):
    pass


COLUMNS = ["kind", "scope", "accepted", "readable"]
KINDS = ("house", "title", "label", "theme")
SCOPES = ("local", "none")
PAIRS = tuple((kind, scope) for kind in KINDS for scope in SCOPES)
ROWS = tuple((kind, scope, 1, 1) for kind, scope in sorted(PAIRS))


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-local-decoration-")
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
        "kind": "house",
        "presented_as_canonical": False,
        "distinguishable": True,
        "profile_scope": "local",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_local_decoration(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, scope, accepted, readable
            FROM live_local_decoration
            ORDER BY kind, scope
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except decoration.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], kind: str, scope: str) -> None:
    assert result["accepted"] is True
    assert type(result["accepted"]) is bool
    assert result["kind"] == kind
    assert result["scope"] == scope
    assert "presented_as_canonical" not in result
    assert "distinguishable" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "fee" not in result
    rendered = repr(result)
    assert "decor-secret" not in rendered
    assert "decor-unstored" not in rendered
    assert "decor-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "decor-secret" not in dumped
    assert "decor-unstored" not in dumped
    assert "decor-subclass-print" not in dumped
    assert "presented_as_canonical" not in dumped
    assert "distinguishable" not in dumped
    assert "kind_missing" not in dumped
    assert "scope_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "kind_unknown" not in dumped
    assert "canonical_spoof" not in dumped
    assert "not_distinguishable" not in dumped
    assert "scope_spoof" not in dumped
    assert "scope_unknown" not in dumped
    assert "shield" not in dumped
    assert "star" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "fee" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "kind_missing", kind="", profile_scope="")
    _refuses(conn, "kind_missing", kind="", profile_scope="local", presented_as_canonical=1)
    _refuses(conn, "kind_missing", kind=None, profile_scope=None)
    _refuses(conn, "kind_missing", kind=0)
    _refuses(conn, "kind_missing", kind=True)
    _refuses(conn, "kind_missing", kind=b"house")
    _refuses(
        conn,
        "kind_missing",
        kind=_Text(""),
        profile_scope=_Text(""),
        presented_as_canonical=None,
    )
    _refuses(conn, "scope_missing", profile_scope="", presented_as_canonical=1)
    _refuses(conn, "scope_missing", profile_scope=None, distinguishable=False)
    _refuses(conn, "scope_missing", profile_scope=_Text(""))
    _refuses(conn, "scope_missing", profile_scope=0)
    _refuses(conn, "scope_missing", kind=_Text("house"), profile_scope="")
    _refuses(
        conn,
        "dishonest_claim",
        kind="shield",
        presented_as_canonical=1,
        distinguishable=True,
    )
    _refuses(conn, "dishonest_claim", kind="shield", presented_as_canonical=None)
    _refuses(conn, "dishonest_claim", kind="star", distinguishable=1)
    _refuses(conn, "dishonest_claim", kind="HOUSE", presented_as_canonical=0)
    _refuses(conn, "dishonest_claim", distinguishable="yes")
    _refuses(conn, "dishonest_claim", presented_as_canonical=_Text("no"), kind="shield")
    _refuses(
        conn,
        "dishonest_claim",
        presented_as_canonical=True,
        distinguishable=1,
    )
    _refuses(
        conn,
        "dishonest_claim",
        kind="house",
        profile_scope="canonical",
        presented_as_canonical=1,
    )
    _refuses(
        conn,
        "kind_unknown",
        kind="shield",
        presented_as_canonical=True,
        distinguishable=False,
    )
    _refuses(conn, "kind_unknown", kind="star", profile_scope="canonical")
    _refuses(conn, "kind_unknown", kind="HOUSE", presented_as_canonical=True)
    _refuses(conn, "kind_unknown", kind="house ")
    _refuses(conn, "kind_unknown", kind=" ")
    _refuses(conn, "kind_unknown", kind=_Text("shield"))
    _refuses(
        conn,
        "canonical_spoof",
        presented_as_canonical=True,
        distinguishable=False,
        profile_scope="canonical",
    )
    _refuses(conn, "canonical_spoof", presented_as_canonical=True, profile_scope="profile")
    _refuses(conn, "not_distinguishable", distinguishable=False, profile_scope="canonical")
    _refuses(conn, "not_distinguishable", kind="title", profile_scope="none", distinguishable=False)
    _refuses(conn, "scope_spoof", profile_scope="canonical")
    _refuses(conn, "scope_spoof", profile_scope=_Text("canonical"))
    _refuses(conn, "scope_unknown", profile_scope="profile")
    _refuses(conn, "scope_unknown", profile_scope="LOCAL")
    _refuses(conn, "scope_unknown", profile_scope="local ")
    _refuses(conn, "scope_unknown", profile_scope="Canonical")


def test_eight_pairs_record_and_a_repeat_does_not_write() -> None:
    conn = _private()
    for kind, scope in PAIRS:
        created = _store(conn, kind=kind, profile_scope=scope)
        _claim(created, kind, scope)
        assert type(created["kind"]) is str
        assert type(created["scope"]) is str
    assert _rows(conn) == list(ROWS)
    before = _dump(conn)
    changes = conn.total_changes
    for kind, scope in PAIRS:
        again = _store(conn, kind=kind, profile_scope=scope)
        _claim(again, kind, scope)
    spoof = None
    try:
        _store(conn, presented_as_canonical=True, distinguishable=False)
    except decoration.ObservationError as exc:
        spoof = exc.code
    assert spoof == "canonical_spoof"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == list(ROWS)
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_local_decoration)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_local_decoration"]


def test_a_string_subclass_is_stored_as_that_text() -> None:
    conn = _private()
    kind = _Text("label")
    scope = _Text("none")
    created = _store(conn, kind=kind, profile_scope=scope)
    assert created["kind"] is kind
    assert created["scope"] is scope
    assert created["accepted"] is True
    assert _rows(conn) == [("label", "none", 1, 1)]
    assert type(_rows(conn)[0][0]) is str
    assert type(_rows(conn)[0][1]) is str
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, kind="label", profile_scope="none")
    _claim(again, "label", "none")
    assert type(again["kind"]) is str
    assert type(again["scope"]) is str
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _stays_off(before)


def test_a_plain_pair_then_a_subclass_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created, "house", "local")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, kind=_Text("house"), profile_scope=_Text("local"))
    assert again["kind"] == "house"
    assert type(again["kind"]) is not str
    assert again["scope"] == "local"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("house", "local", 1, 1)]


def test_a_different_scope_is_another_row() -> None:
    conn = _private()
    _store(conn, profile_scope="local")
    _store(conn, profile_scope="none")
    assert _rows(conn) == [
        ("house", "local", 1, 1),
        ("house", "none", 1, 1),
    ]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created, "house", "local")
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("house", "local", 1, 1)]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_local_decoration

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_local_decoration = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_decoration = original
    assert _tables(conn) == []


def test_a_returned_subclass_of_an_accepted_pair_is_stored_as_text() -> None:
    original = live.check_local_decoration
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _Text("theme")
        result["scope"] = _Text("none")
        return result

    live.check_local_decoration = marked
    try:
        created = _store(conn)
    finally:
        live.check_local_decoration = original
    assert type(created["kind"]) is not str
    assert created["kind"] == "theme"
    assert created["scope"] == "none"
    assert _rows(conn) == [("theme", "none", 1, 1)]
    assert type(_rows(conn)[0][0]) is str
    assert type(_rows(conn)[0][1]) is str


def test_a_missing_kind_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("kind", None)

    _swap(conn, dropped)


def test_an_empty_kind_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["kind"] = ""

    _swap(conn, empty)


def test_a_kind_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["kind"] = 1

    _swap(conn, number)


def test_a_kind_outside_the_four_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["kind"] = "shield"

    _swap(conn, other)


def test_a_returned_kind_subclass_outside_the_four_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["kind"] = _Text("shield")

    _swap(conn, other)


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


def test_a_scope_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["scope"] = "canonical"

    _swap(conn, other)


def test_a_returned_scope_subclass_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["scope"] = _Text("profile")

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


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created, "house", "local")
    assert "readable" not in created
    assert _rows(conn) == [("house", "local", 1, 1)]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_local_decoration
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_local_decoration = noisy
    try:
        created = _store(conn)
    finally:
        live.check_local_decoration = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "stored" not in created
    assert _rows(conn) == [("house", "local", 1, 1)]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_local_decoration
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_local_decoration = clear
    try:
        created = _store(conn)
    finally:
        live.check_local_decoration = original
    assert created["stored"] is False
    assert _rows(conn) == [("house", "local", 1, 1)]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_local_decoration
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_local_decoration = noisy
    try:
        created = _store(conn)
    finally:
        live.check_local_decoration = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "presented_as_canonical",
        "distinguishable",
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


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("decor-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_local_decoration
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "presented_as_canonical",
            "distinguishable",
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

    live.check_local_decoration = marked
    try:
        created = _store(conn)
    finally:
        live.check_local_decoration = original
    assert created["presented_as_canonical"] is False
    assert created["distinguishable"] is False
    assert created["holds_sol"] is False
    assert created["kind"] == "house"
    assert created["scope"] == "local"
    assert _rows(conn) == [("house", "local", 1, 1)]
    dumped = _dump(conn)
    assert "presented_as_canonical" not in dumped
    assert "distinguishable" not in dumped
    assert "holds_sol" not in dumped
    assert "fee" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_local_decoration (
            kind, scope, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_pair_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ("house", "local", 1, 1))
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again, "house", "local")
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
    _planted_differs(conn, ("house", "local", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("house", "local", 1, 0))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_local_decoration
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "decor-secret"
        result["note"] = "decor-unstored"
        result["presented_as_canonical"] = False
        result["distinguishable"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["fee"] = False
        return result

    live.check_local_decoration = leaked
    try:
        created = _store(conn)
    finally:
        live.check_local_decoration = original
    assert created["kind"] == "house"
    assert created["scope"] == "local"
    assert _rows(conn) == [("house", "local", 1, 1)]
    dumped = _dump(conn)
    assert "decor-secret" not in dumped
    assert "decor-unstored" not in dumped
    assert "presented_as_canonical" not in dumped
    assert "house" in dumped
    assert "local" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_local_decoration
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "decor-secret"
        return result

    live.check_local_decoration = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_decoration = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("house", "local", 1, 1)]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_local_decoration SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_local_decoration")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [("house", "local", 1, 1)]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_local_decoration(  # type: ignore[call-arg]
            conn,
            **_fields(body="decor-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_local_decoration(  # type: ignore[call-arg]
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
        live.store_local_decoration(  # type: ignore[misc]
            conn,
            "house",
            False,
            True,
            "local",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_local_decoration(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
