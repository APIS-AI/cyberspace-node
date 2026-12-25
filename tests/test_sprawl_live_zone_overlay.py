"""A zone overlay is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_zone_overlay as live  # noqa: E402
import sprawl_zone_overlay as overlay_check  # noqa: E402


class _ZoneName(str):
    pass


COLUMNS = [
    "kind",
    "zone_id",
    "readable",
]

PAIR = (
    "zone_overlay",
    "zone-1",
    1,
)
BLANK = (
    "zone_overlay",
    " ",
    1,
)
LEAD = (
    "zone_overlay",
    " zone-1",
    1,
)
OTHER = (
    "zone_overlay",
    "zone-2",
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "zone_id": "zone-1",
        "plugin_overlay": True,
        "core_law": False,
        "core_depends": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-zone-overlay-")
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


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields = _input(**overrides)
    return live.store_zone_overlay(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, zone_id, readable
            FROM live_zone_overlay
            ORDER BY zone_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except overlay_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], zone_id: str = "zone-1") -> None:
    assert result == {
        "kind": "zone_overlay",
        "readable": True,
        "stored": False,
        "core_law": False,
        "zone_id": zone_id,
    }
    assert type(result["core_law"]) is bool
    assert "plugin_overlay" not in result
    assert "core_depends" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "overlay-secret" not in rendered
    assert "overlay-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "overlay-secret" not in dumped
    assert "overlay-unstored" not in dumped
    assert "plugin_overlay" not in dumped
    assert "core_law" not in dumped
    assert "core_depends" not in dumped
    assert "not_overlay" not in dumped
    assert "bad_zone" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_zone", zone_id="")
    _refuses(conn, "bad_zone", zone_id=None)
    _refuses(conn, "bad_zone", zone_id=1)
    _refuses(conn, "bad_zone", zone_id=True)
    _refuses(conn, "bad_zone", zone_id=b"zone-1")
    _refuses(conn, "bad_zone", zone_id=_ZoneName(""))
    _refuses(conn, "not_overlay", plugin_overlay=False)
    _refuses(conn, "core_law", core_law=True)
    _refuses(conn, "core_depends", core_depends=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", plugin_overlay=1)
    _refuses(conn, "dishonest_claim", plugin_overlay=None)
    _refuses(conn, "dishonest_claim", plugin_overlay="overlay-secret")
    _refuses(conn, "dishonest_claim", plugin_overlay=0)
    _refuses(conn, "dishonest_claim", core_law=1)
    _refuses(conn, "dishonest_claim", core_law=None)
    _refuses(conn, "dishonest_claim", core_law="no")
    _refuses(conn, "dishonest_claim", core_depends=0)
    _refuses(conn, "dishonest_claim", core_depends="overlay-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="overlay-secret")
    _refuses(conn, "bad_zone", zone_id="", plugin_overlay=False)
    _refuses(conn, "not_overlay", plugin_overlay=False, core_law=True)
    _refuses(conn, "core_law", core_law=True, core_depends=True)
    _refuses(conn, "core_depends", core_depends=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "history_rewrite", zone_id=_ZoneName("zone-1"))


def test_a_claim_records_the_overlay_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_zone_overlay"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_zone_overlay)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "key" not in lowered
        assert "balance" not in lowered
        assert "solana" not in lowered
        assert "session" not in lowered
        assert "sale" not in lowered
        assert "pending" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "sight" not in lowered
        assert "count" not in lowered
        assert "ids" not in lowered
        assert "home" not in lowered
        assert "presence" not in lowered
        assert "group" not in lowered
        assert "fog" not in lowered
        assert "render" not in lowered
        assert "law" not in lowered
        assert "plugin" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        plugin_overlay=True,
        core_law=False,
        core_depends=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_zone_overlay(
        conn,
        zone_id="zone-1",
        plugin_overlay=True,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_true_plugin_overlay_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, plugin_overlay=True)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        plugin_overlay=True,
        core_law=False,
        holds_sol=False,
    )
    _quiet(again)
    assert "plugin_overlay" not in again
    assert again["core_law"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        core_law=False,
        core_depends=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert "core_depends" not in again
    assert "plugin_overlay" not in again
    assert again["core_law"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_zone_is_another_row() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, zone_id=" ")
    _quiet(blank, zone_id=" ")
    lead = _store(conn, zone_id=" zone-1")
    _quiet(lead, zone_id=" zone-1")
    other = _store(conn, zone_id="zone-2")
    _quiet(other, zone_id="zone-2")
    again = _store(
        conn,
        plugin_overlay=True,
        core_law=False,
        core_depends=False,
    )
    _quiet(again)
    assert _rows(conn) == [
        BLANK,
        LEAD,
        PAIR,
        OTHER,
    ]
    _stays_off(_dump(conn))


def test_an_omitted_plugin_overlay_writes_nothing() -> None:
    conn = _private()
    try:
        live.store_zone_overlay(conn, zone_id="zone-1")
    except overlay_check.ObservationError as exc:
        assert exc.code == "not_overlay"
    else:
        raise AssertionError("not_overlay")
    assert _tables(conn) == []


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_zone_overlay = missing
    try:
        created = _store(conn)
    finally:
        live.check_zone_overlay = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_zone_overlay = noisy
    try:
        created = _store(conn)
    finally:
        live.check_zone_overlay = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_zone_overlay_writes_nothing() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "map_visibility"
        return result

    live.check_zone_overlay = other
    try:
        created = _store(conn)
    finally:
        live.check_zone_overlay = original
    assert created["kind"] == "map_visibility"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_zone_overlay = missing
    try:
        created = _store(conn)
    finally:
        live.check_zone_overlay = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_zone_overlay = noisy
    try:
        created = _store(conn)
    finally:
        live.check_zone_overlay = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_zone_overlay = missing
    try:
        created = _store(conn)
    finally:
        live.check_zone_overlay = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_zone_overlay = noisy
    try:
        created = _store(conn)
    finally:
        live.check_zone_overlay = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_zone_overlay

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_zone_overlay = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_zone_overlay = original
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


def test_a_missing_zone_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["zone_id"]

    _swap(conn, missing)


def test_an_empty_zone_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["zone_id"] = ""

    _swap(conn, empty)


def test_a_zone_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("zone-1",), b"zone-1", _ZoneName("zone-1")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["zone_id"] = value

        _swap(conn, noisy)


def test_a_true_plugin_overlay_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def overlaid(result: dict[str, object]) -> None:
        result["plugin_overlay"] = True

    _swap(conn, overlaid)


def test_a_true_core_law_is_history_rewrite() -> None:
    conn = _private()

    def law(result: dict[str, object]) -> None:
        result["core_law"] = True

    _swap(conn, law)


def test_a_true_core_dependence_is_history_rewrite() -> None:
    conn = _private()

    def depends(result: dict[str, object]) -> None:
        result["core_depends"] = True

    _swap(conn, depends)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "plugin_overlay",
        "core_law",
        "core_depends",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["core_depends"] = 0

    _swap(conn, noisy)


def test_a_missing_core_law_still_records_the_row() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["core_law"]
        return result

    live.check_zone_overlay = missing
    try:
        created = _store(conn)
    finally:
        live.check_zone_overlay = original
    assert "core_law" not in created
    assert created["kind"] == "zone_overlay"
    assert created["zone_id"] == "zone-1"
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "core_law" not in _dump(conn)


def test_a_missing_plugin_overlay_still_records_the_row() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("plugin_overlay", None)
        return result

    live.check_zone_overlay = missing
    try:
        created = _store(conn)
    finally:
        live.check_zone_overlay = original
    assert "plugin_overlay" not in created
    assert created["core_law"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "plugin_overlay" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_zone_overlay (
            kind, zone_id, readable
        ) VALUES (?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_zone_overlay(
        conn,
        zone_id="zone-1",
        plugin_overlay=True,
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        plugin_overlay=True,
        core_depends=False,
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "zone_overlay",
        "zone-1",
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_zone_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, zone_id=" ")
    _quiet(created, zone_id=" ")
    again = _store(conn, zone_id=" ", holds_sol=False)
    _quiet(again, zone_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_zone_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, zone_id=" zone-1")
    _quiet(created, zone_id=" zone-1")
    again = _store(conn, zone_id=" zone-1", routes_sol=False)
    _quiet(again, zone_id=" zone-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_zone_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, zone_id="zone-2")
    _quiet(created, zone_id="zone-2")
    again = _store(
        conn,
        zone_id="zone-2",
        plugin_overlay=True,
        core_depends=False,
    )
    _quiet(again, zone_id="zone-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_zone_is_the_row() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["zone_id"] = "zone-2"
        return result

    live.check_zone_overlay = marked
    try:
        seen = _store(conn)
        _quiet(seen, zone_id="zone-2")
    finally:
        live.check_zone_overlay = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_zone_overlay
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "overlay-secret"
        result["note"] = "overlay-unstored"
        result["plugin_overlay"] = False
        result["core_law"] = False
        result["core_depends"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_zone_overlay = leaked
    try:
        created = _store(conn)
        other = _store(conn, zone_id="zone-2")
    finally:
        live.check_zone_overlay = original
    assert created["kind"] == "zone_overlay"
    assert created["zone_id"] == "zone-1"
    assert created["core_law"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["zone_id"] == "zone-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "zone_overlay" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_zone_overlay SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_zone_overlay")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_zone_overlay(  # type: ignore[call-arg]
            conn,
            zone_id="zone-1",
            plugin_overlay=True,
            body="overlay-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_zone_is_type_error() -> None:
    conn = _private()
    try:
        live.store_zone_overlay(  # type: ignore[call-arg]
            conn,
            plugin_overlay=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("zone")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_zone_overlay(  # type: ignore[misc]
            conn,
            "zone-1",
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
        live.store_zone_overlay(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
