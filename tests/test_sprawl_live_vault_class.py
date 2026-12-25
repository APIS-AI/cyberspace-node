"""A vault class is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_vault_class as class_check  # noqa: E402
import sprawl_live_vault_class as live  # noqa: E402


COLUMNS = [
    "kind",
    "vault_id",
    "vault_class",
    "owner",
    "readable",
]

ROW = (
    "vault_class",
    "vault-1",
    "private",
    0,
    1,
)
BLANK_VAULT = (
    "vault_class",
    " ",
    "private",
    0,
    1,
)
MERCHANT = (
    "vault_class",
    "vault-1",
    "merchant",
    0,
    1,
)
PUBLIC = (
    "vault_class",
    "vault-1",
    "public_commercial",
    0,
    1,
)
OTHER_VAULT = (
    "vault_class",
    "vault-2",
    "private",
    0,
    1,
)
PARTNER = (
    "vault_class",
    "vault-3",
    "partner",
    0,
    1,
)
STORED = [
    BLANK_VAULT,
    MERCHANT,
    ROW,
    PUBLIC,
    OTHER_VAULT,
    PARTNER,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "vault_id": "vault-1",
        "vault_class": "private",
        "forever_after_sale": False,
        "becomes_owner": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-vault-class-")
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
    return live.store_vault_class(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, vault_id, vault_class, owner, readable
            FROM live_vault_class
            ORDER BY vault_id, vault_class
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except class_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    vault_id: str = "vault-1",
    vault_class: str = "private",
) -> None:
    assert result == {
        "kind": "vault_class",
        "readable": True,
        "stored": False,
        "owner": False,
        "vault_class": vault_class,
        "vault_id": vault_id,
    }
    assert "forever_after_sale" not in result
    assert "becomes_owner" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "vault-class-secret" not in rendered
    assert "vault-class-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "vault-class-secret" not in dumped
    assert "vault-class-unstored" not in dumped
    assert "forever_after_sale" not in dumped
    assert "merchant_forever" not in dumped
    assert "becomes_owner" not in dumped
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
    _refuses(conn, "bad_vault", vault_id="", vault_class="", forever_after_sale=1)
    _refuses(conn, "bad_vault", vault_id=None)
    _refuses(conn, "bad_vault", vault_id=1)
    _refuses(conn, "bad_vault", vault_id=b"vault-1")
    _refuses(conn, "bad_class", vault_class="")
    _refuses(conn, "bad_class", vault_class=None)
    _refuses(conn, "bad_class", vault_class=1)
    _refuses(conn, "bad_class", vault_class="custodial")
    _refuses(conn, "bad_class", vault_class="Private")
    _refuses(conn, "bad_class", vault_class="MERCHANT")
    _refuses(conn, "bad_class", vault_class="public")
    _refuses(conn, "bad_class", vault_class=" ")
    _refuses(conn, "bad_class", vault_class="", forever_after_sale=True)
    _refuses(conn, "dishonest_claim", forever_after_sale=1)
    _refuses(conn, "dishonest_claim", forever_after_sale="vault-class-secret")
    _refuses(conn, "dishonest_claim", forever_after_sale=None)
    _refuses(conn, "dishonest_claim", becomes_owner="vault-class-unstored")
    _refuses(conn, "dishonest_claim", becomes_owner=0)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(
        conn,
        "merchant_forever",
        forever_after_sale=True,
        becomes_owner=True,
    )
    _refuses(
        conn,
        "merchant_forever",
        vault_class="merchant",
        forever_after_sale=True,
    )
    _refuses(conn, "becomes_owner", becomes_owner=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank = _store(conn, vault_id=" ")
    _quiet(blank, " ")
    merchant = _store(conn, vault_class="merchant")
    _quiet(merchant, vault_class="merchant")
    public = _store(conn, vault_class="public_commercial")
    _quiet(public, vault_class="public_commercial")
    other = _store(conn, vault_id="vault-2")
    _quiet(other, "vault-2")
    partner = _store(conn, vault_id="vault-3", vault_class="partner")
    _quiet(partner, "vault-3", "partner")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_vault_class"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_vault_class)")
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
        assert "forever" not in lowered
        assert "sale" not in lowered
        assert "home" not in lowered
        assert "role" not in lowered
        assert "path" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        forever_after_sale=False,
        becomes_owner=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(
        conn,
        vault_id="vault-3",
        vault_class="partner",
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "vault-3", "partner")
    blank_again = _store(conn, vault_id=" ", forever_after_sale=False)
    _quiet(blank_again, " ")
    merchant_again = _store(conn, vault_class="merchant", becomes_owner=False)
    _quiet(merchant_again, vault_class="merchant")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_vault_class" in dumped
    assert "vault_class" in dumped
    assert "vault-1" in dumped
    assert "vault-2" in dumped
    assert "vault-3" in dumped
    assert "private" in dumped
    assert "merchant" in dumped
    assert "public_commercial" in dumped
    assert "partner" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_vault", vault_id="")
    _refuses(conn, "bad_class", vault_class="custodial")
    _refuses(conn, "merchant_forever", forever_after_sale=True)
    _refuses(conn, "becomes_owner", becomes_owner=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", forever_after_sale="vault-class-secret")
    _refuses(conn, "dishonest_claim", becomes_owner="vault-class-unstored")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_vault_class").fetchone()[0]
    assert count == 0
    assert "vault-class-secret" not in before
    assert "vault-class-unstored" not in before


def test_a_result_that_is_not_a_class_writes_nothing() -> None:
    original = live.check_vault_class
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "class"
        return result

    live.check_vault_class = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_vault_class = original
    assert created["kind"] == "class"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_vault_class
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_vault_class = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_class = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_vault_class
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_vault_class = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_class = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_vault_class
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_vault_class = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_class = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_class
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_vault_class = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_class = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_vault_class
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_vault_class = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_class = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_class
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_vault_class = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_class = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_vault_class

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_vault_class = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_vault_class = original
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


def test_a_missing_vault_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["vault_id"]

    _swap(conn, missing)


def test_an_empty_vault_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["vault_id"] = ""

    _swap(conn, empty)


def test_a_vault_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("vault-1",), b"vault-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["vault_id"] = value

        _swap(conn, noisy)


def test_a_missing_vault_before_a_true_owner_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["vault_id"]
        result["owner"] = True

    _swap(conn, missing)


def test_a_missing_class_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["vault_class"]

    _swap(conn, missing)


def test_an_empty_class_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["vault_class"] = ""

    _swap(conn, empty)


def test_a_class_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("private",), b"private"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["vault_class"] = value

        _swap(conn, noisy)


def test_a_class_that_is_not_cataloged_is_history_rewrite() -> None:
    for bad in ("custodial", "Private", "MERCHANT", "public", " "):
        conn = _private()

        def named(result: dict[str, object], value: str = bad) -> None:
            result["vault_class"] = value

        _swap(conn, named)


def test_a_missing_owner_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["owner"]

    _swap(conn, missing)


def test_a_true_owner_bit_is_history_rewrite() -> None:
    conn = _private()

    def owned(result: dict[str, object]) -> None:
        result["owner"] = True

    _swap(conn, owned)


def test_an_owner_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["owner"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "forever_after_sale",
        "becomes_owner",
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
        result["forever_after_sale"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_vault_class (
            kind, vault_id, vault_class, owner, readable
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
    explicit = _store(
        conn,
        forever_after_sale=False,
        becomes_owner=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "vault-class-secret" not in before
    assert "vault-class-unstored" not in before


def test_a_different_owner_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_class",
        "vault-1",
        "private",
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
        "vault_class",
        "vault-1",
        "private",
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


def test_a_whitespace_vault_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, vault_id=" ")
    _quiet(created, " ")
    again = _store(conn, vault_id=" ", holds_sol=False)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK_VAULT, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_class_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, vault_class="merchant")
    _quiet(created, vault_class="merchant")
    again = _store(conn, vault_class="merchant", forever_after_sale=False)
    _quiet(again, vault_class="merchant")
    assert _rows(conn) == [MERCHANT, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_vault_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, vault_id="vault-2")
    _quiet(created, "vault-2")
    again = _store(conn, vault_id="vault-2", becomes_owner=False)
    _quiet(again, "vault-2")
    assert _rows(conn) == [ROW, OTHER_VAULT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_vault_is_the_row() -> None:
    original = live.check_vault_class
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["vault_id"] = "vault-2"
        return result

    live.check_vault_class = marked
    try:
        seen = _store(conn)
        _quiet(seen, "vault-2")
    finally:
        live.check_vault_class = original
    assert _rows(conn) == [OTHER_VAULT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_class_is_the_row() -> None:
    original = live.check_vault_class
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["vault_class"] = "merchant"
        return result

    live.check_vault_class = marked
    try:
        seen = _store(conn)
        _quiet(seen, vault_class="merchant")
    finally:
        live.check_vault_class = original
    assert _rows(conn) == [MERCHANT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_vault_class
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "vault-class-secret"
        result["note"] = "vault-class-unstored"
        result["forever_after_sale"] = False
        result["becomes_owner"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_vault_class = leaked
    try:
        created = _store(conn)
        other = _store(conn, vault_id="vault-2")
    finally:
        live.check_vault_class = original
    assert created["kind"] == "vault_class"
    assert created["vault_id"] == "vault-1"
    assert created["vault_class"] == "private"
    assert created["owner"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["vault_id"] == "vault-2"
    assert other["owner"] is False
    assert other["stored"] is False
    assert _rows(conn) == [ROW, OTHER_VAULT]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "vault_class" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_vault_class SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_vault_class")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_vault_class(  # type: ignore[call-arg]
            conn,
            vault_id="vault-1",
            vault_class="private",
            body="vault-class-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_vault_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_class(  # type: ignore[call-arg]
            conn,
            vault_class="private",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("vault")
    assert _tables(conn) == []


def test_a_missing_class_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_class(  # type: ignore[call-arg]
            conn,
            vault_id="vault-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("class")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_class(  # type: ignore[misc]
            conn,
            "vault-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_class(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
