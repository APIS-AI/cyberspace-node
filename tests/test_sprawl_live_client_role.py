"""A client-role claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_client_role as role_check  # noqa: E402
import sprawl_live_client_role as live  # noqa: E402


COLUMNS = [
    "kind",
    "is_world",
    "kernel_dm",
    "readable",
]

ACCEPTED = ("client_role", 0, 0, 1)

_SHAPE = ("node", "thin_client", "inbox", "runtime")

_FIELDS = {
    "role": "client",
    "shape": _SHAPE,
    "assumes_one_renderer": False,
    "assumes_one_media": False,
    "assumes_one_world": False,
    "assumes_one_economy": False,
    "assumes_one_object": False,
    "dm_kernel": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
    "includes_private_key": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-client-role-")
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
    fields = dict(_FIELDS)
    fields.update(overrides)
    return live.store_client_role(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, is_world, kernel_dm, readable
            FROM live_client_role
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except role_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "client_role",
        "readable": True,
        "stored": False,
        "is_world": False,
        "kernel_dm": False,
    }
    assert "role" not in result
    assert "shape" not in result
    assert "assumes_one_renderer" not in result
    assert "assumes_one_media" not in result
    assert "assumes_one_world" not in result
    assert "assumes_one_economy" not in result
    assert "assumes_one_object" not in result
    assert "dm_kernel" not in result
    assert "includes_private_key" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "client-role-secret" not in rendered
    assert "thin_client" not in rendered


def _stays_off(dumped: str) -> None:
    assert "assumes_one_renderer" not in dumped
    assert "assumes_one_media" not in dumped
    assert "assumes_one_world" not in dumped
    assert "assumes_one_economy" not in dumped
    assert "assumes_one_object" not in dumped
    assert "dm_kernel" not in dumped
    assert "includes_private_key" not in dumped
    assert "thin_client" not in dumped
    assert "client-role-secret" not in dumped
    assert "adapter-secret" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_retention_log" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "one_renderer", assumes_one_renderer=True)
    _refuses(conn, "one_media", assumes_one_media=True)
    _refuses(conn, "one_world", assumes_one_world=True)
    _refuses(conn, "one_economy", assumes_one_economy=True)
    _refuses(conn, "one_object", assumes_one_object=True)
    _refuses(conn, "kernel_dm", dm_kernel=True)
    _refuses(conn, "includes_private_key", includes_private_key=True)
    _refuses(conn, "bad_role", role="noderunner")
    _refuses(conn, "bad_role", role="world")
    _refuses(conn, "bad_role", role="")
    _refuses(conn, "bad_role", role=None)
    _refuses(conn, "bad_role", role="node")
    _refuses(conn, "bad_role", role=1)
    _refuses(conn, "bad_shape", shape=("runtime", "inbox", "thin_client", "node"))
    _refuses(conn, "bad_shape", shape=("node", "thin_client", "inbox"))
    _refuses(
        conn,
        "bad_shape",
        shape=("node", "thin_client", "inbox", "runtime", "extra"),
    )
    _refuses(conn, "bad_shape", shape="node")
    _refuses(conn, "bad_shape", shape=None)
    _refuses(conn, "dishonest_claim", assumes_one_renderer=1)
    _refuses(conn, "dishonest_claim", assumes_one_media="yes")
    _refuses(conn, "dishonest_claim", assumes_one_world=None)
    _refuses(conn, "dishonest_claim", assumes_one_economy=0)
    _refuses(conn, "dishonest_claim", assumes_one_object="no")
    _refuses(conn, "dishonest_claim", dm_kernel=1)
    _refuses(conn, "dishonest_claim", includes_private_key="yes")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_client_role"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_client_role)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "role" not in lowered
        assert "shape" not in lowered
        assert "renderer" not in lowered
        assert "media" not in lowered
        assert "economy" not in lowered
        assert "object" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
        assert "adapter" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    adapter = _store(conn, role="adapter")
    _quiet(adapter)
    listed = _store(conn, shape=["node", "thin_client", "inbox", "runtime"])
    _quiet(listed)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_client_role" in dumped
    assert "client_role" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "one_renderer", assumes_one_renderer=True)
    _refuses(conn, "one_media", assumes_one_media=True)
    _refuses(conn, "one_world", assumes_one_world=True)
    _refuses(conn, "one_economy", assumes_one_economy=True)
    _refuses(conn, "one_object", assumes_one_object=True)
    _refuses(conn, "kernel_dm", dm_kernel=True)
    _refuses(conn, "includes_private_key", includes_private_key=True)
    _refuses(conn, "bad_role", role="world")
    _refuses(conn, "bad_shape", shape="node")
    _refuses(conn, "dishonest_claim", assumes_one_renderer=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_client_role").fetchone()[0]
    assert count == 0
    assert "assumes_one_renderer" not in before
    assert "thin_client" not in before
    assert "client-role-secret" not in before


def test_a_result_that_is_not_a_client_role_writes_nothing() -> None:
    original = live.check_client_role
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "role"
        return result

    live.check_client_role = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_client_role = original
    assert created["kind"] == "role"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_client_role

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_client_role = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_client_role = original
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


def test_a_world_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def world(result: dict[str, object]) -> None:
        result["is_world"] = True

    _swap(conn, world)


def test_a_missing_world_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["is_world"]

    _swap(conn, missing)


def test_a_world_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["is_world"] = 0

    _swap(conn, noisy)


def test_a_kernel_message_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def kernel(result: dict[str, object]) -> None:
        result["kernel_dm"] = True

    _swap(conn, kernel)


def test_a_missing_kernel_message_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["kernel_dm"]

    _swap(conn, missing)


def test_a_kernel_message_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["kernel_dm"] = 0

    _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_client_role
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_client_role = noisy
    try:
        created = _store(conn)
    finally:
        live.check_client_role = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_client_role
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_client_role = noisy
    try:
        created = _store(conn)
    finally:
        live.check_client_role = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, funded)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def written(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, written)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def routed(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, routed)


def test_an_assumption_on_the_result_is_history_rewrite() -> None:
    names = (
        "assumes_one_renderer",
        "assumes_one_media",
        "assumes_one_world",
        "assumes_one_economy",
        "assumes_one_object",
        "dm_kernel",
        "includes_private_key",
    )
    for name in names:
        conn = _private()

        def leaked(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, leaked)


def test_a_role_on_the_result_is_history_rewrite() -> None:
    for value in ("client", "adapter", True):
        conn = _private()

        def leaked(result: dict[str, object], shown: object = value) -> None:
            result["role"] = shown

        _swap(conn, leaked)


def test_a_shape_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["shape"] = ("node", "thin_client", "inbox", "runtime")

    _swap(conn, leaked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["assumes_one_renderer"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_client_role (
            kind, is_world, kernel_dm, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ACCEPTED)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    adapter = _store(conn, role="adapter")
    _quiet(adapter)
    listed = _store(conn, shape=["node", "thin_client", "inbox", "runtime"])
    _quiet(listed)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]


def test_a_different_world_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("client_role", 1, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_kernel_message_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("client_role", 0, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("client_role", 0, 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_client_role
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "client-role-secret"
        result["note"] = "adapter-secret"
        result["role"] = False
        result["shape"] = False
        result["assumes_one_renderer"] = False
        result["assumes_one_media"] = False
        result["assumes_one_world"] = False
        result["assumes_one_economy"] = False
        result["assumes_one_object"] = False
        result["dm_kernel"] = False
        result["includes_private_key"] = False
        result["holds_sol"] = False
        return result

    live.check_client_role = leaked
    try:
        created = _store(conn)
        adapter = _store(conn, role="adapter")
    finally:
        live.check_client_role = original
    assert created["kind"] == "client_role"
    assert created["is_world"] is False
    assert created["kernel_dm"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert adapter["kind"] == "client_role"
    assert adapter["stored"] is False
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "client_role" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_client_role SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_client_role")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCEPTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_client_role(  # type: ignore[misc]
            conn,
            "client",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_client_role(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
