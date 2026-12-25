"""A home-layout claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_home_layout as layout_check  # noqa: E402
import sprawl_live_home_layout as live  # noqa: E402


COLUMNS = [
    "kind",
    "registry_db",
    "runtime_db",
    "private_key_name",
    "public_key_name",
    "created",
    "readable",
]

LAYOUT = (
    "home_layout",
    "registry/registry.sqlite",
    "runtime/runtime.sqlite",
    "keys/node.key",
    "keys/node.pub",
    0,
    1,
)

_FIELDS = {
    "sprawl_home": "/obs/sprawl-home-secret",
    "has_keys": True,
    "has_registry": True,
    "has_runtime": True,
    "has_logs": True,
    "has_rooms": True,
    "private_key_under_registry": False,
    "creates_directories": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-home-layout-")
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
    return live.store_home_layout(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, registry_db, runtime_db, private_key_name,
                public_key_name, created, readable
            FROM live_home_layout
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except layout_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "home_layout",
        "readable": True,
        "stored": False,
        "created": False,
        "registry_db": "registry/registry.sqlite",
        "runtime_db": "runtime/runtime.sqlite",
        "private_key_name": "keys/node.key",
        "public_key_name": "keys/node.pub",
    }
    assert "sprawl_home" not in result
    assert "has_keys" not in result
    assert "has_registry" not in result
    assert "has_runtime" not in result
    assert "has_logs" not in result
    assert "has_rooms" not in result
    assert "private_key_under_registry" not in result
    assert "creates_directories" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "sprawl-home-secret" not in rendered
    assert "sprawl-home-again" not in rendered


def _stays_off(dumped: str) -> None:
    assert "sprawl-home-secret" not in dumped
    assert "sprawl-home-again" not in dumped
    assert "sprawl_home" not in dumped
    assert "has_keys" not in dumped
    assert "has_registry" not in dumped
    assert "has_runtime" not in dumped
    assert "has_logs" not in dumped
    assert "has_rooms" not in dumped
    assert "private_key_under_registry" not in dumped
    assert "creates_directories" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_storage_split" not in dumped
    assert "participant_positions" not in dumped


def test_a_layout_records_the_names_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_home_layout"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_home_layout)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "sprawl" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, sprawl_home="/other/sprawl-home-again")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_home", sprawl_home="")
    _refuses(conn, "bad_home", sprawl_home=None)
    _refuses(conn, "missing_dir", has_keys=False)
    _refuses(conn, "missing_dir", has_registry=False)
    _refuses(conn, "missing_dir", has_runtime=False)
    _refuses(conn, "missing_dir", has_logs=False)
    _refuses(conn, "missing_dir", has_rooms=False)
    _refuses(conn, "private_key", private_key_under_registry=True)
    _refuses(conn, "creates_directory", creates_directories=True)
    _refuses(conn, "dishonest_claim", has_keys=1)
    _refuses(conn, "dishonest_claim", creates_directories=0)
    _refuses(conn, "dishonest_claim", private_key_under_registry="yes")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LAYOUT]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_home_layout" in dumped
    assert "registry/registry.sqlite" in dumped
    assert "runtime/runtime.sqlite" in dumped
    assert "keys/node.key" in dumped
    assert "keys/node.pub" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_home", {"sprawl_home": ""}),
        ("bad_home", {"sprawl_home": None}),
        ("missing_dir", {"has_keys": False}),
        ("missing_dir", {"has_registry": False}),
        ("missing_dir", {"has_runtime": False}),
        ("missing_dir", {"has_logs": False}),
        ("missing_dir", {"has_rooms": False}),
        ("private_key", {"private_key_under_registry": True}),
        ("creates_directory", {"creates_directories": True}),
        ("dishonest_claim", {"has_keys": 1}),
        ("dishonest_claim", {"creates_directories": 0}),
        ("dishonest_claim", {"private_key_under_registry": "yes"}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 0}),
        ("dishonest_claim", {"routes_sol": "no"}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_home", sprawl_home="")
    _refuses(conn, "missing_dir", has_rooms=False)
    _refuses(conn, "private_key", private_key_under_registry=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_home_layout"
    ).fetchone()[0]
    assert count == 0
    assert "sprawl-home-secret" not in before


def test_a_result_that_is_not_the_layout_writes_nothing() -> None:
    original = live.check_home_layout
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "layout"
        return result

    live.check_home_layout = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_home_layout = original
    assert created["kind"] == "layout"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_home_layout
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_home_layout = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_home_layout = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_home_layout
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_home_layout = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_home_layout = original
    assert _tables(conn) == []


def test_a_created_result_is_history_rewrite() -> None:
    original = live.check_home_layout
    conn = _private()

    def created_dirs(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["created"] = True
        return result

    live.check_home_layout = created_dirs
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_home_layout = original
    assert _tables(conn) == []


def test_a_missing_created_bit_writes_nothing() -> None:
    original = live.check_home_layout
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["created"]
        return result

    live.check_home_layout = missing
    try:
        created = _store(conn)
    finally:
        live.check_home_layout = original
    assert "created" not in created
    assert _tables(conn) == []


def test_a_created_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_home_layout
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["created"] = "no"
        return result

    live.check_home_layout = noisy
    try:
        created = _store(conn)
    finally:
        live.check_home_layout = original
    assert created["created"] == "no"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_home_layout
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_home_layout = missing
    try:
        created = _store(conn)
    finally:
        live.check_home_layout = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_name_that_is_not_canonical_is_history_rewrite() -> None:
    original = live.check_home_layout
    conn = _private()
    cases = (
        ("registry_db", None),
        ("registry_db", ""),
        ("registry_db", "registry/other.sqlite"),
        ("runtime_db", "runtime/other.sqlite"),
        ("private_key_name", "registry/node.key"),
        ("private_key_name", "keys/other.key"),
        ("public_key_name", "keys/node.key"),
        ("public_key_name", ""),
        ("public_key_name", 1),
    )

    def patched(name: str, value: object):
        def inner(**kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            if value is _MISSING:
                del result[name]
            else:
                result[name] = value
            return result

        return inner

    try:
        for name, value in cases:
            live.check_home_layout = patched(name, value)
            _refuses(conn, "history_rewrite")
            assert _tables(conn) == []
        live.check_home_layout = patched("registry_db", _MISSING)
        _refuses(conn, "history_rewrite")
    finally:
        live.check_home_layout = original
    assert _tables(conn) == []


_MISSING = object()


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_home_layout
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_home_layout = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_home_layout = original
    assert _tables(conn) == []


def _bad_row(
    conn: sqlite3.Connection,
    *,
    registry_db: str = "registry/registry.sqlite",
    runtime_db: str = "runtime/runtime.sqlite",
    private_key_name: str = "keys/node.key",
    public_key_name: str = "keys/node.pub",
    created: int = 0,
    readable: int = 1,
) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_home_layout (
            kind, registry_db, runtime_db, private_key_name,
            public_key_name, created, readable
        ) VALUES ('home_layout', ?, ?, ?, ?, ?, ?)
        """,
        (
            registry_db,
            runtime_db,
            private_key_name,
            public_key_name,
            created,
            readable,
        ),
    )


def _leaves(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [row]


def test_a_different_registry_name_is_history_rewrite() -> None:
    conn = _private()
    _bad_row(conn, registry_db="registry/other.sqlite")
    _leaves(
        conn,
        (
            "home_layout",
            "registry/other.sqlite",
            "runtime/runtime.sqlite",
            "keys/node.key",
            "keys/node.pub",
            0,
            1,
        ),
    )


def test_a_different_runtime_name_is_history_rewrite() -> None:
    conn = _private()
    _bad_row(conn, runtime_db="runtime/other.sqlite")
    _leaves(
        conn,
        (
            "home_layout",
            "registry/registry.sqlite",
            "runtime/other.sqlite",
            "keys/node.key",
            "keys/node.pub",
            0,
            1,
        ),
    )


def test_a_different_private_key_name_is_history_rewrite() -> None:
    conn = _private()
    _bad_row(conn, private_key_name="registry/node.key")
    _leaves(
        conn,
        (
            "home_layout",
            "registry/registry.sqlite",
            "runtime/runtime.sqlite",
            "registry/node.key",
            "keys/node.pub",
            0,
            1,
        ),
    )


def test_a_different_public_key_name_is_history_rewrite() -> None:
    conn = _private()
    _bad_row(conn, public_key_name="keys/other.pub")
    _leaves(
        conn,
        (
            "home_layout",
            "registry/registry.sqlite",
            "runtime/runtime.sqlite",
            "keys/node.key",
            "keys/other.pub",
            0,
            1,
        ),
    )


def test_a_different_created_bit_is_history_rewrite() -> None:
    conn = _private()
    _bad_row(conn, created=1)
    _leaves(
        conn,
        (
            "home_layout",
            "registry/registry.sqlite",
            "runtime/runtime.sqlite",
            "keys/node.key",
            "keys/node.pub",
            1,
            1,
        ),
    )


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _bad_row(conn, readable=0)
    _leaves(
        conn,
        (
            "home_layout",
            "registry/registry.sqlite",
            "runtime/runtime.sqlite",
            "keys/node.key",
            "keys/node.pub",
            0,
            0,
        ),
    )


def test_a_leaked_home_stays_off_the_row() -> None:
    original = live.check_home_layout
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["sprawl_home"] = "/obs/sprawl-home-secret"
        result["private_key_under_registry"] = True
        result["creates_directories"] = True
        return result

    live.check_home_layout = leaked
    try:
        created = _store(conn)
    finally:
        live.check_home_layout = original
    assert created["kind"] == "home_layout"
    assert created["registry_db"] == "registry/registry.sqlite"
    assert created["private_key_name"] == "keys/node.key"
    assert created["created"] is False
    assert created["readable"] is True
    assert created["sprawl_home"] == "/obs/sprawl-home-secret"
    assert _rows(conn) == [LAYOUT]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_home_layout SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_home_layout")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [LAYOUT]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_home_layout(  # type: ignore[misc]
            conn,
            "/obs/sprawl-home-secret",
            True,
            True,
            True,
            True,
            True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
