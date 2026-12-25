"""A persistence trinity is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_persistence_trinity as live  # noqa: E402
import sprawl_persistence_trinity as trinity_check  # noqa: E402


COLUMNS = [
    "kind",
    "subject_id",
    "layer",
    "readable",
]

ROW = (
    "persistence_trinity",
    "asset-1",
    "registry",
    1,
)
BLANK = (
    "persistence_trinity",
    " ",
    "registry",
    1,
)
VAULT = (
    "persistence_trinity",
    "asset-1",
    "vault",
    1,
)
WORLD = (
    "persistence_trinity",
    "asset-1",
    "world",
    1,
)
SETTLEMENT = (
    "persistence_trinity",
    "asset-1",
    "settlement",
    1,
)
OTHER = (
    "persistence_trinity",
    "asset-2",
    "registry",
    1,
)
STORED = [
    BLANK,
    ROW,
    SETTLEMENT,
    VAULT,
    WORLD,
    OTHER,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "subject_id": "asset-1",
        "layer": "registry",
        "stores_payload_bytes": False,
        "becomes_owner": False,
        "canonical_ownership": False,
        "hosts_payload": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-persistence-trinity-")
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
    return live.store_persistence_trinity(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, subject_id, layer, readable
            FROM live_persistence_trinity
            ORDER BY subject_id, layer
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except trinity_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    subject_id: str = "asset-1",
    layer: str = "registry",
) -> None:
    assert result == {
        "kind": "persistence_trinity",
        "readable": True,
        "stored": False,
        "layer": layer,
        "subject_id": subject_id,
    }
    assert "stores_payload_bytes" not in result
    assert "becomes_owner" not in result
    assert "canonical_ownership" not in result
    assert "hosts_payload" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "trinity-secret" not in rendered
    assert "trinity-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "trinity-secret" not in dumped
    assert "trinity-unstored" not in dumped
    assert "stores_payload_bytes" not in dumped
    assert "becomes_owner" not in dumped
    assert "canonical_ownership" not in dumped
    assert "hosts_payload" not in dumped
    assert "world_canonical" not in dumped
    assert "payload_bytes" not in dumped
    assert "bad_subject" not in dumped
    assert "bad_layer" not in dumped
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
    _refuses(conn, "bad_subject", subject_id="")
    _refuses(conn, "bad_subject", subject_id=None)
    _refuses(conn, "bad_subject", subject_id=1)
    _refuses(conn, "bad_subject", subject_id=b"asset-1")
    _refuses(conn, "bad_layer", layer="chain")
    _refuses(conn, "bad_layer", layer="")
    _refuses(conn, "bad_layer", layer=None)
    _refuses(conn, "bad_layer", layer=1)
    _refuses(conn, "payload_bytes", stores_payload_bytes=True)
    _refuses(conn, "payload_bytes", hosts_payload=True)
    _refuses(conn, "becomes_owner", layer="vault", becomes_owner=True)
    _refuses(conn, "world_canonical", layer="world", canonical_ownership=True)
    _refuses(
        conn,
        "payload_bytes",
        layer="world",
        stores_payload_bytes=True,
    )
    _refuses(conn, "hosts_payload", layer="settlement", hosts_payload=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", stores_payload_bytes=1)
    _refuses(conn, "dishonest_claim", stores_payload_bytes="trinity-secret")
    _refuses(conn, "dishonest_claim", stores_payload_bytes=None)
    _refuses(conn, "dishonest_claim", becomes_owner=1)
    _refuses(conn, "dishonest_claim", becomes_owner="trinity-unstored")
    _refuses(conn, "dishonest_claim", becomes_owner=None)
    _refuses(conn, "dishonest_claim", canonical_ownership=1)
    _refuses(conn, "dishonest_claim", canonical_ownership="trinity-secret")
    _refuses(conn, "dishonest_claim", canonical_ownership=None)
    _refuses(conn, "dishonest_claim", hosts_payload="yes")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="trinity-unstored")
    _refuses(conn, "bad_subject", subject_id="", layer="chain")
    _refuses(conn, "bad_layer", layer="chain", stores_payload_bytes=1)
    _refuses(
        conn,
        "dishonest_claim",
        stores_payload_bytes=1,
        holds_sol=True,
    )
    _refuses(
        conn,
        "payload_bytes",
        stores_payload_bytes=True,
        holds_sol=True,
    )
    _refuses(
        conn,
        "becomes_owner",
        layer="vault",
        becomes_owner=True,
        holds_sol=True,
    )
    _refuses(
        conn,
        "world_canonical",
        layer="world",
        canonical_ownership=True,
        stores_payload_bytes=True,
    )
    _refuses(
        conn,
        "hosts_payload",
        layer="settlement",
        hosts_payload=True,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank = _store(conn, subject_id=" ")
    _quiet(blank, " ")
    vault = _store(
        conn,
        layer="vault",
        stores_payload_bytes=True,
        hosts_payload=True,
        becomes_owner=False,
    )
    _quiet(vault, "asset-1", "vault")
    world = _store(
        conn,
        layer="world",
        canonical_ownership=False,
        stores_payload_bytes=False,
    )
    _quiet(world, "asset-1", "world")
    settlement = _store(
        conn,
        layer="settlement",
        canonical_ownership=True,
        hosts_payload=False,
        stores_payload_bytes=False,
    )
    _quiet(settlement, "asset-1", "settlement")
    other = _store(conn, subject_id="asset-2", layer="registry")
    _quiet(other, "asset-2", "registry")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_persistence_trinity"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_persistence_trinity)")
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
        assert "payload" not in lowered
        assert "byte" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "canonical" not in lowered
        assert "world" not in lowered
        assert "merchant" not in lowered
        assert "destination" not in lowered
        assert "vault" not in lowered
        assert "ref" not in lowered
        assert "sol" not in lowered
        assert "home" not in lowered
        assert "route" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        stores_payload_bytes=False,
        becomes_owner=False,
        canonical_ownership=False,
        hosts_payload=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_persistence_trinity(
        conn,
        subject_id="asset-1",
        layer="registry",
    )
    _quiet(omitted)
    owned = _store(conn, canonical_ownership=True)
    _quiet(owned)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    vault_again = _store(
        conn,
        layer="vault",
        stores_payload_bytes=False,
        hosts_payload=False,
        holds_sol=False,
    )
    _quiet(vault_again, "asset-1", "vault")
    blank_again = _store(conn, subject_id=" ", canonical_ownership=True)
    _quiet(blank_again, " ")
    settlement_again = _store(
        conn,
        layer="settlement",
        canonical_ownership=False,
        hosts_payload=False,
        routes_sol=False,
    )
    _quiet(settlement_again, "asset-1", "settlement")
    world_again = _store(
        conn,
        layer="world",
        stores_payload_bytes=False,
        canonical_ownership=False,
    )
    _quiet(world_again, "asset-1", "world")
    other_again = _store(
        conn,
        subject_id="asset-2",
        layer="registry",
        holds_sol=False,
        writes_balance=False,
    )
    _quiet(other_again, "asset-2", "registry")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_persistence_trinity" in dumped
    assert "persistence_trinity" in dumped
    assert "asset-1" in dumped
    assert "asset-2" in dumped
    assert "registry" in dumped
    assert "vault" in dumped
    assert "world" in dumped
    assert "settlement" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_subject", subject_id="")
    _refuses(conn, "bad_layer", layer="chain")
    _refuses(conn, "payload_bytes", stores_payload_bytes=True)
    _refuses(conn, "becomes_owner", layer="vault", becomes_owner=True)
    _refuses(conn, "world_canonical", layer="world", canonical_ownership=True)
    _refuses(conn, "hosts_payload", layer="settlement", hosts_payload=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", stores_payload_bytes="trinity-secret")
    _refuses(conn, "dishonest_claim", becomes_owner=1)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_persistence_trinity"
    ).fetchone()[0]
    assert count == 0
    assert "trinity-secret" not in before
    assert "trinity-unstored" not in before


def test_a_result_that_is_not_a_trinity_writes_nothing() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "trinity"
        return result

    live.check_persistence_trinity = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_persistence_trinity = original
    assert created["kind"] == "trinity"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_persistence_trinity = missing
    try:
        created = _store(conn)
    finally:
        live.check_persistence_trinity = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_persistence_trinity = noisy
    try:
        created = _store(conn)
    finally:
        live.check_persistence_trinity = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_persistence_trinity = missing
    try:
        created = _store(conn)
    finally:
        live.check_persistence_trinity = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_persistence_trinity = noisy
    try:
        created = _store(conn)
    finally:
        live.check_persistence_trinity = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_persistence_trinity = missing
    try:
        created = _store(conn)
    finally:
        live.check_persistence_trinity = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_persistence_trinity = noisy
    try:
        created = _store(conn)
    finally:
        live.check_persistence_trinity = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_persistence_trinity

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_persistence_trinity = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_persistence_trinity = original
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


def test_a_missing_subject_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["subject_id"]

    _swap(conn, missing)


def test_an_empty_subject_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["subject_id"] = ""

    _swap(conn, empty)


def test_a_subject_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("asset-1",), b"asset-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["subject_id"] = value

        _swap(conn, noisy)


def test_a_missing_layer_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["layer"]

    _swap(conn, missing)


def test_a_layer_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def chain(result: dict[str, object]) -> None:
        result["layer"] = "chain"

    _swap(conn, chain)


def test_a_layer_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("registry",), b"registry"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["layer"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "stores_payload_bytes",
        "becomes_owner",
        "canonical_ownership",
        "hosts_payload",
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
        result["stores_payload_bytes"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_persistence_trinity (
            kind, subject_id, layer, readable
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
    omitted = live.store_persistence_trinity(
        conn,
        subject_id="asset-1",
        layer="registry",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        stores_payload_bytes=False,
        becomes_owner=False,
        canonical_ownership=True,
        hosts_payload=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "trinity-secret" not in before
    assert "trinity-unstored" not in before


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "persistence_trinity",
        "asset-1",
        "registry",
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id=" ")
    _quiet(created, " ")
    again = _store(conn, subject_id=" ", canonical_ownership=True)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_layer_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(
        conn,
        layer="vault",
        stores_payload_bytes=True,
        hosts_payload=True,
    )
    _quiet(created, "asset-1", "vault")
    again = _store(
        conn,
        layer="vault",
        stores_payload_bytes=False,
        hosts_payload=False,
        holds_sol=False,
    )
    _quiet(again, "asset-1", "vault")
    assert _rows(conn) == [ROW, VAULT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id="asset-2", canonical_ownership=False)
    _quiet(created, "asset-2")
    again = _store(conn, subject_id="asset-2", routes_sol=False)
    _quiet(again, "asset-2")
    assert _rows(conn) == [ROW, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_subject_is_the_row() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_id"] = "asset-2"
        return result

    live.check_persistence_trinity = marked
    try:
        seen = _store(conn)
        _quiet(seen, "asset-2")
    finally:
        live.check_persistence_trinity = original
    assert _rows(conn) == [OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_layer_is_the_row() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["layer"] = "world"
        return result

    live.check_persistence_trinity = marked
    try:
        seen = _store(conn)
        _quiet(seen, "asset-1", "world")
    finally:
        live.check_persistence_trinity = original
    assert _rows(conn) == [WORLD]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_persistence_trinity
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "trinity-secret"
        result["note"] = "trinity-unstored"
        result["stores_payload_bytes"] = False
        result["becomes_owner"] = False
        result["canonical_ownership"] = False
        result["hosts_payload"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_persistence_trinity = leaked
    try:
        created = _store(conn)
        other = _store(conn, subject_id="asset-2", layer="vault")
    finally:
        live.check_persistence_trinity = original
    assert created["kind"] == "persistence_trinity"
    assert created["subject_id"] == "asset-1"
    assert created["layer"] == "registry"
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["subject_id"] == "asset-2"
    assert other["layer"] == "vault"
    assert other["stored"] is False
    assert _rows(conn) == [
        ROW,
        (
            "persistence_trinity",
            "asset-2",
            "vault",
            1,
        ),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "persistence_trinity" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_persistence_trinity SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_persistence_trinity")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_persistence_trinity(  # type: ignore[call-arg]
            conn,
            subject_id="asset-1",
            layer="registry",
            body="trinity-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_subject_is_type_error() -> None:
    conn = _private()
    try:
        live.store_persistence_trinity(  # type: ignore[call-arg]
            conn,
            layer="registry",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("subject")
    assert _tables(conn) == []


def test_a_missing_layer_is_type_error() -> None:
    conn = _private()
    try:
        live.store_persistence_trinity(  # type: ignore[call-arg]
            conn,
            subject_id="asset-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("layer")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_persistence_trinity(  # type: ignore[misc]
            conn,
            "asset-1",
            "registry",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_persistence_trinity(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
