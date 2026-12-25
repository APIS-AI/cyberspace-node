"""A listing-eligibility claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_listing_eligibility as listing_check  # noqa: E402
import sprawl_live_listing_eligibility as live  # noqa: E402


COLUMNS = [
    "kind",
    "listed",
    "teleport_closed",
    "registered",
    "settles_hold",
    "readable",
]

LISTED = ("listing_eligibility", 1, 0, 1, 0, 1)
CLOSED = ("listing_eligibility", 0, 1, 1, 0, 1)

_FIELDS = {
    "node_id": "listing-node-secret",
    "target_kind": "parcel",
    "target_id": "listing-target-secret",
    "x": 17.25,
    "y": -8.5,
    "z": 4.75,
    "public": True,
    "accepts_directory_arrivals": True,
    "target_exists": True,
    "place_exists": True,
    "inside_traversable": True,
    "allows_external_arrivals": True,
    "handshake_ok": True,
    "cache_ttl_seconds": 45,
    "trusts_internal_claim": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_FALSE_FLAGS = (
    "target_exists",
    "place_exists",
    "inside_traversable",
    "public",
    "allows_external_arrivals",
    "handshake_ok",
    "accepts_directory_arrivals",
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-listing-eligibility-")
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
    return live.store_listing_eligibility(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, listed, teleport_closed, registered,
                settles_hold, readable
            FROM live_listing_eligibility
            ORDER BY listed
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except listing_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], listed: bool) -> None:
    assert result == {
        "kind": "listing_eligibility",
        "readable": True,
        "stored": False,
        "registered": True,
        "settles_hold": False,
        "listed": listed,
        "teleport_closed": not listed,
    }
    assert "node_id" not in result
    assert "target_id" not in result
    assert "target_kind" not in result
    assert "x" not in result
    assert "cache_ttl_seconds" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "listing-node-secret" not in rendered
    assert "listing-target-secret" not in rendered
    assert "17.25" not in rendered


def _stays_off(dumped: str) -> None:
    assert "listing-node-secret" not in dumped
    assert "listing-node-again" not in dumped
    assert "listing-target-secret" not in dumped
    assert "listing-target-again" not in dumped
    assert "17.25" not in dumped
    assert "-8.5" not in dumped
    assert "4.75" not in dumped
    assert "node_id" not in dumped
    assert "target_id" not in dumped
    assert "target_kind" not in dumped
    assert "cache_ttl" not in dumped
    assert "handshake_ok" not in dumped
    assert "trusts_internal_claim" not in dumped
    assert "accepts_directory_arrivals" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_node_config" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, True)
    assert _tables(conn) == ["live_listing_eligibility"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_listing_eligibility)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "node" not in lowered
        assert "target" not in lowered
        assert lowered == "settles_hold" or "ttl" not in lowered
        assert "coord" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        node_id="listing-node-again",
        target_kind="room",
        target_id="listing-target-again",
        x=1.5,
        y=0,
        z=-2.0,
        cache_ttl_seconds=0,
    )
    _quiet(again, True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    closed = _store(conn, public=False)
    _quiet(closed, False)
    for flag in _FALSE_FLAGS:
        repeated = _store(
            conn,
            **{flag: False, "node_id": "listing-node-again"},
        )
        _quiet(repeated, False)
    before = _dump(conn)
    changes = conn.total_changes
    listed_again = _store(conn, cache_ttl_seconds=None)
    _quiet(listed_again, True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_node", node_id="")
    _refuses(conn, "bad_node", node_id=None)
    _refuses(conn, "bad_target", target_kind="world")
    _refuses(conn, "bad_target", target_kind="")
    _refuses(conn, "bad_target", target_kind=None)
    _refuses(conn, "bad_target", target_id="")
    _refuses(conn, "bad_position", x=True)
    _refuses(conn, "bad_position", y=False)
    _refuses(conn, "bad_position", z="3")
    _refuses(conn, "bad_position", x=None)
    _refuses(conn, "internal_claim", trusts_internal_claim=True)
    _refuses(conn, "bad_ttl", cache_ttl_seconds=-1)
    _refuses(conn, "bad_ttl", cache_ttl_seconds=True)
    _refuses(conn, "bad_ttl", cache_ttl_seconds=1.5)
    _refuses(conn, "bad_ttl", cache_ttl_seconds="30")
    _refuses(conn, "dishonest_claim", public=1)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CLOSED, LISTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_listing_eligibility" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_node", {"node_id": ""}),
        ("bad_node", {"node_id": None}),
        ("bad_target", {"target_kind": "world"}),
        ("bad_target", {"target_kind": ""}),
        ("bad_target", {"target_kind": None}),
        ("bad_target", {"target_id": ""}),
        ("bad_position", {"x": True}),
        ("bad_position", {"y": False}),
        ("bad_position", {"z": "3"}),
        ("bad_position", {"x": None}),
        ("internal_claim", {"trusts_internal_claim": True}),
        ("bad_ttl", {"cache_ttl_seconds": -1}),
        ("bad_ttl", {"cache_ttl_seconds": True}),
        ("bad_ttl", {"cache_ttl_seconds": False}),
        ("bad_ttl", {"cache_ttl_seconds": 1.5}),
        ("bad_ttl", {"cache_ttl_seconds": "30"}),
        ("dishonest_claim", {"public": 1}),
        ("dishonest_claim", {"handshake_ok": 0}),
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
    _refuses(conn, "bad_node", node_id="")
    _refuses(conn, "bad_target", target_id="")
    _refuses(conn, "internal_claim", trusts_internal_claim=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_listing_eligibility"
    ).fetchone()[0]
    assert count == 0
    assert "listing-node-secret" not in before
    assert "listing-target-secret" not in before


def test_a_result_that_is_not_the_eligibility_writes_nothing() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "eligibility"
        return result

    live.check_listing_eligibility = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_listing_eligibility = original
    assert created["kind"] == "eligibility"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_listing_eligibility = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_listing_eligibility = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_listing_eligibility = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_listing_eligibility = original
    assert _tables(conn) == []


def test_an_unregistered_result_is_history_rewrite() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def unregistered(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = False
        return result

    live.check_listing_eligibility = unregistered
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_listing_eligibility = original
    assert _tables(conn) == []


def test_a_settled_hold_is_history_rewrite() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def settled(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["settles_hold"] = True
        return result

    live.check_listing_eligibility = settled
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_listing_eligibility = original
    assert _tables(conn) == []


def test_a_missing_listed_bit_is_history_rewrite() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["listed"]
        return result

    live.check_listing_eligibility = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_listing_eligibility = original
    assert _tables(conn) == []


def test_a_listed_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["listed"] = 1
        return result

    live.check_listing_eligibility = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_listing_eligibility = original
    assert _tables(conn) == []


def test_a_pair_that_is_not_opposites_is_history_rewrite() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def both(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["listed"] = True
        result["teleport_closed"] = True
        return result

    live.check_listing_eligibility = both
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_listing_eligibility = original
    assert _tables(conn) == []


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_listing_eligibility = noisy
    try:
        created = _store(conn)
    finally:
        live.check_listing_eligibility = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_listing_eligibility = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_listing_eligibility = original
    assert _tables(conn) == []


def test_a_different_teleport_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_listing_eligibility (
            kind, listed, teleport_closed, registered, settles_hold, readable
        ) VALUES ('listing_eligibility', 1, 1, 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("listing_eligibility", 1, 1, 1, 0, 1)]
    created = _store(conn, public=False)
    _quiet(created, False)
    assert _rows(conn) == [
        CLOSED,
        ("listing_eligibility", 1, 1, 1, 0, 1),
    ]


def test_a_different_registered_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_listing_eligibility (
            kind, listed, teleport_closed, registered, settles_hold, readable
        ) VALUES ('listing_eligibility', 1, 0, 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("listing_eligibility", 1, 0, 0, 0, 1)]


def test_a_different_settles_hold_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_listing_eligibility (
            kind, listed, teleport_closed, registered, settles_hold, readable
        ) VALUES ('listing_eligibility', 1, 0, 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("listing_eligibility", 1, 0, 1, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_listing_eligibility (
            kind, listed, teleport_closed, registered, settles_hold, readable
        ) VALUES ('listing_eligibility', 0, 1, 1, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", public=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("listing_eligibility", 0, 1, 1, 0, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_listing_eligibility
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_id"] = "listing-node-secret"
        result["target_id"] = "listing-target-secret"
        result["x"] = 17.25
        result["y"] = -8.5
        result["z"] = 4.75
        result["cache_ttl_seconds"] = 45
        return result

    live.check_listing_eligibility = leaked
    try:
        created = _store(conn)
    finally:
        live.check_listing_eligibility = original
    assert created["kind"] == "listing_eligibility"
    assert created["listed"] is True
    assert created["teleport_closed"] is False
    assert created["registered"] is True
    assert created["settles_hold"] is False
    assert created["readable"] is True
    assert _rows(conn) == [LISTED]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_listing_eligibility SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_listing_eligibility")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [LISTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_listing_eligibility(  # type: ignore[misc]
            conn,
            "listing-node-secret",
            "parcel",
            "listing-target-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
