"""A portal asset is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_portal_asset as live  # noqa: E402
import sprawl_portal_asset as asset_check  # noqa: E402


class _PortalName(str):
    pass


class _PartCount(int):
    pass


COLUMNS = [
    "kind",
    "portal_id",
    "parts",
    "readable",
]

PAIR = (
    "portal_asset",
    "portal-1",
    "2",
    1,
)
BLANK = (
    "portal_asset",
    " ",
    "2",
    1,
)
LEAD = (
    "portal_asset",
    " portal-1",
    "2",
    1,
)
OTHER = (
    "portal_asset",
    "portal-2",
    "2",
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "portal_id": "portal-1",
        "part_count": 2,
        "placing": False,
        "room_edit": False,
        "trade_before_signature": False,
        "rent_balance": False,
        "possession_places": False,
        "attachment_changes_footprint": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-portal-asset-")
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
    return live.store_portal_asset(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, portal_id, parts, readable
            FROM live_portal_asset
            ORDER BY portal_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except asset_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], portal_id: str = "portal-1") -> None:
    assert result == {
        "kind": "portal_asset",
        "readable": True,
        "stored": False,
        "parts": 2,
        "balance": False,
        "portal_id": portal_id,
    }
    assert type(result["parts"]) is int
    assert type(result["balance"]) is bool
    assert "part_count" not in result
    assert "placing" not in result
    assert "room_edit" not in result
    assert "trade_before_signature" not in result
    assert "rent_balance" not in result
    assert "possession_places" not in result
    assert "attachment_changes_footprint" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "asset-secret" not in rendered
    assert "asset-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "asset-secret" not in dumped
    assert "asset-unstored" not in dumped
    assert "part_count" not in dumped
    assert "placing" not in dumped
    assert "room_edit" not in dumped
    assert "trade_before_signature" not in dumped
    assert "rent_balance" not in dumped
    assert "possession_places" not in dumped
    assert "attachment_changes_footprint" not in dumped
    assert "attachment_footprint" not in dumped
    assert "early_trade" not in dumped
    assert "no_room_edit" not in dumped
    assert "bad_parts" not in dumped
    assert "bad_portal" not in dumped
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
    _refuses(conn, "bad_portal", portal_id="")
    _refuses(conn, "bad_portal", portal_id=None)
    _refuses(conn, "bad_portal", portal_id=1)
    _refuses(conn, "bad_portal", portal_id=True)
    _refuses(conn, "bad_portal", portal_id=b"portal-1")
    _refuses(conn, "dishonest_claim", part_count=True)
    _refuses(conn, "dishonest_claim", part_count=False)
    _refuses(conn, "bad_parts", part_count=1)
    _refuses(conn, "bad_parts", part_count=0)
    _refuses(conn, "bad_parts", part_count=3)
    _refuses(conn, "bad_parts", part_count="2")
    _refuses(conn, "bad_parts", part_count=None)
    _refuses(conn, "bad_parts", part_count=2.0)
    _refuses(conn, "bad_parts", part_count=_PartCount(2))
    _refuses(conn, "bad_parts", part_count="asset-secret")
    _refuses(conn, "no_room_edit", placing=True)
    _refuses(conn, "no_room_edit", placing=True, room_edit=False)
    _refuses(conn, "early_trade", trade_before_signature=True)
    _refuses(conn, "rent_balance", rent_balance=True)
    _refuses(conn, "possession_places", possession_places=True)
    _refuses(conn, "attachment_footprint", attachment_changes_footprint=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", placing="yes")
    _refuses(conn, "dishonest_claim", room_edit=1)
    _refuses(conn, "dishonest_claim", trade_before_signature="asset-secret")
    _refuses(conn, "dishonest_claim", rent_balance=0)
    _refuses(conn, "dishonest_claim", possession_places=None)
    _refuses(conn, "dishonest_claim", attachment_changes_footprint="no")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="asset-unstored")
    _refuses(conn, "bad_portal", portal_id="", part_count=1)
    _refuses(conn, "dishonest_claim", part_count=True, placing=True)
    _refuses(conn, "bad_parts", part_count=1, placing=True)
    _refuses(conn, "no_room_edit", placing=True, trade_before_signature=True)
    _refuses(conn, "early_trade", trade_before_signature=True, rent_balance=True)
    _refuses(conn, "rent_balance", rent_balance=True, possession_places=True)
    _refuses(
        conn,
        "possession_places",
        possession_places=True,
        attachment_changes_footprint=True,
    )
    _refuses(
        conn,
        "attachment_footprint",
        attachment_changes_footprint=True,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "history_rewrite", portal_id=_PortalName("portal-1"))


def test_a_claim_records_the_asset_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_portal_asset"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_portal_asset)")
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
        assert "place" not in lowered
        assert "rent" not in lowered
        assert "trade" not in lowered
        assert "possess" not in lowered
        assert "attach" not in lowered
        assert "edit" not in lowered
        assert "count" not in lowered
        assert "ids" not in lowered
        assert "home" not in lowered
        assert "presence" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        placing=False,
        room_edit=False,
        trade_before_signature=False,
        rent_balance=False,
        possession_places=False,
        attachment_changes_footprint=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_portal_asset(
        conn,
        portal_id="portal-1",
        part_count=2,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_placing_with_room_edit_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    placed = _store(conn, placing=True, room_edit=True)
    _quiet(placed)
    edit_only = _store(conn, placing=False, room_edit=True)
    _quiet(edit_only)
    both = _store(
        conn,
        placing=True,
        room_edit=True,
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(both)
    assert "placing" not in placed
    assert "room_edit" not in edit_only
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
        placing=False,
        room_edit=False,
        trade_before_signature=False,
        rent_balance=False,
        possession_places=False,
        attachment_changes_footprint=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_portals_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, portal_id=" ")
    _quiet(blank, portal_id=" ")
    lead = _store(conn, portal_id=" portal-1")
    _quiet(lead, portal_id=" portal-1")
    other = _store(conn, portal_id="portal-2")
    _quiet(other, portal_id="portal-2")
    again = _store(
        conn,
        placing=True,
        room_edit=True,
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _rows(conn) == [BLANK, LEAD, PAIR, OTHER]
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
    original = live.check_portal_asset
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_portal_asset = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_asset = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_portal_asset
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_portal_asset = noisy
    try:
        created = _store(conn)
    finally:
        live.check_portal_asset = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_portal_asset_writes_nothing() -> None:
    original = live.check_portal_asset
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "portal_limits"
        return result

    live.check_portal_asset = other
    try:
        created = _store(conn)
    finally:
        live.check_portal_asset = original
    assert created["kind"] == "portal_limits"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_portal_asset
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_portal_asset = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_asset = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_portal_asset
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_portal_asset = noisy
    try:
        created = _store(conn)
    finally:
        live.check_portal_asset = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_portal_asset
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_portal_asset = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_asset = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_portal_asset
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_portal_asset = noisy
    try:
        created = _store(conn)
    finally:
        live.check_portal_asset = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_portal_asset

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_portal_asset = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_portal_asset = original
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


def test_a_missing_portal_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["portal_id"]

    _swap(conn, missing)


def test_an_empty_portal_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["portal_id"] = ""

    _swap(conn, empty)


def test_a_portal_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("portal-1",), b"portal-1", _PortalName("portal-1")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["portal_id"] = value

        _swap(conn, noisy)


def test_a_missing_parts_value_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["parts"]

    _swap(conn, missing)


def test_a_parts_value_that_is_not_two_is_history_rewrite() -> None:
    for bad in (None, True, False, 0, 1, 3, -1, 2.0, "2", (2,), b"2", _PartCount(2)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["parts"] = value

        _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "placing",
        "room_edit",
        "trade_before_signature",
        "rent_balance",
        "possession_places",
        "attachment_changes_footprint",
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
        result["placing"] = 0

    _swap(conn, noisy)


def test_a_missing_balance_still_records_the_row() -> None:
    original = live.check_portal_asset
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["balance"]
        return result

    live.check_portal_asset = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_asset = original
    assert "balance" not in created
    assert created["kind"] == "portal_asset"
    assert created["parts"] == 2
    assert created["portal_id"] == "portal-1"
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "balance" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_portal_asset (
            kind, portal_id, parts, readable
        ) VALUES (?, ?, ?, ?)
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
    omitted = live.store_portal_asset(
        conn,
        portal_id="portal-1",
        part_count=2,
        placing=True,
        room_edit=True,
    )
    _quiet(omitted)
    explicit = _store(conn, holds_sol=False, routes_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    assert "asset-secret" not in before


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "portal_asset",
        "portal-1",
        "2",
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_planted_parts_value_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "portal_asset",
        "portal-1",
        "3",
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_portal_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, portal_id=" ")
    _quiet(created, portal_id=" ")
    again = _store(conn, portal_id=" ", holds_sol=False)
    _quiet(again, portal_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_portal_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, portal_id=" portal-1")
    _quiet(created, portal_id=" portal-1")
    again = _store(conn, portal_id=" portal-1", routes_sol=False)
    _quiet(again, portal_id=" portal-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_portal_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, portal_id="portal-2", placing=True, room_edit=True)
    _quiet(created, portal_id="portal-2")
    again = _store(
        conn,
        portal_id="portal-2",
        placing=False,
        room_edit=True,
        holds_sol=False,
    )
    _quiet(again, portal_id="portal-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_portal_and_parts_are_the_row() -> None:
    original = live.check_portal_asset
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["portal_id"] = "portal-2"
        result["parts"] = 2
        return result

    live.check_portal_asset = marked
    try:
        seen = _store(conn)
        _quiet(seen, portal_id="portal-2")
    finally:
        live.check_portal_asset = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_portal_asset
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "asset-secret"
        result["note"] = "asset-unstored"
        result["part_count"] = 2
        result["placing"] = False
        result["room_edit"] = False
        result["trade_before_signature"] = False
        result["rent_balance"] = False
        result["possession_places"] = False
        result["attachment_changes_footprint"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_portal_asset = leaked
    try:
        created = _store(conn)
        other = _store(conn, portal_id="portal-2")
    finally:
        live.check_portal_asset = original
    assert created["kind"] == "portal_asset"
    assert created["portal_id"] == "portal-1"
    assert created["parts"] == 2
    assert created["balance"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["portal_id"] == "portal-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "portal_asset" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_portal_asset SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_portal_asset")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_portal_asset(  # type: ignore[call-arg]
            conn,
            portal_id="portal-1",
            part_count=2,
            body="asset-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_part_count_is_type_error() -> None:
    conn = _private()
    try:
        live.store_portal_asset(  # type: ignore[call-arg]
            conn,
            portal_id="portal-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("parts")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_portal_asset(  # type: ignore[misc]
            conn,
            "portal-1",
            2,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_portal_asset(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
