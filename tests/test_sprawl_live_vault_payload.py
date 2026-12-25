"""A vault payload is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_vault_payload as live  # noqa: E402
import sprawl_vault_payload as payload_check  # noqa: E402


COLUMNS = [
    "kind",
    "record",
    "durable",
    "drm",
    "readable",
]

ROW = (
    "vault_payload",
    "ownership_claim",
    1,
    0,
    1,
)
INVENTORY = (
    "vault_payload",
    "inventory_record",
    1,
    0,
    1,
)
REFERENCE = (
    "vault_payload",
    "payload_reference",
    1,
    0,
    1,
)
BYTES = (
    "vault_payload",
    "payload_bytes",
    1,
    0,
    1,
)
OPEN = (
    "vault_payload",
    "payload_bytes",
    0,
    0,
    1,
)
STORED = [
    INVENTORY,
    ROW,
    OPEN,
    BYTES,
    REFERENCE,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "record": "ownership_claim",
        "durable": True,
        "hot_forever": False,
        "perfect_drm": False,
        "lineage_routes_sol": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-vault-payload-")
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
    return live.store_vault_payload(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, record, durable, drm, readable
            FROM live_vault_payload
            ORDER BY record, durable
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except payload_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    record: str = "ownership_claim",
    durable: bool = True,
) -> None:
    assert result == {
        "kind": "vault_payload",
        "readable": True,
        "stored": False,
        "drm": False,
        "record": record,
        "durable": durable,
    }
    assert "hot_forever" not in result
    assert "perfect_drm" not in result
    assert "lineage_routes_sol" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "payload-secret" not in rendered
    assert "payload-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "payload-secret" not in dumped
    assert "payload-unstored" not in dumped
    assert "hot_forever" not in dumped
    assert "perfect_drm" not in dumped
    assert "lineage_routes_sol" not in dumped
    assert "not_durable" not in dumped
    assert "bad_record" not in dumped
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
    _refuses(
        conn,
        "bad_record",
        record="",
        hot_forever=1,
    )
    _refuses(conn, "bad_record", record=None)
    _refuses(conn, "bad_record", record=1)
    _refuses(conn, "bad_record", record=b"ownership_claim")
    _refuses(conn, "bad_record", record="chain_proof")
    _refuses(conn, "bad_record", record=" ")
    _refuses(conn, "bad_record", record="Ownership_claim")
    _refuses(conn, "not_durable", record="ownership_claim", durable=False)
    _refuses(conn, "not_durable", record="inventory_record", durable=False)
    _refuses(conn, "not_durable", record="payload_reference", durable=False)
    _refuses(
        conn,
        "not_durable",
        record="ownership_claim",
        durable=False,
        hot_forever=True,
    )
    _refuses(conn, "hot_forever", hot_forever=True)
    _refuses(conn, "perfect_drm", perfect_drm=True)
    _refuses(conn, "routes_sol", lineage_routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", durable=1)
    _refuses(conn, "dishonest_claim", durable="payload-secret")
    _refuses(conn, "dishonest_claim", durable=None)
    _refuses(conn, "dishonest_claim", durable=0)
    _refuses(conn, "dishonest_claim", hot_forever=1)
    _refuses(conn, "dishonest_claim", hot_forever="payload-secret")
    _refuses(conn, "dishonest_claim", perfect_drm="payload-unstored")
    _refuses(conn, "dishonest_claim", perfect_drm=1)
    _refuses(conn, "dishonest_claim", perfect_drm=None)
    _refuses(conn, "dishonest_claim", lineage_routes_sol=0)
    _refuses(conn, "dishonest_claim", lineage_routes_sol=1)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(
        conn,
        "bad_record",
        record="chain_proof",
        hot_forever=True,
    )
    _refuses(
        conn,
        "hot_forever",
        hot_forever=True,
        perfect_drm=True,
    )
    _refuses(
        conn,
        "perfect_drm",
        perfect_drm=True,
        lineage_routes_sol=True,
    )
    _refuses(
        conn,
        "routes_sol",
        lineage_routes_sol=True,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    inventory = _store(conn, record="inventory_record")
    _quiet(inventory, "inventory_record")
    reference = _store(conn, record="payload_reference", hot_forever=False)
    _quiet(reference, "payload_reference")
    stored_bytes = _store(conn, record="payload_bytes", perfect_drm=False)
    _quiet(stored_bytes, "payload_bytes")
    opened = _store(conn, record="payload_bytes", durable=False)
    _quiet(opened, "payload_bytes", False)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_vault_payload"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_vault_payload)")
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
        assert "hot" not in lowered
        assert "forever" not in lowered
        assert "lineage" not in lowered
        assert "perfect" not in lowered
        assert "route" not in lowered
        assert "merchant" not in lowered
        assert "destination" not in lowered
        assert "vault" not in lowered
        assert "ref" not in lowered
        assert "sol" not in lowered
        assert "home" not in lowered
        assert "claim" not in lowered
        assert "ownership" not in lowered
        assert "inventory" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        hot_forever=False,
        perfect_drm=False,
        lineage_routes_sol=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_vault_payload(
        conn,
        record="ownership_claim",
    )
    _quiet(omitted)
    same_durable = _store(conn, durable=True, perfect_drm=False)
    _quiet(same_durable)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(
        conn,
        record="payload_bytes",
        durable=False,
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "payload_bytes", False)
    inventory_again = _store(
        conn,
        record="inventory_record",
        durable=True,
        lineage_routes_sol=False,
    )
    _quiet(inventory_again, "inventory_record")
    bytes_again = _store(
        conn,
        record="payload_bytes",
        durable=True,
        hot_forever=False,
    )
    _quiet(bytes_again, "payload_bytes")
    reference_again = _store(
        conn,
        record="payload_reference",
        perfect_drm=False,
    )
    _quiet(reference_again, "payload_reference")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_vault_payload" in dumped
    assert "vault_payload" in dumped
    assert "ownership_claim" in dumped
    assert "inventory_record" in dumped
    assert "payload_reference" in dumped
    assert "payload_bytes" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_record", record="")
    _refuses(conn, "bad_record", record=" ")
    _refuses(conn, "not_durable", record="ownership_claim", durable=False)
    _refuses(conn, "not_durable", record="inventory_record", durable=False)
    _refuses(conn, "not_durable", record="payload_reference", durable=False)
    _refuses(conn, "hot_forever", hot_forever=True)
    _refuses(conn, "perfect_drm", perfect_drm=True)
    _refuses(conn, "routes_sol", lineage_routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", durable="payload-secret")
    _refuses(conn, "dishonest_claim", perfect_drm="payload-unstored")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_vault_payload").fetchone()[0]
    assert count == 0
    assert "payload-secret" not in before
    assert "payload-unstored" not in before


def test_a_result_that_is_not_a_payload_writes_nothing() -> None:
    original = live.check_vault_payload
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "payload"
        return result

    live.check_vault_payload = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_vault_payload = original
    assert created["kind"] == "payload"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_vault_payload
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_vault_payload = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_payload = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_vault_payload
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_vault_payload = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_payload = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_vault_payload
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_vault_payload = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_payload = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_payload
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_vault_payload = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_payload = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_vault_payload
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_vault_payload = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_payload = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_payload
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_vault_payload = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_payload = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_vault_payload

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_vault_payload = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_vault_payload = original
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


def test_a_missing_record_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["record"]

    _swap(conn, missing)


def test_an_empty_record_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["record"] = ""

    _swap(conn, empty)


def test_a_whitespace_record_is_history_rewrite() -> None:
    conn = _private()

    def blank(result: dict[str, object]) -> None:
        result["record"] = " "

    _swap(conn, blank)


def test_a_record_that_is_not_a_member_is_history_rewrite() -> None:
    for bad in ("chain_proof", "", "Ownership_claim", " "):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["record"] = value

        _swap(conn, noisy)


def test_a_record_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("ownership_claim",), b"ownership_claim"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["record"] = value

        _swap(conn, noisy)


def test_a_missing_durable_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["durable"]

    _swap(conn, missing)


def test_a_durable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["durable"] = value

        _swap(conn, noisy)


def test_a_missing_drm_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["drm"]

    _swap(conn, missing)


def test_a_true_drm_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["drm"] = True

    _swap(conn, marked)


def test_a_drm_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["drm"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "hot_forever",
        "perfect_drm",
        "lineage_routes_sol",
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
        result["hot_forever"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_vault_payload (
            kind, record, durable, drm, readable
        ) VALUES (?, ?, ?, ?, ?)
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
    omitted = live.store_vault_payload(
        conn,
        record="ownership_claim",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        hot_forever=False,
        perfect_drm=False,
        lineage_routes_sol=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "payload-secret" not in before
    assert "payload-unstored" not in before


def test_a_different_drm_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_payload",
        "ownership_claim",
        1,
        1,
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_payload",
        "ownership_claim",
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


def test_a_different_record_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, record="inventory_record")
    _quiet(created, "inventory_record")
    again = _store(
        conn,
        record="inventory_record",
        durable=True,
        hot_forever=False,
        holds_sol=False,
    )
    _quiet(again, "inventory_record")
    assert _rows(conn) == [INVENTORY, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_durable_bit_is_another_row() -> None:
    conn = _private()
    _plant(conn, BYTES)
    created = _store(conn, record="payload_bytes", durable=False)
    _quiet(created, "payload_bytes", False)
    again = _store(
        conn,
        record="payload_bytes",
        durable=False,
        perfect_drm=False,
        lineage_routes_sol=False,
        holds_sol=False,
    )
    _quiet(again, "payload_bytes", False)
    assert _rows(conn) == [OPEN, BYTES]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_record_is_the_row() -> None:
    original = live.check_vault_payload
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["record"] = "inventory_record"
        return result

    live.check_vault_payload = marked
    try:
        seen = _store(conn)
        _quiet(seen, "inventory_record")
    finally:
        live.check_vault_payload = original
    assert _rows(conn) == [INVENTORY]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_durable_bit_is_the_row() -> None:
    original = live.check_vault_payload
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["durable"] = False
        return result

    live.check_vault_payload = marked
    try:
        seen = _store(conn, record="payload_bytes")
        _quiet(seen, "payload_bytes", False)
    finally:
        live.check_vault_payload = original
    assert _rows(conn) == [OPEN]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_vault_payload
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "payload-secret"
        result["note"] = "payload-unstored"
        result["hot_forever"] = False
        result["perfect_drm"] = False
        result["lineage_routes_sol"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_vault_payload = leaked
    try:
        created = _store(conn)
        other = _store(
            conn,
            record="payload_bytes",
            durable=False,
        )
    finally:
        live.check_vault_payload = original
    assert created["kind"] == "vault_payload"
    assert created["record"] == "ownership_claim"
    assert created["durable"] is True
    assert created["drm"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["record"] == "payload_bytes"
    assert other["durable"] is False
    assert other["drm"] is False
    assert other["stored"] is False
    assert _rows(conn) == [ROW, OPEN]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "vault_payload" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_vault_payload SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_vault_payload")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_vault_payload(  # type: ignore[call-arg]
            conn,
            record="ownership_claim",
            body="payload-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_record_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_payload(conn, durable=True)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("record")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_payload(  # type: ignore[misc]
            conn,
            "ownership_claim",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_payload(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
