"""A vault provider is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_vault_provider as live  # noqa: E402
import sprawl_vault_provider as provider_check  # noqa: E402


COLUMNS = [
    "kind",
    "provider_id",
    "explicit_custody",
    "owner",
    "readable",
]

ROW = (
    "vault_provider",
    "provider-1",
    0,
    0,
    1,
)
BLANK_PROVIDER = (
    "vault_provider",
    " ",
    0,
    0,
    1,
)
CUSTODY = (
    "vault_provider",
    "provider-1",
    1,
    0,
    1,
)
OTHER_PROVIDER = (
    "vault_provider",
    "provider-2",
    0,
    0,
    1,
)
FAR = (
    "vault_provider",
    "provider-3",
    1,
    0,
    1,
)
STORED = [
    BLANK_PROVIDER,
    ROW,
    CUSTODY,
    OTHER_PROVIDER,
    FAR,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "provider_id": "provider-1",
        "hosts_payload": True,
        "explicit_custody": False,
        "becomes_owner": False,
        "transfers_without_authority": False,
        "erases_history": False,
        "remints": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-vault-provider-")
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
    return live.store_vault_provider(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, provider_id, explicit_custody, owner, readable
            FROM live_vault_provider
            ORDER BY provider_id, explicit_custody
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except provider_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    provider_id: str = "provider-1",
    explicit_custody: bool = False,
) -> None:
    assert result == {
        "kind": "vault_provider",
        "readable": True,
        "stored": False,
        "owner": False,
        "provider_id": provider_id,
        "explicit_custody": explicit_custody,
    }
    assert "hosts_payload" not in result
    assert "becomes_owner" not in result
    assert "transfers_without_authority" not in result
    assert "erases_history" not in result
    assert "remints" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "provider-secret" not in rendered
    assert "provider-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "provider-secret" not in dumped
    assert "provider-unstored" not in dumped
    assert "hosts_payload" not in dumped
    assert "becomes_owner" not in dumped
    assert "transfers_without_authority" not in dumped
    assert "erases_history" not in dumped
    assert "remints" not in dumped
    assert "unauthorized_transfer" not in dumped
    assert "silent_erase" not in dumped
    assert "remint" not in dumped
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
        "bad_provider",
        provider_id="",
        hosts_payload=1,
    )
    _refuses(conn, "bad_provider", provider_id=None)
    _refuses(conn, "bad_provider", provider_id=1)
    _refuses(conn, "bad_provider", provider_id=b"provider-1")
    _refuses(conn, "becomes_owner", becomes_owner=True)
    _refuses(conn, "unauthorized_transfer", transfers_without_authority=True)
    _refuses(conn, "silent_erase", erases_history=True)
    _refuses(conn, "remint", remints=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", hosts_payload=1)
    _refuses(conn, "dishonest_claim", hosts_payload="provider-secret")
    _refuses(conn, "dishonest_claim", explicit_custody="provider-unstored")
    _refuses(conn, "dishonest_claim", explicit_custody=1)
    _refuses(conn, "dishonest_claim", explicit_custody=None)
    _refuses(conn, "dishonest_claim", becomes_owner=1)
    _refuses(conn, "dishonest_claim", transfers_without_authority=0)
    _refuses(conn, "dishonest_claim", erases_history="yes")
    _refuses(conn, "dishonest_claim", remints=None)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(
        conn,
        "dishonest_claim",
        hosts_payload=1,
        becomes_owner=True,
    )
    _refuses(
        conn,
        "becomes_owner",
        becomes_owner=True,
        transfers_without_authority=True,
    )
    _refuses(
        conn,
        "unauthorized_transfer",
        transfers_without_authority=True,
        erases_history=True,
    )
    _refuses(conn, "silent_erase", erases_history=True, remints=True)
    _refuses(conn, "remint", remints=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank = _store(conn, provider_id=" ")
    _quiet(blank, " ")
    custody = _store(
        conn,
        explicit_custody=True,
        hosts_payload=False,
    )
    _quiet(custody, explicit_custody=True)
    other = _store(conn, provider_id="provider-2", hosts_payload=False)
    _quiet(other, "provider-2")
    far = _store(
        conn,
        provider_id="provider-3",
        explicit_custody=True,
        hosts_payload=False,
    )
    _quiet(far, "provider-3", True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_vault_provider"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_vault_provider)")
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
        assert "erase" not in lowered
        assert "remint" not in lowered
        assert "authority" not in lowered
        assert "history" not in lowered
        assert "merchant" not in lowered
        assert "forever" not in lowered
        assert "destination" not in lowered
        assert "home" not in lowered
        assert "vault" not in lowered
        assert "ref" not in lowered
        assert "sol" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        becomes_owner=False,
        transfers_without_authority=False,
        erases_history=False,
        remints=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    hosted = _store(conn, hosts_payload=False)
    _quiet(hosted)
    bare = _store(conn, hosts_payload=True, explicit_custody=False)
    _quiet(bare)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(
        conn,
        provider_id="provider-3",
        explicit_custody=True,
        hosts_payload=True,
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "provider-3", True)
    blank_again = _store(conn, provider_id=" ", hosts_payload=False)
    _quiet(blank_again, " ")
    custody_again = _store(
        conn,
        explicit_custody=True,
        hosts_payload=True,
        becomes_owner=False,
    )
    _quiet(custody_again, explicit_custody=True)
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_vault_provider" in dumped
    assert "vault_provider" in dumped
    assert "provider-1" in dumped
    assert "provider-2" in dumped
    assert "provider-3" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_provider", provider_id="")
    _refuses(conn, "becomes_owner", becomes_owner=True)
    _refuses(conn, "unauthorized_transfer", transfers_without_authority=True)
    _refuses(conn, "silent_erase", erases_history=True)
    _refuses(conn, "remint", remints=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", hosts_payload="provider-secret")
    _refuses(conn, "dishonest_claim", explicit_custody="provider-unstored")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_vault_provider").fetchone()[0]
    assert count == 0
    assert "provider-secret" not in before
    assert "provider-unstored" not in before


def test_a_result_that_is_not_a_provider_writes_nothing() -> None:
    original = live.check_vault_provider
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "provider"
        return result

    live.check_vault_provider = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_vault_provider = original
    assert created["kind"] == "provider"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_vault_provider
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_vault_provider = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_provider = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_vault_provider
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_vault_provider = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_provider = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_vault_provider
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_vault_provider = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_provider = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_provider
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_vault_provider = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_provider = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_vault_provider
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_vault_provider = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_provider = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_provider
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_vault_provider = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_provider = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_vault_provider

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_vault_provider = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_vault_provider = original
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


def test_a_missing_provider_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["provider_id"]

    _swap(conn, missing)


def test_an_empty_provider_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["provider_id"] = ""

    _swap(conn, empty)


def test_a_provider_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("provider-1",), b"provider-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["provider_id"] = value

        _swap(conn, noisy)


def test_a_missing_custody_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["explicit_custody"]

    _swap(conn, missing)


def test_a_custody_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["explicit_custody"] = value

        _swap(conn, noisy)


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
        "hosts_payload",
        "becomes_owner",
        "transfers_without_authority",
        "erases_history",
        "remints",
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
        result["hosts_payload"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_vault_provider (
            kind, provider_id, explicit_custody, owner, readable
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
    hosted = _store(conn, hosts_payload=False)
    _quiet(hosted)
    explicit = _store(
        conn,
        becomes_owner=False,
        transfers_without_authority=False,
        erases_history=False,
        remints=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "provider-secret" not in before
    assert "provider-unstored" not in before


def test_a_different_owner_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_provider",
        "provider-1",
        0,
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
        "vault_provider",
        "provider-1",
        0,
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


def test_a_whitespace_provider_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, provider_id=" ")
    _quiet(created, " ")
    again = _store(conn, provider_id=" ", hosts_payload=False)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK_PROVIDER, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_custody_bit_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, explicit_custody=True, hosts_payload=False)
    _quiet(created, explicit_custody=True)
    again = _store(
        conn,
        explicit_custody=True,
        hosts_payload=True,
        becomes_owner=False,
        holds_sol=False,
    )
    _quiet(again, explicit_custody=True)
    assert _rows(conn) == [ROW, CUSTODY]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_provider_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, provider_id="provider-2", hosts_payload=False)
    _quiet(created, "provider-2")
    again = _store(conn, provider_id="provider-2", remints=False)
    _quiet(again, "provider-2")
    assert _rows(conn) == [ROW, OTHER_PROVIDER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_provider_is_the_row() -> None:
    original = live.check_vault_provider
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["provider_id"] = "provider-2"
        return result

    live.check_vault_provider = marked
    try:
        seen = _store(conn)
        _quiet(seen, "provider-2")
    finally:
        live.check_vault_provider = original
    assert _rows(conn) == [OTHER_PROVIDER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_custody_bit_is_the_row() -> None:
    original = live.check_vault_provider
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["explicit_custody"] = True
        return result

    live.check_vault_provider = marked
    try:
        seen = _store(conn)
        _quiet(seen, explicit_custody=True)
    finally:
        live.check_vault_provider = original
    assert _rows(conn) == [CUSTODY]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_vault_provider
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "provider-secret"
        result["note"] = "provider-unstored"
        result["hosts_payload"] = False
        result["becomes_owner"] = False
        result["transfers_without_authority"] = False
        result["erases_history"] = False
        result["remints"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_vault_provider = leaked
    try:
        created = _store(conn)
        other = _store(
            conn,
            provider_id="provider-3",
            explicit_custody=True,
            hosts_payload=False,
        )
    finally:
        live.check_vault_provider = original
    assert created["kind"] == "vault_provider"
    assert created["provider_id"] == "provider-1"
    assert created["explicit_custody"] is False
    assert created["owner"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["provider_id"] == "provider-3"
    assert other["explicit_custody"] is True
    assert other["owner"] is False
    assert other["stored"] is False
    assert _rows(conn) == [ROW, FAR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "vault_provider" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_vault_provider SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_vault_provider")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_vault_provider(  # type: ignore[call-arg]
            conn,
            provider_id="provider-1",
            body="provider-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_provider_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_provider(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("provider")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_provider(  # type: ignore[misc]
            conn,
            "provider-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_provider(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
