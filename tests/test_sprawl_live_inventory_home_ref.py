"""An inventory home ref is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_home_ref as ref_check  # noqa: E402
import sprawl_live_inventory_home_ref as live  # noqa: E402


COLUMNS = [
    "kind",
    "subject_id",
    "ref",
    "shape",
    "identity_stable",
    "readable",
]

ROW = (
    "inventory_home_ref",
    "subject-1",
    "home-ref-1",
    "abstract",
    1,
    1,
)
BLANK_SUBJECT = (
    "inventory_home_ref",
    " ",
    "home-ref-1",
    "abstract",
    1,
    1,
)
BLANK_REF = (
    "inventory_home_ref",
    "subject-1",
    " ",
    "abstract",
    1,
    1,
)
URI = (
    "inventory_home_ref",
    "subject-1",
    "home-ref-1",
    "uri",
    1,
    1,
)
PROVIDER = (
    "inventory_home_ref",
    "subject-1",
    "home-ref-1",
    "provider",
    1,
    1,
)
VAULT_SET = (
    "inventory_home_ref",
    "subject-1",
    "home-ref-1",
    "vault_set",
    1,
    1,
)
OTHER_REF = (
    "inventory_home_ref",
    "subject-1",
    "home-ref-2",
    "abstract",
    1,
    1,
)
OTHER_SUBJECT = (
    "inventory_home_ref",
    "subject-2",
    "home-ref-1",
    "abstract",
    1,
    1,
)
ALIAS = (
    "inventory_home_ref",
    "subject-3",
    "home-ref-3",
    "alias",
    1,
    1,
)
STORED = [
    BLANK_SUBJECT,
    BLANK_REF,
    ROW,
    PROVIDER,
    URI,
    VAULT_SET,
    OTHER_REF,
    OTHER_SUBJECT,
    ALIAS,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "subject_id": "subject-1",
        "ref": "home-ref-1",
        "shape": "abstract",
        "stores_payload_bytes": False,
        "rewrites_identity": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-inventory-home-ref-")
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
    return live.store_inventory_home_ref(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, subject_id, ref, shape, identity_stable, readable
            FROM live_inventory_home_ref
            ORDER BY subject_id, ref, shape
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except ref_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    subject_id: str = "subject-1",
    ref: str = "home-ref-1",
    shape: str = "abstract",
) -> None:
    assert result == {
        "kind": "inventory_home_ref",
        "readable": True,
        "stored": False,
        "identity_stable": True,
        "subject_id": subject_id,
        "ref": ref,
        "shape": shape,
    }
    assert "stores_payload_bytes" not in result
    assert "rewrites_identity" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "home-ref-secret" not in rendered
    assert "home-ref-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "home-ref-secret" not in dumped
    assert "home-ref-unstored" not in dumped
    assert "stores_payload_bytes" not in dumped
    assert "payload_bytes" not in dumped
    assert "rewrites_identity" not in dumped
    assert "identity_rewrite" not in dumped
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
        "bad_subject",
        subject_id="",
        ref="",
        stores_payload_bytes=1,
    )
    _refuses(conn, "bad_subject", subject_id=None)
    _refuses(conn, "bad_subject", subject_id=1)
    _refuses(conn, "bad_subject", subject_id=b"subject-1")
    _refuses(conn, "bad_ref", ref="")
    _refuses(conn, "bad_ref", ref=None)
    _refuses(conn, "bad_ref", ref=1)
    _refuses(conn, "bad_ref", ref=b"home-ref-1")
    _refuses(conn, "bad_shape", shape="")
    _refuses(conn, "bad_shape", shape=None)
    _refuses(conn, "bad_shape", shape=1)
    _refuses(conn, "bad_shape", shape="payload")
    _refuses(conn, "bad_shape", shape="Abstract")
    _refuses(conn, "bad_shape", shape="URI")
    _refuses(conn, "bad_shape", shape=" ")
    _refuses(conn, "bad_shape", shape="", stores_payload_bytes=True)
    _refuses(conn, "dishonest_claim", stores_payload_bytes=1)
    _refuses(conn, "dishonest_claim", stores_payload_bytes="home-ref-secret")
    _refuses(conn, "dishonest_claim", stores_payload_bytes=None)
    _refuses(conn, "dishonest_claim", rewrites_identity="home-ref-unstored")
    _refuses(conn, "dishonest_claim", rewrites_identity=0)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(
        conn,
        "payload_bytes",
        stores_payload_bytes=True,
        rewrites_identity=True,
    )
    _refuses(
        conn,
        "payload_bytes",
        shape="uri",
        stores_payload_bytes=True,
    )
    _refuses(conn, "identity_rewrite", rewrites_identity=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank_subject = _store(conn, subject_id=" ")
    _quiet(blank_subject, " ")
    blank_ref = _store(conn, ref=" ")
    _quiet(blank_ref, ref=" ")
    uri = _store(conn, shape="uri")
    _quiet(uri, shape="uri")
    provider = _store(conn, shape="provider")
    _quiet(provider, shape="provider")
    vault_set = _store(conn, shape="vault_set")
    _quiet(vault_set, shape="vault_set")
    other_ref = _store(conn, ref="home-ref-2")
    _quiet(other_ref, ref="home-ref-2")
    other_subject = _store(conn, subject_id="subject-2")
    _quiet(other_subject, "subject-2")
    alias = _store(conn, subject_id="subject-3", ref="home-ref-3", shape="alias")
    _quiet(alias, "subject-3", "home-ref-3", "alias")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_inventory_home_ref"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_inventory_home_ref)")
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
        assert "payload" not in lowered
        assert "byte" not in lowered
        assert "rewrite" not in lowered
        assert "sale" not in lowered
        assert "owner" not in lowered
        assert "role" not in lowered
        assert "path" not in lowered
        assert "home" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        stores_payload_bytes=False,
        rewrites_identity=False,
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
        subject_id="subject-3",
        ref="home-ref-3",
        shape="alias",
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "subject-3", "home-ref-3", "alias")
    blank_subject_again = _store(conn, subject_id=" ", stores_payload_bytes=False)
    _quiet(blank_subject_again, " ")
    blank_ref_again = _store(conn, ref=" ", rewrites_identity=False)
    _quiet(blank_ref_again, ref=" ")
    uri_again = _store(conn, shape="uri", holds_sol=False)
    _quiet(uri_again, shape="uri")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_inventory_home_ref" in dumped
    assert "inventory_home_ref" in dumped
    assert "subject-1" in dumped
    assert "subject-2" in dumped
    assert "subject-3" in dumped
    assert "home-ref-1" in dumped
    assert "home-ref-2" in dumped
    assert "home-ref-3" in dumped
    assert "abstract" in dumped
    assert "uri" in dumped
    assert "provider" in dumped
    assert "vault_set" in dumped
    assert "alias" in dumped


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
    _refuses(conn, "bad_ref", ref="")
    _refuses(conn, "bad_shape", shape="payload")
    _refuses(conn, "payload_bytes", stores_payload_bytes=True)
    _refuses(conn, "identity_rewrite", rewrites_identity=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(
        conn,
        "dishonest_claim",
        stores_payload_bytes="home-ref-secret",
    )
    _refuses(
        conn,
        "dishonest_claim",
        rewrites_identity="home-ref-unstored",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_inventory_home_ref"
    ).fetchone()[0]
    assert count == 0
    assert "home-ref-secret" not in before
    assert "home-ref-unstored" not in before


def test_a_result_that_is_not_a_ref_writes_nothing() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "home_ref"
        return result

    live.check_inventory_home_ref = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home_ref = original
    assert created["kind"] == "home_ref"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_inventory_home_ref = missing
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home_ref = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_inventory_home_ref = noisy
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home_ref = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_inventory_home_ref = missing
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home_ref = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_inventory_home_ref = noisy
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home_ref = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_inventory_home_ref = missing
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home_ref = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_inventory_home_ref = noisy
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home_ref = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_inventory_home_ref

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_inventory_home_ref = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_inventory_home_ref = original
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
    for bad in (None, 1, True, ("subject-1",), b"subject-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["subject_id"] = value

        _swap(conn, noisy)


def test_a_missing_subject_before_a_false_identity_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["subject_id"]
        result["identity_stable"] = False

    _swap(conn, missing)


def test_a_missing_ref_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["ref"]

    _swap(conn, missing)


def test_an_empty_ref_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["ref"] = ""

    _swap(conn, empty)


def test_a_ref_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("home-ref-1",), b"home-ref-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["ref"] = value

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


def test_a_shape_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("abstract",), b"abstract"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["shape"] = value

        _swap(conn, noisy)


def test_a_shape_that_is_not_cataloged_is_history_rewrite() -> None:
    for bad in ("payload", "Abstract", "URI", "vault", " "):
        conn = _private()

        def named(result: dict[str, object], value: str = bad) -> None:
            result["shape"] = value

        _swap(conn, named)


def test_a_missing_identity_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["identity_stable"]

    _swap(conn, missing)


def test_a_false_identity_bit_is_history_rewrite() -> None:
    conn = _private()

    def unstable(result: dict[str, object]) -> None:
        result["identity_stable"] = False

    _swap(conn, unstable)


def test_an_identity_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["identity_stable"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "stores_payload_bytes",
        "rewrites_identity",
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
        INSERT INTO live_inventory_home_ref (
            kind, subject_id, ref, shape, identity_stable, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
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
        stores_payload_bytes=False,
        rewrites_identity=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "home-ref-secret" not in before
    assert "home-ref-unstored" not in before


def test_a_different_identity_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "inventory_home_ref",
        "subject-1",
        "home-ref-1",
        "abstract",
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "inventory_home_ref",
        "subject-1",
        "home-ref-1",
        "abstract",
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


def test_a_whitespace_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id=" ")
    _quiet(created, " ")
    again = _store(conn, subject_id=" ", holds_sol=False)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK_SUBJECT, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_whitespace_ref_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, ref=" ")
    _quiet(created, ref=" ")
    again = _store(conn, ref=" ", rewrites_identity=False)
    _quiet(again, ref=" ")
    assert _rows(conn) == [BLANK_REF, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_shape_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, shape="uri")
    _quiet(created, shape="uri")
    again = _store(conn, shape="uri", stores_payload_bytes=False)
    _quiet(again, shape="uri")
    assert _rows(conn) == [ROW, URI]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_ref_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, ref="home-ref-2")
    _quiet(created, ref="home-ref-2")
    again = _store(conn, ref="home-ref-2", holds_sol=False)
    _quiet(again, ref="home-ref-2")
    assert _rows(conn) == [ROW, OTHER_REF]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id="subject-2")
    _quiet(created, "subject-2")
    again = _store(conn, subject_id="subject-2", rewrites_identity=False)
    _quiet(again, "subject-2")
    assert _rows(conn) == [ROW, OTHER_SUBJECT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_subject_is_the_row() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_id"] = "subject-2"
        return result

    live.check_inventory_home_ref = marked
    try:
        seen = _store(conn)
        _quiet(seen, "subject-2")
    finally:
        live.check_inventory_home_ref = original
    assert _rows(conn) == [OTHER_SUBJECT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_ref_is_the_row() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ref"] = "home-ref-2"
        return result

    live.check_inventory_home_ref = marked
    try:
        seen = _store(conn)
        _quiet(seen, ref="home-ref-2")
    finally:
        live.check_inventory_home_ref = original
    assert _rows(conn) == [OTHER_REF]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_shape_is_the_row() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shape"] = "uri"
        return result

    live.check_inventory_home_ref = marked
    try:
        seen = _store(conn)
        _quiet(seen, shape="uri")
    finally:
        live.check_inventory_home_ref = original
    assert _rows(conn) == [URI]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_inventory_home_ref
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "home-ref-secret"
        result["note"] = "home-ref-unstored"
        result["stores_payload_bytes"] = False
        result["rewrites_identity"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_inventory_home_ref = leaked
    try:
        created = _store(conn)
        other = _store(conn, subject_id="subject-2")
    finally:
        live.check_inventory_home_ref = original
    assert created["kind"] == "inventory_home_ref"
    assert created["subject_id"] == "subject-1"
    assert created["ref"] == "home-ref-1"
    assert created["shape"] == "abstract"
    assert created["identity_stable"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["subject_id"] == "subject-2"
    assert other["identity_stable"] is True
    assert other["stored"] is False
    assert _rows(conn) == [ROW, OTHER_SUBJECT]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "inventory_home_ref" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_inventory_home_ref SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_home_ref")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_inventory_home_ref(  # type: ignore[call-arg]
            conn,
            subject_id="subject-1",
            ref="home-ref-1",
            body="home-ref-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_subject_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inventory_home_ref(  # type: ignore[call-arg]
            conn,
            ref="home-ref-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("subject")
    assert _tables(conn) == []


def test_a_missing_ref_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inventory_home_ref(  # type: ignore[call-arg]
            conn,
            subject_id="subject-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("ref")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inventory_home_ref(  # type: ignore[misc]
            conn,
            "subject-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inventory_home_ref(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
