"""An ALH layer claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_layers as layers_check  # noqa: E402
import sprawl_live_alh_layers as live  # noqa: E402


class _BundleName(str):
    pass


class _LayerCount(int):
    pass


COLUMNS = [
    "kind",
    "bundle_id",
    "layers",
    "family_kept",
    "readable",
]

PAIR = (
    "alh_layers",
    "bundle-1",
    "3",
    1,
    1,
)
BLANK = (
    "alh_layers",
    " ",
    "3",
    1,
    1,
)
LEAD = (
    "alh_layers",
    " bundle-1",
    "3",
    1,
    1,
)
OTHER = (
    "alh_layers",
    "bundle-2",
    "3",
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "bundle_id": "bundle-1",
        "has_manifest": True,
        "has_portable_logic": True,
        "has_backend": True,
        "reject_one_backend": False,
        "reject_family": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-layers-")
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
    return live.store_alh_layers(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, bundle_id, layers, family_kept, readable
            FROM live_alh_layers
            ORDER BY bundle_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except layers_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], bundle_id: str = "bundle-1") -> None:
    assert result == {
        "kind": "alh_layers",
        "readable": True,
        "stored": False,
        "layers": 3,
        "family_kept": True,
        "bundle_id": bundle_id,
    }
    assert type(result["layers"]) is int
    assert type(result["family_kept"]) is bool
    assert "has_manifest" not in result
    assert "has_portable_logic" not in result
    assert "has_backend" not in result
    assert "reject_one_backend" not in result
    assert "reject_family" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "layers-secret" not in rendered
    assert "layers-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "layers-secret" not in dumped
    assert "layers-unstored" not in dumped
    assert "has_manifest" not in dumped
    assert "has_portable_logic" not in dumped
    assert "has_backend" not in dumped
    assert "reject_one_backend" not in dumped
    assert "reject_family" not in dumped
    assert "missing_layer" not in dumped
    assert "family_rejected" not in dumped
    assert "bad_bundle" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_bundle", bundle_id="")
    _refuses(conn, "bad_bundle", bundle_id=None)
    _refuses(conn, "bad_bundle", bundle_id=1)
    _refuses(conn, "bad_bundle", bundle_id=True)
    _refuses(conn, "bad_bundle", bundle_id=False)
    _refuses(conn, "bad_bundle", bundle_id=b"bundle-1")
    _refuses(conn, "bad_bundle", bundle_id=_BundleName(""))
    _refuses(conn, "missing_layer", has_manifest=False)
    _refuses(conn, "missing_layer", has_portable_logic=False)
    _refuses(conn, "missing_layer", has_backend=False)
    _refuses(conn, "family_rejected", reject_family=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", has_manifest=1)
    _refuses(conn, "dishonest_claim", has_manifest=None)
    _refuses(conn, "dishonest_claim", has_manifest="layers-secret")
    _refuses(conn, "dishonest_claim", has_portable_logic=0)
    _refuses(conn, "dishonest_claim", has_portable_logic="no")
    _refuses(conn, "dishonest_claim", has_backend="layers-unstored")
    _refuses(conn, "dishonest_claim", reject_one_backend=1)
    _refuses(conn, "dishonest_claim", reject_one_backend="layers-secret")
    _refuses(conn, "dishonest_claim", reject_family=0)
    _refuses(conn, "dishonest_claim", reject_family="layers-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="layers-secret")
    _refuses(conn, "bad_bundle", bundle_id="", has_manifest=False)
    _refuses(conn, "dishonest_claim", has_manifest="yes", has_backend=False)
    _refuses(conn, "missing_layer", has_manifest=False, reject_family=True)
    _refuses(conn, "missing_layer", has_portable_logic=False, has_backend=False)
    _refuses(conn, "missing_layer", has_backend=False, reject_family=True)
    _refuses(conn, "family_rejected", reject_family=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "history_rewrite", bundle_id=_BundleName("bundle-1"))


def test_a_claim_records_the_layers_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_layers"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_layers)")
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
        assert "count" not in lowered
        assert "ids" not in lowered
        assert "home" not in lowered
        assert "presence" not in lowered
        assert "reject" not in lowered
        assert "backend" not in lowered
        assert "portable" not in lowered
        assert "manifest" not in lowered
        assert "hold" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        has_manifest=True,
        has_portable_logic=True,
        has_backend=True,
        reject_one_backend=False,
        reject_family=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_layers(
        conn,
        bundle_id="bundle-1",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_rejecting_one_backend_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    rejected = _store(conn, reject_one_backend=True)
    _quiet(rejected)
    kept = _store(
        conn,
        reject_one_backend=True,
        has_manifest=True,
        has_backend=True,
        holds_sol=False,
    )
    _quiet(kept)
    assert rejected["family_kept"] is True
    assert rejected["layers"] == 3
    assert "reject_one_backend" not in rejected
    assert "reject_family" not in kept
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        has_manifest=True,
        has_portable_logic=True,
        has_backend=True,
        reject_one_backend=False,
        reject_family=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert again["layers"] == 3
    assert again["family_kept"] is True
    assert "has_manifest" not in again
    assert "has_backend" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_bundle_is_another_row() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, bundle_id=" ")
    _quiet(blank, bundle_id=" ")
    lead = _store(conn, bundle_id=" bundle-1")
    _quiet(lead, bundle_id=" bundle-1")
    other = _store(conn, bundle_id="bundle-2")
    _quiet(other, bundle_id="bundle-2")
    again = _store(
        conn,
        reject_one_backend=True,
        has_manifest=True,
        holds_sol=False,
    )
    _quiet(again)
    assert _rows(conn) == [
        BLANK,
        LEAD,
        PAIR,
        OTHER,
    ]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_alh_layers
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_alh_layers = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_layers = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_alh_layers
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_layers = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_layers = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_layers_writes_nothing() -> None:
    original = live.check_alh_layers
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_manifest"
        return result

    live.check_alh_layers = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_layers = original
    assert created["kind"] == "alh_manifest"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_layers
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_layers = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_layers = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_layers
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_layers = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_layers = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_layers
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_layers = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_layers = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_layers
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_layers = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_layers = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_layers

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_layers = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_layers = original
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


def test_a_missing_bundle_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["bundle_id"]

    _swap(conn, missing)


def test_an_empty_bundle_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["bundle_id"] = ""

    _swap(conn, empty)


def test_a_bundle_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("bundle-1",), b"bundle-1", _BundleName("bundle-1")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["bundle_id"] = value

        _swap(conn, noisy)


def test_a_missing_layer_count_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["layers"]

    _swap(conn, missing)


def test_a_layer_count_that_is_not_three_is_history_rewrite() -> None:
    for bad in (None, True, False, 0, 1, 2, 4, -1, 3.0, "3", (3,), b"3", _LayerCount(3)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["layers"] = value

        _swap(conn, noisy)


def test_a_missing_family_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["family_kept"]

    _swap(conn, missing)


def test_a_family_bit_that_is_not_true_is_history_rewrite() -> None:
    for bad in (False, 1, None, "layers-secret"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["family_kept"] = value

        _swap(conn, noisy)


def test_a_true_rejected_backend_is_history_rewrite() -> None:
    conn = _private()

    def rejected(result: dict[str, object]) -> None:
        result["reject_one_backend"] = True

    _swap(conn, rejected)


def test_a_true_rejected_family_is_history_rewrite() -> None:
    conn = _private()

    def rejected(result: dict[str, object]) -> None:
        result["reject_family"] = True

    _swap(conn, rejected)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "has_manifest",
        "has_portable_logic",
        "has_backend",
        "reject_one_backend",
        "reject_family",
        "balance",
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
        result["has_backend"] = 0

    _swap(conn, noisy)


def test_a_missing_rejected_backend_still_records_the_row() -> None:
    original = live.check_alh_layers
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("reject_one_backend", None)
        return result

    live.check_alh_layers = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_layers = original
    assert "reject_one_backend" not in created
    assert created["kind"] == "alh_layers"
    assert created["bundle_id"] == "bundle-1"
    assert created["layers"] == 3
    assert created["family_kept"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "reject_one_backend" not in _dump(conn)


def test_a_missing_manifest_bit_still_records_the_row() -> None:
    original = live.check_alh_layers
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("has_manifest", None)
        return result

    live.check_alh_layers = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_layers = original
    assert "has_manifest" not in created
    assert created["layers"] == 3
    assert created["family_kept"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "has_manifest" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_layers (
            kind, bundle_id, layers, family_kept, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_alh_layers(
        conn,
        bundle_id="bundle-1",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        reject_one_backend=True,
        has_backend=True,
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_layers",
        "bundle-1",
        "3",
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


def test_a_planted_layer_count_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_layers",
        "bundle-1",
        "2",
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


def test_a_planted_family_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_layers",
        "bundle-1",
        "3",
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


def test_a_whitespace_bundle_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, bundle_id=" ")
    _quiet(created, bundle_id=" ")
    again = _store(conn, bundle_id=" ", holds_sol=False)
    _quiet(again, bundle_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_bundle_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, bundle_id=" bundle-1")
    _quiet(created, bundle_id=" bundle-1")
    again = _store(conn, bundle_id=" bundle-1", routes_sol=False)
    _quiet(again, bundle_id=" bundle-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_bundle_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, bundle_id="bundle-2", reject_one_backend=True)
    _quiet(created, bundle_id="bundle-2")
    again = _store(
        conn,
        bundle_id="bundle-2",
        has_manifest=True,
        has_backend=True,
        reject_one_backend=False,
    )
    _quiet(again, bundle_id="bundle-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_bundle_and_layers_are_the_row() -> None:
    original = live.check_alh_layers
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bundle_id"] = "bundle-2"
        result["layers"] = 3
        result["family_kept"] = True
        return result

    live.check_alh_layers = marked
    try:
        seen = _store(conn)
        _quiet(seen, bundle_id="bundle-2")
    finally:
        live.check_alh_layers = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_layers
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "layers-secret"
        result["note"] = "layers-unstored"
        result["has_manifest"] = False
        result["has_portable_logic"] = False
        result["has_backend"] = False
        result["reject_one_backend"] = False
        result["reject_family"] = False
        result["layers"] = 3
        result["family_kept"] = True
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_layers = leaked
    try:
        created = _store(conn)
        other = _store(conn, bundle_id="bundle-2")
    finally:
        live.check_alh_layers = original
    assert created["kind"] == "alh_layers"
    assert created["bundle_id"] == "bundle-1"
    assert created["layers"] == 3
    assert created["family_kept"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["bundle_id"] == "bundle-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_layers" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_layers SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_layers")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_layers(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
            body="layers-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_bundle_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_layers(  # type: ignore[call-arg]
            conn,
            has_manifest=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("bundle")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_layers(  # type: ignore[misc]
            conn,
            "bundle-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_layers(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
