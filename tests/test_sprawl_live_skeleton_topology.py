"""A skeleton topology claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_topology as live  # noqa: E402
import sprawl_skeleton_topology as topology  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "accepted",
    "readable",
]

PAIR = (
    "skeleton_topology",
    1,
    1,
)

CLOSED = (
    "permitted",
    "overlap",
    "blocking_boundary",
    "on_grid",
    "adjacency_claimed_traversable",
    "resolution_determinate",
    "client_only",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-topology-")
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
        "permitted": True,
        "overlap": False,
        "blocking_boundary": False,
        "on_grid": True,
        "adjacency_claimed_traversable": False,
        "resolution_determinate": True,
        "client_only": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_skeleton_topology(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, accepted, readable
            FROM live_skeleton_topology
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except topology.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object]) -> None:
    assert result == {"accepted": True}
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "permitted" not in result
    assert "overlap" not in result
    assert "blocking_boundary" not in result
    assert "on_grid" not in result
    assert "adjacency_claimed_traversable" not in result
    assert "resolution_determinate" not in result
    assert "client_only" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "topology-secret" not in rendered
    assert "topology-unstored" not in rendered
    assert "topology-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "topology-secret" not in dumped
    assert "topology-unstored" not in dumped
    assert "topology-subclass-print" not in dumped
    assert "permission_denied" not in dumped
    assert "overlap_rejected" not in dumped
    assert "boundary_blocked" not in dumped
    assert "grid_rejected" not in dumped
    assert "adjacency_not_traversal" not in dumped
    assert "resolution_ambiguous" not in dumped
    assert "client_not_authority" not in dumped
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
    assert "permitted" not in dumped
    assert "overlap" not in dumped
    assert "blocking_boundary" not in dumped
    assert "on_grid" not in dumped
    assert "adjacency_claimed_traversable" not in dumped
    assert "resolution_determinate" not in dumped
    assert "client_only" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    for permitted in (False, 0, None, "", _Text("")):
        _refuses(conn, "permission_denied", permitted=permitted)
    _refuses(conn, "permission_denied", permitted=False, overlap=True)
    for overlap in (True, 1, "x", _Text("topology-unstored")):
        _refuses(conn, "overlap_rejected", overlap=overlap)
    _refuses(
        conn,
        "overlap_rejected",
        overlap=True,
        blocking_boundary=True,
    )
    for blocking in (True, 1, "wall"):
        _refuses(conn, "boundary_blocked", blocking_boundary=blocking)
    for on_grid in (False, 0, None, ""):
        _refuses(conn, "grid_rejected", on_grid=on_grid)
    for adjacency in (True, 1, "yes"):
        _refuses(
            conn,
            "adjacency_not_traversal",
            adjacency_claimed_traversable=adjacency,
        )
    for resolution in (False, 0, None, ""):
        _refuses(conn, "resolution_ambiguous", resolution_determinate=resolution)
    for client_only in (True, 1, "client", _Text("topology-subclass-print")):
        _refuses(conn, "client_not_authority", client_only=client_only)
    _refuses(
        conn,
        "overlap_rejected",
        client_only=True,
        overlap=True,
    )


def test_a_claim_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, permitted=_Text("topology-secret"))
    _claim(created)
    assert _tables(conn) == ["live_skeleton_topology"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_topology)")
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
        assert "hold" not in lowered
        assert "public" not in lowered
        assert "permitted" not in lowered
        assert "overlap" not in lowered
        assert "grid" not in lowered
        assert "client" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_topology(conn, **_fields())
    _claim(explicit)
    truthy = _store(
        conn,
        permitted=1,
        overlap=0,
        blocking_boundary=0,
        on_grid=1,
        adjacency_claimed_traversable=0,
        resolution_determinate=1,
        client_only=0,
    )
    _claim(truthy)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_subclass_input_the_check_accepts_still_records() -> None:
    conn = _private()
    created = _store(
        conn,
        permitted=_Text("topology-secret"),
        on_grid=_Text("yes"),
        overlap=_Text(""),
        client_only=_Text(""),
    )
    _claim(created)
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_topology" in dumped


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
    assert _rows(conn) == [PAIR]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_skeleton_topology
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_topology = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_topology = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_topology_writes_nothing() -> None:
    original = live.check_skeleton_topology
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_portal"
        return result

    live.check_skeleton_topology = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_topology = original
    assert created["kind"] == "skeleton_portal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    created_conn = _private()
    created = _store(created_conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(created_conn) == [PAIR]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_topology
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_topology = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_topology = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_topology
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_topology = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_topology = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_topology
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_topology = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_topology = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_topology
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_topology = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_topology = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_topology

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_topology = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_topology = original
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

    def marked(result: dict[str, object]) -> None:
        result["kind"] = _KindName("skeleton_topology")

    _swap(conn, marked)


def test_a_kind_subclass_that_is_not_the_topology_writes_nothing() -> None:
    original = live.check_skeleton_topology
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_portal")
        return result

    live.check_skeleton_topology = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_topology = original
    assert created["kind"] == "skeleton_portal"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["accepted"]

    _swap(conn, missing)


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, marked)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    for name in CLOSED:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_permitted_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["permitted"] = "topology-secret"

    _swap(conn, marked)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["overlap"] = _Text("topology-subclass-print")

    _swap(conn, marked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_topology
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in CLOSED:
            result[name] = False
        return result

    live.check_skeleton_topology = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_topology = original
    assert created["permitted"] is False
    assert created["holds_sol"] is False
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "permitted" not in dumped
    assert "topology-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_topology (
            kind, accepted, readable
        ) VALUES (?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, permitted=_Text("topology-secret"))
    _claim(again)
    explicit = live.store_skeleton_topology(conn, **_fields(overlap=0))
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_topology",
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
        "skeleton_topology",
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
    original = live.check_skeleton_topology
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "topology-secret"
        result["note"] = "topology-unstored"
        for name in CLOSED:
            result[name] = False
        return result

    live.check_skeleton_topology = leaked
    try:
        created = _store(conn, permitted=_Text("topology-subclass-print"))
        other = _store(conn, overlap=0)
    finally:
        live.check_skeleton_topology = original
    assert created["accepted"] is True
    assert other["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_topology" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_topology SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_topology")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_topology(  # type: ignore[call-arg]
            conn,
            **_fields(),
            body="topology-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_topology(  # type: ignore[call-arg]
            conn,
            **_fields(),
            holds_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_topology(  # type: ignore[call-arg]
            conn,
            **_fields(),
            writes_balance=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("writes_balance")
    try:
        live.store_skeleton_topology(  # type: ignore[call-arg]
            conn,
            **_fields(),
            routes_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("routes_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_topology(  # type: ignore[misc]
            conn,
            True,
            False,
            False,
            True,
            False,
            True,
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
        live.store_skeleton_topology(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
