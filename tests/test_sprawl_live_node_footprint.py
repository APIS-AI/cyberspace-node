"""A node footprint is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_node_footprint as live  # noqa: E402
import sprawl_node_footprint as footprint_check  # noqa: E402


COLUMNS = [
    "kind",
    "node_id",
    "grid_id",
    "exists_unmapped",
    "mapped",
    "readable",
]

ROW = (
    "node_footprint",
    "node-1",
    "apis",
    1,
    0,
    1,
)
MAPPED = (
    "node_footprint",
    "node-1",
    "apis",
    1,
    1,
    1,
)
BLANK_NODE = (
    "node_footprint",
    " ",
    "apis",
    1,
    0,
    1,
)
BLANK_GRID = (
    "node_footprint",
    "node-1",
    " ",
    1,
    0,
    1,
)
HARBOR = (
    "node_footprint",
    "node-1",
    "harbor",
    1,
    0,
    1,
)
OTHER = (
    "node_footprint",
    "node-2",
    "apis",
    1,
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "grid_id": "apis",
        "horizontal_m": 256,
        "owned_vertical_m": 256,
        "air_m": 256,
        "mapped": False,
        "map_required": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _harbor(**overrides: object) -> dict[str, object]:
    fields = _input(
        grid_id="harbor",
        horizontal_m=64,
        owned_vertical_m=64,
        air_m=64,
    )
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-node-footprint-")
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
    return live.store_node_footprint(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, node_id, grid_id, exists_unmapped, mapped, readable
            FROM live_node_footprint
            ORDER BY node_id, grid_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except footprint_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    node_id: str = "node-1",
    grid_id: str = "apis",
    mapped: bool = False,
) -> None:
    assert result == {
        "kind": "node_footprint",
        "readable": True,
        "stored": False,
        "exists_unmapped": True,
        "mapped": mapped,
        "node_id": node_id,
        "grid_id": grid_id,
    }
    assert "horizontal_m" not in result
    assert "owned_vertical_m" not in result
    assert "air_m" not in result
    assert "map_required" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "footprint-secret" not in rendered
    assert "footprint-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "footprint-secret" not in dumped
    assert "footprint-unstored" not in dumped
    assert "horizontal_m" not in dumped
    assert "owned_vertical_m" not in dumped
    assert "air_m" not in dumped
    assert "map_required" not in dumped
    assert "bad_extent" not in dumped
    assert "arbitrary_footprint" not in dumped
    assert "bad_node" not in dumped
    assert "bad_grid" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_node", node_id="")
    _refuses(conn, "bad_node", node_id=None)
    _refuses(conn, "bad_node", node_id=1)
    _refuses(conn, "bad_grid", grid_id="")
    _refuses(conn, "bad_grid", grid_id=None)
    _refuses(conn, "bad_grid", grid_id=1)
    _refuses(conn, "bad_extent", horizontal_m=255)
    _refuses(conn, "bad_extent", owned_vertical_m=0)
    _refuses(conn, "bad_extent", air_m=512)
    _refuses(conn, "bad_extent", horizontal_m=256.0)
    _refuses(conn, "bad_extent", horizontal_m=True)
    _refuses(
        conn,
        "arbitrary_footprint",
        grid_id="harbor",
        horizontal_m=64,
        owned_vertical_m=32,
        air_m=64,
    )
    _refuses(
        conn,
        "arbitrary_footprint",
        grid_id="harbor",
        horizontal_m=0,
        owned_vertical_m=0,
        air_m=0,
    )
    _refuses(
        conn,
        "arbitrary_footprint",
        grid_id="harbor",
        horizontal_m=-8,
        owned_vertical_m=-8,
        air_m=-8,
    )
    _refuses(
        conn,
        "arbitrary_footprint",
        grid_id="harbor",
        horizontal_m=True,
        owned_vertical_m=True,
        air_m=True,
    )
    _refuses(conn, "map_required", map_required=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", mapped=1)
    _refuses(conn, "dishonest_claim", mapped="footprint-secret")
    _refuses(conn, "dishonest_claim", mapped=None)
    _refuses(conn, "dishonest_claim", map_required=0)
    _refuses(conn, "dishonest_claim", map_required="footprint-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "bad_node", node_id="", horizontal_m=255)
    _refuses(conn, "map_required", horizontal_m=255, map_required=True)
    _refuses(conn, "map_required", map_required=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "dishonest_claim", mapped="footprint-secret", holds_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_node_footprint"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_node_footprint)")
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
        assert "extent" not in lowered
        assert "horizontal" not in lowered
        assert "vertical" not in lowered
        assert "air" not in lowered
        assert "required" not in lowered
        assert "meter" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        horizontal_m=256,
        owned_vertical_m=256,
        air_m=256,
        mapped=False,
        map_required=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_node_footprint(
        conn,
        node_id="node-1",
        grid_id="apis",
        horizontal_m=256,
        owned_vertical_m=256,
        air_m=256,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    _stays_off(before)


def test_a_mapped_claim_records_the_bit_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, mapped=True)
    _quiet(created, mapped=True)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, mapped=True, map_required=False, holds_sol=False)
    _quiet(again, mapped=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [MAPPED]
    _stays_off(before)


def test_a_different_mapped_bit_is_history_rewrite() -> None:
    conn = _private()
    _store(conn, mapped=False)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", mapped=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_harbor_grid_is_another_row() -> None:
    conn = _private()
    _store(conn)
    created = _store(conn, **_harbor())
    _quiet(created, grid_id="harbor")
    again = _store(conn, **_harbor(mapped=False, routes_sol=False))
    _quiet(again, grid_id="harbor")
    assert _rows(conn) == [ROW, HARBOR]
    _stays_off(_dump(conn))


def test_a_minimum_equal_footprint_is_another_row() -> None:
    conn = _private()
    created = _store(
        conn,
        node_id="node-3",
        grid_id="harbor",
        horizontal_m=1,
        owned_vertical_m=1,
        air_m=1,
    )
    _quiet(created, node_id="node-3", grid_id="harbor")
    assert _rows(conn) == [
        (
            "node_footprint",
            "node-3",
            "harbor",
            1,
            0,
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        map_required=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_node_footprint
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_node_footprint = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_footprint = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_node_footprint
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_node_footprint = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_footprint = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_node_footprint_writes_nothing() -> None:
    original = live.check_node_footprint
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "local_frame"
        return result

    live.check_node_footprint = other
    try:
        created = _store(conn)
    finally:
        live.check_node_footprint = original
    assert created["kind"] == "local_frame"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_node_footprint
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_node_footprint = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_footprint = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_footprint
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_node_footprint = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_footprint = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_node_footprint
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_node_footprint = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_footprint = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_footprint
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_node_footprint = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_footprint = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_node_footprint

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_node_footprint = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_footprint = original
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


def test_a_missing_node_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["node_id"]

    _swap(conn, missing)


def test_an_empty_node_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["node_id"] = ""

    _swap(conn, empty)


def test_a_node_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("node-1",), b"node-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["node_id"] = value

        _swap(conn, noisy)


def test_a_missing_grid_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["grid_id"]

    _swap(conn, missing)


def test_an_empty_grid_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["grid_id"] = ""

    _swap(conn, empty)


def test_a_grid_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("apis",), b"apis"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["grid_id"] = value

        _swap(conn, noisy)


def test_a_missing_unmapped_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["exists_unmapped"]

    _swap(conn, missing)


def test_a_false_unmapped_bit_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["exists_unmapped"] = False

    _swap(conn, closed)


def test_an_unmapped_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["exists_unmapped"] = value

        _swap(conn, noisy)


def test_a_missing_mapped_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["mapped"]

    _swap(conn, missing)


def test_a_mapped_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["mapped"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "map_required",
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
        result["map_required"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_footprint (
            kind, node_id, grid_id, exists_unmapped, mapped, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_node_footprint(
        conn,
        node_id="node-1",
        grid_id="apis",
        horizontal_m=256,
        owned_vertical_m=256,
        air_m=256,
    )
    _quiet(omitted)
    explicit = _store(conn, mapped=False, map_required=False, holds_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "footprint-secret" not in before


def test_a_planted_mapped_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _plant(conn, MAPPED)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", mapped=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [MAPPED]


def test_a_planted_unmapped_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "node_footprint",
        "node-1",
        "apis",
        0,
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
        "node_footprint",
        "node-1",
        "apis",
        1,
        0,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_node_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, node_id=" ")
    _quiet(created, node_id=" ")
    again = _store(conn, node_id=" ", mapped=False)
    _quiet(again, node_id=" ")
    assert _rows(conn) == [BLANK_NODE, ROW]
    _stays_off(_dump(conn))


def test_a_whitespace_grid_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, grid_id=" ")
    _quiet(created, grid_id=" ")
    again = _store(conn, grid_id=" ", holds_sol=False)
    _quiet(again, grid_id=" ")
    assert _rows(conn) == [BLANK_GRID, ROW]
    _stays_off(_dump(conn))


def test_a_different_node_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, node_id="node-2", mapped=True)
    _quiet(created, node_id="node-2", mapped=True)
    again = _store(conn, node_id="node-2", mapped=True, routes_sol=False)
    _quiet(again, node_id="node-2", mapped=True)
    assert _rows(conn) == [ROW, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_node_and_grid_are_the_row() -> None:
    original = live.check_node_footprint
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_id"] = "node-2"
        result["grid_id"] = "harbor"
        result["mapped"] = True
        return result

    live.check_node_footprint = marked
    try:
        seen = _store(conn)
        _quiet(seen, node_id="node-2", grid_id="harbor", mapped=True)
    finally:
        live.check_node_footprint = original
    assert _rows(conn) == [
        (
            "node_footprint",
            "node-2",
            "harbor",
            1,
            1,
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_node_footprint
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "footprint-secret"
        result["note"] = "footprint-unstored"
        result["horizontal_m"] = 256
        result["owned_vertical_m"] = 256
        result["air_m"] = 256
        result["map_required"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_node_footprint = leaked
    try:
        created = _store(conn)
        other = _store(conn, node_id="node-2", mapped=True)
    finally:
        live.check_node_footprint = original
    assert created["kind"] == "node_footprint"
    assert created["node_id"] == "node-1"
    assert created["grid_id"] == "apis"
    assert created["exists_unmapped"] is True
    assert created["mapped"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["node_id"] == "node-2"
    assert other["mapped"] is True
    assert other["stored"] is False
    assert _rows(conn) == [ROW, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "node_footprint" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_node_footprint SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_node_footprint")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_an_extent_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_node_footprint(  # type: ignore[call-arg]
            conn,
            node_id="node-1",
            grid_id="apis",
            horizontal_m=256,
            owned_vertical_m=256,
            air_m=256,
            body="footprint-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_extent_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_footprint(  # type: ignore[call-arg]
            conn,
            node_id="node-1",
            grid_id="apis",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("extent")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_footprint(  # type: ignore[misc]
            conn,
            "node-1",
            "apis",
            256,
            256,
            256,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_footprint(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
