"""A vault delivery is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_vault_delivery as live  # noqa: E402
import sprawl_vault_delivery as delivery_check  # noqa: E402


COLUMNS = [
    "kind",
    "item_id",
    "mode",
    "settles_sol",
    "readable",
]

ROW = (
    "vault_delivery",
    "item-1",
    "payload_delivered",
    0,
    1,
)
BLANK_ITEM = (
    "vault_delivery",
    " ",
    "payload_delivered",
    0,
    1,
)
STREAM = (
    "vault_delivery",
    "item-1",
    "payload_streamed",
    0,
    1,
)
OTHER_ITEM = (
    "vault_delivery",
    "item-2",
    "payload_delivered",
    0,
    1,
)
FAR = (
    "vault_delivery",
    "item-3",
    "payload_streamed",
    0,
    1,
)
STORED = [
    BLANK_ITEM,
    ROW,
    STREAM,
    OTHER_ITEM,
    FAR,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "mode": "payload_delivered",
        "buyer_vault": True,
        "temporary_custody": False,
        "bytes_migrate": False,
        "entitlement": False,
        "merchant_forever": False,
        "settles_sol": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-vault-delivery-")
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
    return live.store_vault_delivery(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, item_id, mode, settles_sol, readable
            FROM live_vault_delivery
            ORDER BY item_id, mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except delivery_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    item_id: str = "item-1",
    mode: str = "payload_delivered",
) -> None:
    assert result == {
        "kind": "vault_delivery",
        "readable": True,
        "stored": False,
        "settles_sol": False,
        "mode": mode,
        "item_id": item_id,
    }
    assert "merchant_forever" not in result
    assert "buyer_vault" not in result
    assert "temporary_custody" not in result
    assert "bytes_migrate" not in result
    assert "entitlement" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "delivery-secret" not in rendered
    assert "delivery-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "delivery-secret" not in dumped
    assert "delivery-unstored" not in dumped
    assert "merchant_forever" not in dumped
    assert "buyer_vault" not in dumped
    assert "temporary_custody" not in dumped
    assert "bytes_migrate" not in dumped
    assert "entitlement" not in dumped
    assert "streamed_bytes" not in dumped
    assert "no_destination" not in dumped
    assert "no_entitlement" not in dumped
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
        "bad_item",
        item_id="",
        mode="",
        merchant_forever=1,
    )
    _refuses(conn, "bad_item", item_id=None)
    _refuses(conn, "bad_item", item_id=1)
    _refuses(conn, "bad_item", item_id=b"item-1")
    _refuses(conn, "bad_mode", mode="")
    _refuses(conn, "bad_mode", mode=None)
    _refuses(conn, "bad_mode", mode=1)
    _refuses(conn, "bad_mode", mode="handoff")
    _refuses(conn, "bad_mode", mode="Payload_delivered")
    _refuses(conn, "bad_mode", mode=" ")
    _refuses(conn, "bad_mode", mode="", merchant_forever=True)
    _refuses(conn, "merchant_forever", merchant_forever=True)
    _refuses(conn, "settles_sol", settles_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "no_destination", buyer_vault=False)
    _refuses(conn, "no_entitlement", mode="payload_streamed")
    _refuses(
        conn,
        "streamed_bytes",
        mode="payload_streamed",
        entitlement=True,
        bytes_migrate=True,
    )
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", merchant_forever="delivery-secret")
    _refuses(conn, "dishonest_claim", settles_sol="delivery-unstored")
    _refuses(conn, "dishonest_claim", buyer_vault=None)
    _refuses(conn, "dishonest_claim", temporary_custody=0)
    _refuses(conn, "dishonest_claim", bytes_migrate="yes")
    _refuses(conn, "dishonest_claim", entitlement=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(
        conn,
        "merchant_forever",
        merchant_forever=True,
        settles_sol=True,
    )
    _refuses(conn, "settles_sol", settles_sol=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(
        conn,
        "no_entitlement",
        mode="payload_streamed",
        entitlement=False,
        bytes_migrate=True,
    )


def _record_each(conn: sqlite3.Connection) -> None:
    blank = _store(conn, item_id=" ")
    _quiet(blank, " ")
    streamed = _store(
        conn,
        mode="payload_streamed",
        entitlement=True,
        bytes_migrate=False,
    )
    _quiet(streamed, mode="payload_streamed")
    other = _store(
        conn,
        item_id="item-2",
        buyer_vault=False,
        temporary_custody=True,
    )
    _quiet(other, "item-2")
    far = _store(
        conn,
        item_id="item-3",
        mode="payload_streamed",
        entitlement=True,
    )
    _quiet(far, "item-3", "payload_streamed")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_vault_delivery"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_vault_delivery)")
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
        assert "buyer" not in lowered
        assert "custody" not in lowered
        assert "entitlement" not in lowered
        assert "merchant" not in lowered
        assert "forever" not in lowered
        assert "migrate" not in lowered
        assert "destination" not in lowered
        assert "home" not in lowered
        assert "owner" not in lowered
        assert "vault" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        merchant_forever=False,
        settles_sol=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    custody = _store(conn, buyer_vault=False, temporary_custody=True)
    _quiet(custody)
    migrated = _store(conn, bytes_migrate=True)
    _quiet(migrated)
    both = _store(conn, buyer_vault=True, temporary_custody=True)
    _quiet(both)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(
        conn,
        item_id="item-3",
        mode="payload_streamed",
        entitlement=True,
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "item-3", "payload_streamed")
    blank_again = _store(conn, item_id=" ", merchant_forever=False)
    _quiet(blank_again, " ")
    stream_again = _store(
        conn,
        mode="payload_streamed",
        entitlement=True,
        buyer_vault=True,
        settles_sol=False,
    )
    _quiet(stream_again, mode="payload_streamed")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_vault_delivery" in dumped
    assert "vault_delivery" in dumped
    assert "item-1" in dumped
    assert "item-2" in dumped
    assert "item-3" in dumped
    assert "payload_delivered" in dumped
    assert "payload_streamed" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_item", item_id="")
    _refuses(conn, "bad_mode", mode="handoff")
    _refuses(conn, "merchant_forever", merchant_forever=True)
    _refuses(conn, "settles_sol", settles_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "no_destination", buyer_vault=False, temporary_custody=False)
    _refuses(conn, "no_entitlement", mode="payload_streamed", entitlement=False)
    _refuses(
        conn,
        "streamed_bytes",
        mode="payload_streamed",
        entitlement=True,
        bytes_migrate=True,
    )
    _refuses(conn, "dishonest_claim", merchant_forever="delivery-secret")
    _refuses(conn, "dishonest_claim", settles_sol="delivery-unstored")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_vault_delivery").fetchone()[0]
    assert count == 0
    assert "delivery-secret" not in before
    assert "delivery-unstored" not in before


def test_a_result_that_is_not_a_delivery_writes_nothing() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "delivery"
        return result

    live.check_vault_delivery = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_vault_delivery = original
    assert created["kind"] == "delivery"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_vault_delivery = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_delivery = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_vault_delivery = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_delivery = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_vault_delivery = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_delivery = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_vault_delivery = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_delivery = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_vault_delivery = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_delivery = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_vault_delivery = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_delivery = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_vault_delivery

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_vault_delivery = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_vault_delivery = original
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


def test_a_missing_item_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["item_id"]

    _swap(conn, missing)


def test_an_empty_item_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["item_id"] = ""

    _swap(conn, empty)


def test_an_item_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("item-1",), b"item-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["item_id"] = value

        _swap(conn, noisy)


def test_a_missing_mode_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["mode"]

    _swap(conn, missing)


def test_an_empty_mode_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["mode"] = ""

    _swap(conn, empty)


def test_a_mode_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("payload_delivered",), b"payload_delivered"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["mode"] = value

        _swap(conn, noisy)


def test_a_mode_that_is_not_cataloged_is_history_rewrite() -> None:
    for bad in ("handoff", "Payload_delivered", "payload", " "):
        conn = _private()

        def named(result: dict[str, object], value: str = bad) -> None:
            result["mode"] = value

        _swap(conn, named)


def test_a_missing_settles_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["settles_sol"]

    _swap(conn, missing)


def test_a_true_settles_bit_is_history_rewrite() -> None:
    conn = _private()

    def settles(result: dict[str, object]) -> None:
        result["settles_sol"] = True

    _swap(conn, settles)


def test_a_settles_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["settles_sol"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "merchant_forever",
        "buyer_vault",
        "temporary_custody",
        "bytes_migrate",
        "entitlement",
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
        result["buyer_vault"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_vault_delivery (
            kind, item_id, mode, settles_sol, readable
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
    custody = _store(conn, buyer_vault=False, temporary_custody=True)
    _quiet(custody)
    migrated = _store(conn, bytes_migrate=True, entitlement=True)
    _quiet(migrated)
    explicit = _store(
        conn,
        merchant_forever=False,
        settles_sol=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "delivery-secret" not in before
    assert "delivery-unstored" not in before


def test_a_different_settles_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_delivery",
        "item-1",
        "payload_delivered",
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
        "vault_delivery",
        "item-1",
        "payload_delivered",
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


def test_a_whitespace_item_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, item_id=" ")
    _quiet(created, " ")
    again = _store(conn, item_id=" ", holds_sol=False)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK_ITEM, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_mode_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, mode="payload_streamed", entitlement=True)
    _quiet(created, mode="payload_streamed")
    again = _store(
        conn,
        mode="payload_streamed",
        entitlement=True,
        buyer_vault=False,
        settles_sol=False,
    )
    _quiet(again, mode="payload_streamed")
    assert _rows(conn) == [ROW, STREAM]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_item_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(
        conn,
        item_id="item-2",
        buyer_vault=False,
        temporary_custody=True,
    )
    _quiet(created, "item-2")
    again = _store(conn, item_id="item-2", bytes_migrate=True)
    _quiet(again, "item-2")
    assert _rows(conn) == [ROW, OTHER_ITEM]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_item_is_the_row() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["item_id"] = "item-2"
        return result

    live.check_vault_delivery = marked
    try:
        seen = _store(conn)
        _quiet(seen, "item-2")
    finally:
        live.check_vault_delivery = original
    assert _rows(conn) == [OTHER_ITEM]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_mode_is_the_row() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["mode"] = "payload_streamed"
        return result

    live.check_vault_delivery = marked
    try:
        seen = _store(conn)
        _quiet(seen, mode="payload_streamed")
    finally:
        live.check_vault_delivery = original
    assert _rows(conn) == [STREAM]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_vault_delivery
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "delivery-secret"
        result["note"] = "delivery-unstored"
        result["merchant_forever"] = False
        result["buyer_vault"] = False
        result["temporary_custody"] = False
        result["bytes_migrate"] = False
        result["entitlement"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_vault_delivery = leaked
    try:
        created = _store(conn)
        other = _store(
            conn,
            item_id="item-3",
            mode="payload_streamed",
            entitlement=True,
        )
    finally:
        live.check_vault_delivery = original
    assert created["kind"] == "vault_delivery"
    assert created["item_id"] == "item-1"
    assert created["mode"] == "payload_delivered"
    assert created["settles_sol"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["item_id"] == "item-3"
    assert other["mode"] == "payload_streamed"
    assert other["settles_sol"] is False
    assert other["stored"] is False
    assert _rows(conn) == [ROW, FAR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "vault_delivery" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_vault_delivery SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_vault_delivery")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_vault_delivery(  # type: ignore[call-arg]
            conn,
            item_id="item-1",
            mode="payload_delivered",
            body="delivery-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_item_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_delivery(  # type: ignore[call-arg]
            conn,
            mode="payload_delivered",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("item")
    assert _tables(conn) == []


def test_a_missing_mode_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_delivery(  # type: ignore[call-arg]
            conn,
            item_id="item-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("mode")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_delivery(  # type: ignore[misc]
            conn,
            "item-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_delivery(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
