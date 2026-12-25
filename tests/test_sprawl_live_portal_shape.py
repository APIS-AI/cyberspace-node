"""A portal shape is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_portal_shape as live  # noqa: E402
import sprawl_portal_shape as shape_check  # noqa: E402


COLUMNS = [
    "kind",
    "portal_id",
    "shape",
    "visual",
    "traversal",
    "symmetric",
    "readable",
]

RECT = (
    "portal_shape",
    "portal-1",
    "rectangle",
    "closed",
    "deactivated",
    1,
    1,
)
OPEN = (
    "portal_shape",
    "portal-1",
    "rectangle",
    "open",
    "deactivated",
    1,
    1,
)
BOX = (
    "portal_shape",
    "portal-1",
    "box",
    "closed",
    "deactivated",
    1,
    1,
)
BOX_ON = (
    "portal_shape",
    "portal-1",
    "box",
    "open",
    "activated",
    1,
    1,
)
POINT = (
    "portal_shape",
    "portal-1",
    "point",
    "closed",
    "deactivated",
    1,
    1,
)
CIRCLE = (
    "portal_shape",
    "portal-1",
    "circle",
    "closed",
    "deactivated",
    1,
    1,
)
CYLINDER = (
    "portal_shape",
    "portal-1",
    "cylinder",
    "closed",
    "deactivated",
    1,
    1,
)
SPACED = (
    "portal_shape",
    " portal-1",
    "rectangle",
    "closed",
    "deactivated",
    1,
    1,
)
OTHER = (
    "portal_shape",
    "portal-2",
    "rectangle",
    "closed",
    "deactivated",
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "portal_id": "portal-1",
        "shape": "rectangle",
        "symmetry": "matched",
        "visual": "closed",
        "traversal": "deactivated",
        "placed_source": False,
        "placed_dest": False,
        "label_mode": "destination_room",
        "open_means_traverse": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-portal-shape-")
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
    return live.store_portal_shape(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, portal_id, shape, visual, traversal, symmetric,
                   readable
            FROM live_portal_shape
            ORDER BY portal_id, shape, visual, traversal
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except shape_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    portal_id: str = "portal-1",
    shape: str = "rectangle",
    visual: str = "closed",
    traversal: str = "deactivated",
) -> None:
    assert result == {
        "kind": "portal_shape",
        "readable": True,
        "stored": False,
        "symmetric": True,
        "balance": False,
        "portal_id": portal_id,
        "shape": shape,
        "visual": visual,
        "traversal": traversal,
    }
    assert "symmetry" not in result
    assert "placed_source" not in result
    assert "placed_dest" not in result
    assert "label_mode" not in result
    assert "open_means_traverse" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "shape-secret" not in rendered
    assert "shape-unstored" not in rendered
    assert "destination_room" not in rendered
    assert "matched" not in rendered


def _stays_off(dumped: str) -> None:
    assert "shape-secret" not in dumped
    assert "shape-unstored" not in dumped
    assert "symmetry" not in dumped
    assert "placed_source" not in dumped
    assert "placed_dest" not in dumped
    assert "label_mode" not in dumped
    assert "destination_room" not in dumped
    assert "matched" not in dumped
    assert "open_means_traverse" not in dumped
    assert "asymmetric" not in dumped
    assert "unplaced_active" not in dumped
    assert "bad_portal" not in dumped
    assert "bad_shape" not in dumped
    assert "bad_visual" not in dumped
    assert "bad_traversal" not in dumped
    assert "bad_label" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_portal", portal_id="")
    _refuses(conn, "bad_portal", portal_id="   ")
    _refuses(conn, "bad_portal", portal_id=None)
    _refuses(conn, "bad_portal", portal_id=1)
    _refuses(conn, "bad_shape", shape="triangle")
    _refuses(conn, "bad_shape", shape="")
    _refuses(conn, "bad_shape", shape="   ")
    _refuses(conn, "bad_shape", shape=None)
    _refuses(conn, "bad_shape", shape="shape-secret")
    _refuses(conn, "asymmetric", symmetry="offset")
    _refuses(conn, "asymmetric", symmetry="")
    _refuses(conn, "asymmetric", symmetry=None)
    _refuses(conn, "bad_visual", visual="ajar")
    _refuses(conn, "bad_visual", visual="")
    _refuses(conn, "bad_visual", visual=None)
    _refuses(conn, "bad_traversal", traversal="active")
    _refuses(conn, "bad_traversal", traversal="")
    _refuses(conn, "bad_traversal", traversal=None)
    _refuses(conn, "open_means_traverse", open_means_traverse=True)
    _refuses(
        conn,
        "unplaced_active",
        traversal="activated",
        placed_source=False,
        placed_dest=False,
    )
    _refuses(
        conn,
        "unplaced_active",
        traversal="activated",
        placed_source=True,
        placed_dest=False,
    )
    _refuses(
        conn,
        "unplaced_active",
        traversal="activated",
        placed_source=False,
        placed_dest=True,
    )
    _refuses(conn, "bad_label", label_mode="source_room")
    _refuses(conn, "bad_label", label_mode="")
    _refuses(conn, "bad_label", label_mode=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "dishonest_claim", placed_source="yes")
    _refuses(conn, "dishonest_claim", placed_dest=0)
    _refuses(conn, "dishonest_claim", open_means_traverse="shape-unstored")
    _refuses(conn, "bad_portal", portal_id="", shape="triangle")
    _refuses(conn, "bad_shape", shape="triangle", symmetry="offset")
    _refuses(conn, "asymmetric", symmetry="offset", visual="ajar")
    _refuses(conn, "bad_visual", visual="ajar", traversal="active")
    _refuses(
        conn,
        "bad_traversal",
        traversal="active",
        open_means_traverse=True,
    )
    _refuses(
        conn,
        "open_means_traverse",
        open_means_traverse=True,
        traversal="activated",
        placed_source=False,
        placed_dest=False,
    )
    _refuses(
        conn,
        "bad_label",
        traversal="activated",
        placed_source=False,
        placed_dest=True,
        label_mode="source_room",
    )
    _refuses(conn, "bad_label", label_mode="source_room", holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def test_a_claim_records_the_shape_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_portal_shape"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_portal_shape)")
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
        assert "symmetry" not in lowered
        assert "placed" not in lowered
        assert "label" not in lowered
        assert "matched" not in lowered
        assert "ids" not in lowered
        assert "home" not in lowered
        assert "presence" not in lowered
    assert _rows(conn) == [RECT]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        symmetry="matched",
        label_mode="destination_room",
        open_means_traverse=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_portal_shape(
        conn,
        portal_id="portal-1",
        shape="rectangle",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [RECT]
    _stays_off(before)


def test_an_open_deactivated_portal_records_the_visual() -> None:
    conn = _private()
    created = _store(conn, visual="open", traversal="deactivated")
    _quiet(created, visual="open", traversal="deactivated")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        visual="open",
        traversal="deactivated",
        placed_source=False,
        placed_dest=False,
        holds_sol=False,
    )
    _quiet(again, visual="open", traversal="deactivated")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OPEN]
    _stays_off(before)


def test_a_fully_placed_activated_portal_records_the_traversal() -> None:
    conn = _private()
    created = _store(
        conn,
        shape="box",
        visual="open",
        traversal="activated",
        placed_source=True,
        placed_dest=True,
    )
    _quiet(created, shape="box", visual="open", traversal="activated")
    assert created["balance"] is False
    assert created["symmetric"] is True
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        shape="box",
        visual="open",
        traversal="activated",
        placed_source=True,
        placed_dest=True,
        symmetry="matched",
        label_mode="destination_room",
        routes_sol=False,
    )
    _quiet(again, shape="box", visual="open", traversal="activated")
    assert "placed_source" not in again
    assert "placed_dest" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [BOX_ON]
    _stays_off(before)


def test_placing_both_ends_does_not_change_a_deactivated_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    placed = _store(
        conn,
        placed_source=True,
        placed_dest=True,
        traversal="deactivated",
        holds_sol=False,
    )
    _quiet(placed)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [RECT]
    _stays_off(before)


def test_one_unplaced_end_stays_the_deactivated_row() -> None:
    conn = _private()
    created = _store(conn, shape="cylinder")
    _quiet(created, shape="cylinder")
    before = _dump(conn)
    changes = conn.total_changes
    source = _store(
        conn,
        shape="cylinder",
        placed_source=True,
        placed_dest=False,
        traversal="deactivated",
    )
    _quiet(source, shape="cylinder")
    dest = _store(
        conn,
        shape="cylinder",
        placed_source=False,
        placed_dest=True,
        traversal="deactivated",
        writes_balance=False,
    )
    _quiet(dest, shape="cylinder")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CYLINDER]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        symmetry="matched",
        placed_source=False,
        placed_dest=False,
        label_mode="destination_room",
        open_means_traverse=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert "label_mode" not in again
    assert "symmetry" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_shapes_visuals_and_traversals_are_different_rows() -> None:
    conn = _private()
    rect = _store(conn)
    _quiet(rect)
    box = _store(conn, shape="box")
    _quiet(box, shape="box")
    point = _store(conn, shape="point")
    _quiet(point, shape="point")
    circle = _store(
        conn,
        shape="circle",
        placed_source=True,
        placed_dest=True,
        traversal="deactivated",
    )
    _quiet(circle, shape="circle")
    cylinder = _store(
        conn,
        shape="cylinder",
        placed_source=True,
        placed_dest=False,
    )
    _quiet(cylinder, shape="cylinder")
    opened = _store(conn, visual="open")
    _quiet(opened, visual="open")
    active = _store(
        conn,
        shape="box",
        visual="open",
        traversal="activated",
        placed_source=True,
        placed_dest=True,
    )
    _quiet(active, shape="box", visual="open", traversal="activated")
    again = _store(
        conn,
        shape="point",
        symmetry="matched",
        label_mode="destination_room",
        holds_sol=False,
    )
    _quiet(again, shape="point")
    assert _rows(conn) == [BOX, BOX_ON, CIRCLE, CYLINDER, POINT, RECT, OPEN]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_portal_shape
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_portal_shape = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_shape = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_portal_shape
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_portal_shape = noisy
    try:
        created = _store(conn)
    finally:
        live.check_portal_shape = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_portal_shape_writes_nothing() -> None:
    original = live.check_portal_shape
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "presence_consensus"
        return result

    live.check_portal_shape = other
    try:
        created = _store(conn)
    finally:
        live.check_portal_shape = original
    assert created["kind"] == "presence_consensus"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_portal_shape
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_portal_shape = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_shape = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_portal_shape
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_portal_shape = noisy
    try:
        created = _store(conn)
    finally:
        live.check_portal_shape = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_portal_shape
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_portal_shape = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_shape = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_portal_shape
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_portal_shape = noisy
    try:
        created = _store(conn)
    finally:
        live.check_portal_shape = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_portal_shape

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_portal_shape = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_portal_shape = original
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


def test_a_missing_portal_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["portal_id"]

    _swap(conn, missing)


def test_an_empty_portal_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["portal_id"] = ""

    _swap(conn, empty)


def test_a_blank_portal_is_history_rewrite() -> None:
    conn = _private()

    def blank(result: dict[str, object]) -> None:
        result["portal_id"] = "   "

    _swap(conn, blank)


def test_a_portal_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("portal-1",), b"portal-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["portal_id"] = value

        _swap(conn, noisy)


def test_a_missing_shape_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["shape"]

    _swap(conn, missing)


def test_an_empty_shape_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["shape"] = ""

    _swap(conn, empty)


def test_a_shape_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["shape"] = "triangle"

    _swap(conn, other)


def test_a_shape_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, False, ("rectangle",), b"rectangle"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["shape"] = value

        _swap(conn, noisy)


def test_a_missing_visual_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["visual"]

    _swap(conn, missing)


def test_a_visual_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["visual"] = "ajar"

    _swap(conn, other)


def test_a_visual_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, False, ("closed",), b"closed"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["visual"] = value

        _swap(conn, noisy)


def test_a_missing_traversal_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["traversal"]

    _swap(conn, missing)


def test_a_traversal_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["traversal"] = "active"

    _swap(conn, other)


def test_a_traversal_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, False, ("deactivated",), b"deactivated"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["traversal"] = value

        _swap(conn, noisy)


def test_a_missing_symmetric_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["symmetric"]

    _swap(conn, missing)


def test_a_false_symmetric_bit_is_history_rewrite() -> None:
    conn = _private()

    def opened(result: dict[str, object]) -> None:
        result["symmetric"] = False

    _swap(conn, opened)


def test_a_symmetric_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["symmetric"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "symmetry",
        "placed_source",
        "placed_dest",
        "label_mode",
        "open_means_traverse",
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
        result["balance"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_portal_shape (
            kind, portal_id, shape, visual, traversal, symmetric, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, RECT)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_portal_shape(
        conn,
        portal_id="portal-1",
        shape="rectangle",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        placed_source=True,
        placed_dest=True,
        symmetry="matched",
        label_mode="destination_room",
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [RECT]
    assert "shape-secret" not in before


def test_a_planted_symmetric_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "portal_shape",
        "portal-1",
        "rectangle",
        "closed",
        "deactivated",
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
        "portal_shape",
        "portal-1",
        "rectangle",
        "closed",
        "deactivated",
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


def test_a_spaced_portal_id_is_another_row() -> None:
    conn = _private()
    _plant(conn, RECT)
    created = _store(conn, portal_id=" portal-1")
    _quiet(created, portal_id=" portal-1")
    again = _store(conn, portal_id=" portal-1", holds_sol=False)
    _quiet(again, portal_id=" portal-1")
    assert _rows(conn) == [SPACED, RECT]
    _stays_off(_dump(conn))


def test_a_different_portal_is_another_row() -> None:
    conn = _private()
    _plant(conn, RECT)
    created = _store(conn, portal_id="portal-2")
    _quiet(created, portal_id="portal-2")
    again = _store(conn, portal_id="portal-2", routes_sol=False)
    _quiet(again, portal_id="portal-2")
    assert _rows(conn) == [RECT, OTHER]
    _stays_off(_dump(conn))


def test_a_different_shape_is_another_row() -> None:
    conn = _private()
    _plant(conn, RECT)
    created = _store(conn, shape="point")
    _quiet(created, shape="point")
    again = _store(conn, shape="point", writes_balance=False)
    _quiet(again, shape="point")
    assert _rows(conn) == [POINT, RECT]
    _stays_off(_dump(conn))


def test_a_different_visual_is_another_row() -> None:
    conn = _private()
    _plant(conn, RECT)
    created = _store(conn, visual="open")
    _quiet(created, visual="open")
    again = _store(conn, visual="open", open_means_traverse=False)
    _quiet(again, visual="open")
    assert _rows(conn) == [RECT, OPEN]
    _stays_off(_dump(conn))


def test_a_different_traversal_is_another_row() -> None:
    conn = _private()
    _plant(conn, BOX)
    created = _store(
        conn,
        shape="box",
        visual="open",
        traversal="activated",
        placed_source=True,
        placed_dest=True,
    )
    _quiet(created, shape="box", visual="open", traversal="activated")
    again = _store(
        conn,
        shape="box",
        visual="open",
        traversal="activated",
        placed_source=True,
        placed_dest=True,
        holds_sol=False,
    )
    _quiet(again, shape="box", visual="open", traversal="activated")
    assert _rows(conn) == [BOX, BOX_ON]
    _stays_off(_dump(conn))


def test_a_returned_portal_shape_visual_and_traversal_are_the_row() -> None:
    original = live.check_portal_shape
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["portal_id"] = "portal-2"
        result["shape"] = "circle"
        result["visual"] = "open"
        result["traversal"] = "deactivated"
        return result

    live.check_portal_shape = marked
    try:
        seen = _store(conn)
        _quiet(
            seen,
            portal_id="portal-2",
            shape="circle",
            visual="open",
            traversal="deactivated",
        )
    finally:
        live.check_portal_shape = original
    assert _rows(conn) == [
        (
            "portal_shape",
            "portal-2",
            "circle",
            "open",
            "deactivated",
            1,
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_portal_shape
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "shape-secret"
        result["note"] = "shape-unstored"
        result["symmetry"] = False
        result["placed_source"] = False
        result["placed_dest"] = False
        result["label_mode"] = False
        result["open_means_traverse"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_portal_shape = leaked
    try:
        created = _store(conn)
        other = _store(conn, portal_id="portal-2")
    finally:
        live.check_portal_shape = original
    assert created["kind"] == "portal_shape"
    assert created["portal_id"] == "portal-1"
    assert created["shape"] == "rectangle"
    assert created["visual"] == "closed"
    assert created["traversal"] == "deactivated"
    assert created["symmetric"] is True
    assert created["balance"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["portal_id"] == "portal-2"
    assert other["symmetric"] is True
    assert other["stored"] is False
    assert _rows(conn) == [RECT, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "portal_shape" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_portal_shape SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_portal_shape")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [RECT]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_portal_shape(  # type: ignore[call-arg]
            conn,
            portal_id="portal-1",
            shape="rectangle",
            body="shape-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_shape_argument_is_type_error() -> None:
    conn = _private()
    try:
        live.store_portal_shape(  # type: ignore[call-arg]
            conn,
            portal_id="portal-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("shape")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_portal_shape(  # type: ignore[misc]
            conn,
            "portal-1",
            "rectangle",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_portal_shape(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
