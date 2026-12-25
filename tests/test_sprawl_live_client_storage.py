"""A client-storage claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_client_storage as storage_check  # noqa: E402
import sprawl_live_client_storage as live  # noqa: E402


COLUMNS = [
    "kind",
    "authority",
    "separate",
    "readable",
]

ROW = ("client_storage", 0, 1, 1)

_CLASSES = (
    "local_identity",
    "endpoint",
    "session",
    "subscription",
    "inbox",
    "plugin_metadata",
)

_INPUT = {
    "home": "SPRAWL_CLIENT_HOME",
    "record_class": "local_identity",
    "protocol_authority": False,
    "registry_internals": False,
    "room_authority": False,
    "includes_private_key": False,
    "unbounded": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-client-storage-")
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
    fields = dict(_INPUT)
    fields.update(overrides)
    return live.store_client_storage(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, authority, separate, readable
            FROM live_client_storage
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except storage_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "client_storage",
        "readable": True,
        "stored": False,
        "authority": False,
        "separate": True,
    }
    assert "home" not in result
    assert "record_class" not in result
    assert "protocol_authority" not in result
    assert "registry_internals" not in result
    assert "room_authority" not in result
    assert "includes_private_key" not in result
    assert "unbounded" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "client-storage-secret" not in rendered
    assert "SPRAWL_CLIENT_HOME" not in rendered


def _stays_off(dumped: str) -> None:
    assert "SPRAWL_CLIENT_HOME" not in dumped
    assert "local_identity" not in dumped
    assert "endpoint" not in dumped
    assert "session" not in dumped
    assert "subscription" not in dumped
    assert "inbox" not in dumped
    assert "plugin_metadata" not in dumped
    assert "protocol_authority" not in dumped
    assert "registry_internals" not in dumped
    assert "room_authority" not in dumped
    assert "includes_private_key" not in dumped
    assert "unbounded" not in dumped
    assert "client-storage-secret" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_plugin_install" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_home", home="")
    _refuses(conn, "bad_home", home="node")
    _refuses(conn, "bad_home", home="sprawl_client_home")
    _refuses(conn, "bad_home", home=None)
    _refuses(conn, "bad_home", home="client-storage-secret")
    _refuses(conn, "bad_class", record_class="")
    _refuses(conn, "bad_class", record_class="identity")
    _refuses(conn, "bad_class", record_class="local_identities")
    _refuses(conn, "bad_class", record_class=None)
    _refuses(conn, "bad_class", record_class="client-storage-secret")
    _refuses(conn, "protocol_authority", protocol_authority=True)
    _refuses(conn, "registry_internals", registry_internals=True)
    _refuses(conn, "room_authority", room_authority=True)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "unbounded", unbounded=True)
    _refuses(conn, "dishonest_claim", protocol_authority="client-storage-secret")
    _refuses(conn, "dishonest_claim", registry_internals=None)
    _refuses(conn, "dishonest_claim", room_authority=1)
    _refuses(conn, "dishonest_claim", includes_private_key=0)
    _refuses(conn, "dishonest_claim", unbounded="yes")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_client_storage"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_client_storage)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "home" not in lowered
        assert "class" not in lowered
        assert "protocol" not in lowered
        assert "registry" not in lowered
        assert "room" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
        assert "unbounded" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    for record_class in _CLASSES:
        seen = _store(conn, record_class=record_class)
        _quiet(seen)
        assert seen["authority"] is False
        assert seen["separate"] is True
        assert seen["stored"] is False
    explicit = _store(
        conn,
        protocol_authority=False,
        registry_internals=False,
        room_authority=False,
        includes_private_key=False,
        unbounded=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_client_storage" in dumped
    assert "client_storage" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_home", home="client-storage-secret")
    _refuses(conn, "bad_class", record_class="client-storage-secret")
    _refuses(conn, "protocol_authority", protocol_authority=True)
    _refuses(conn, "registry_internals", registry_internals=True)
    _refuses(conn, "room_authority", room_authority=True)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "unbounded", unbounded=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_client_storage"
    ).fetchone()[0]
    assert count == 0
    assert "client-storage-secret" not in before
    assert "SPRAWL_CLIENT_HOME" not in before
    assert "local_identity" not in before


def test_a_result_that_is_not_client_storage_writes_nothing() -> None:
    original = live.check_client_storage
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "storage"
        return result

    live.check_client_storage = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_client_storage = original
    assert created["kind"] == "storage"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_client_storage
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_client_storage = missing
    try:
        created = _store(conn)
    finally:
        live.check_client_storage = original
    assert "kind" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_client_storage

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_client_storage = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_client_storage = original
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


def test_an_authority_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def granted(result: dict[str, object]) -> None:
        result["authority"] = True

    _swap(conn, granted)


def test_a_missing_authority_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["authority"]

    _swap(conn, missing)


def test_an_authority_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, "no", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["authority"] = value

        _swap(conn, noisy)


def test_a_separate_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def joined(result: dict[str, object]) -> None:
        result["separate"] = False

    _swap(conn, joined)


def test_a_missing_separate_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["separate"]

    _swap(conn, missing)


def test_a_separate_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["separate"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_client_storage
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_client_storage = noisy
    try:
        created = _store(conn)
    finally:
        live.check_client_storage = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_client_storage
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_client_storage = noisy
    try:
        created = _store(conn)
    finally:
        live.check_client_storage = original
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


def test_a_named_fact_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("home", "SPRAWL_CLIENT_HOME"),
        ("record_class", "local_identity"),
        ("protocol_authority", True),
        ("registry_internals", True),
        ("room_authority", True),
        ("includes_private_key", True),
        ("unbounded", True),
    )
    for name, value in leaked:
        conn = _private()

        def shown(
            result: dict[str, object],
            flag: str = name,
            bit: object = value,
        ) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["protocol_authority"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_client_storage (
            kind, authority, separate, readable
        ) VALUES (?, ?, ?, ?)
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
    for record_class in _CLASSES:
        seen = _store(conn, record_class=record_class)
        _quiet(seen)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_a_different_authority_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("client_storage", 1, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_separate_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("client_storage", 0, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("client_storage", 0, 1, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_client_storage
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "client-storage-secret"
        result["home"] = False
        result["record_class"] = False
        result["protocol_authority"] = False
        result["registry_internals"] = False
        result["room_authority"] = False
        result["includes_private_key"] = False
        result["unbounded"] = False
        result["holds_sol"] = False
        return result

    live.check_client_storage = leaked
    try:
        created = _store(conn)
    finally:
        live.check_client_storage = original
    assert created["kind"] == "client_storage"
    assert created["authority"] is False
    assert created["separate"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "client_storage" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_client_storage SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_client_storage")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_client_storage(  # type: ignore[misc]
            conn,
            "SPRAWL_CLIENT_HOME",
            "inbox",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_client_storage(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
