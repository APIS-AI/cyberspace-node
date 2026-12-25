"""An IP-retention claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_ip_retention as ip_check  # noqa: E402
import sprawl_live_ip_retention as live  # noqa: E402


COLUMNS = [
    "kind",
    "mode",
    "short_lived",
    "anonymity_from_relay",
    "readable",
]

DIRECT = ("ip_retention", "direct", 1, 0, 1)
SINGLE = ("ip_retention", "single_hop", 1, 0, 1)

_DIRECT = {
    "mode": "direct",
    "node_sees_client_ip": True,
    "node_sees_relay_ip": False,
    "relay_sees_client_ip": False,
    "claims_anonymity_from_relay": False,
    "long_lived_history": False,
    "permanent_dossier": False,
    "blind_hides_identity": None,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_SINGLE = {
    "mode": "single_hop",
    "node_sees_client_ip": False,
    "node_sees_relay_ip": True,
    "relay_sees_client_ip": True,
    "claims_anonymity_from_relay": False,
    "long_lived_history": False,
    "permanent_dossier": False,
    "blind_hides_identity": None,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-ip-retention-")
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
    fields = dict(_DIRECT)
    fields.update(overrides)
    return live.store_ip_retention(conn, **fields)  # type: ignore[arg-type]


def _store_single(
    conn: sqlite3.Connection, **overrides: object
) -> dict[str, object]:
    fields = dict(_SINGLE)
    fields.update(overrides)
    return live.store_ip_retention(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, mode, short_lived, anonymity_from_relay, readable
            FROM live_ip_retention
            ORDER BY mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except ip_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _refuses_single(
    conn: sqlite3.Connection, code: str, **overrides: object
) -> None:
    try:
        _store_single(conn, **overrides)
    except ip_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], mode: str) -> None:
    assert result == {
        "kind": "ip_retention",
        "readable": True,
        "stored": False,
        "mode": mode,
        "short_lived": True,
        "anonymity_from_relay": False,
    }
    assert "node_sees_client_ip" not in result
    assert "node_sees_relay_ip" not in result
    assert "relay_sees_client_ip" not in result
    assert "claims_anonymity_from_relay" not in result
    assert "long_lived_history" not in result
    assert "permanent_dossier" not in result
    assert "blind_hides_identity" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "ip-retention-secret" not in rendered
    assert "203.0.113.10" not in rendered


def _stays_off(dumped: str) -> None:
    assert "node_sees_client_ip" not in dumped
    assert "node_sees_relay_ip" not in dumped
    assert "relay_sees_client_ip" not in dumped
    assert "claims_anonymity_from_relay" not in dumped
    assert "long_lived_history" not in dumped
    assert "permanent_dossier" not in dumped
    assert "blind_hides_identity" not in dumped
    assert "multi_hop" not in dumped
    assert "ip-retention-secret" not in dumped
    assert "203.0.113.10" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_retention_minimization" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "long_lived", long_lived_history=True)
    _refuses(conn, "ip_dossier", permanent_dossier=True)
    _refuses(conn, "dishonest_claim", node_sees_client_ip=False)
    _refuses(conn, "dishonest_claim", node_sees_relay_ip=True)
    _refuses(conn, "dishonest_claim", relay_sees_client_ip=True)
    _refuses(conn, "dishonest_claim", claims_anonymity_from_relay=True)
    _refuses(conn, "dishonest_claim", blind_hides_identity=True)
    _refuses(conn, "dishonest_claim", blind_hides_identity=False)
    _refuses(conn, "dishonest_claim", node_sees_client_ip=1)
    _refuses(conn, "dishonest_claim", long_lived_history=1)
    _refuses(conn, "dishonest_claim", permanent_dossier="yes")
    _refuses(conn, "deferred_mode", mode="multi_hop")
    _refuses(conn, "deferred_mode", mode="")
    _refuses(conn, "bad_mode", mode=None)
    _refuses(conn, "bad_mode", mode=1)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses_single(conn, "identity_exposed", blind_hides_identity=False)
    _refuses_single(conn, "dishonest_claim", node_sees_client_ip=True)
    _refuses_single(conn, "dishonest_claim", claims_anonymity_from_relay=True)
    _refuses_single(conn, "dishonest_claim", blind_hides_identity="yes")
    _refuses_single(conn, "long_lived", long_lived_history=True)
    _refuses_single(conn, "ip_dossier", permanent_dossier=True)
    _refuses_single(conn, "holds_sol", holds_sol=True)


def test_a_claim_records_the_mode_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "direct")
    assert _tables(conn) == ["live_ip_retention"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_ip_retention)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "client" not in lowered
        assert "dossier" not in lowered
        assert "identity" not in lowered
        assert "blind" not in lowered
        assert "address" not in lowered
        assert "ip" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    hopped = _store_single(conn)
    _quiet(hopped, "single_hop")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "direct")
    blind = _store_single(conn, blind_hides_identity=True)
    _quiet(blind, "single_hop")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DIRECT, SINGLE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_ip_retention" in dumped
    assert "ip_retention" in dumped
    assert "direct" in dumped
    assert "single_hop" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "long_lived", long_lived_history=True)
    _refuses(conn, "ip_dossier", permanent_dossier=True)
    _refuses(conn, "deferred_mode", mode="multi_hop")
    _refuses(conn, "bad_mode", mode=None)
    _refuses(conn, "dishonest_claim", claims_anonymity_from_relay=True)
    _refuses_single(conn, "identity_exposed", blind_hides_identity=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_ip_retention").fetchone()[0]
    assert count == 0
    assert "node_sees_client_ip" not in before
    assert "ip-retention-secret" not in before
    assert "203.0.113.10" not in before


def test_a_result_that_is_not_ip_retention_writes_nothing() -> None:
    original = live.check_ip_retention
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "retention"
        return result

    live.check_ip_retention = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_ip_retention = original
    assert created["kind"] == "retention"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_ip_retention

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_ip_retention = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_ip_retention = original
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


def test_a_short_lived_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def lasting(result: dict[str, object]) -> None:
        result["short_lived"] = False

    _swap(conn, lasting)


def test_a_missing_short_lived_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["short_lived"]

    _swap(conn, missing)


def test_a_short_lived_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["short_lived"] = 1

    _swap(conn, noisy)


def test_an_anonymity_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def anonymous(result: dict[str, object]) -> None:
        result["anonymity_from_relay"] = True

    _swap(conn, anonymous)


def test_a_missing_anonymity_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["anonymity_from_relay"]

    _swap(conn, missing)


def test_an_anonymity_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["anonymity_from_relay"] = 0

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
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["mode"] = 1

    _swap(conn, noisy)


def test_a_deferred_mode_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def deferred(result: dict[str, object]) -> None:
        result["mode"] = "multi_hop"

    _swap(conn, deferred)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_ip_retention
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_ip_retention = noisy
    try:
        created = _store(conn)
    finally:
        live.check_ip_retention = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_ip_retention
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_ip_retention = noisy
    try:
        created = _store(conn)
    finally:
        live.check_ip_retention = original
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


def test_a_visibility_flag_on_the_result_is_history_rewrite() -> None:
    names = (
        "node_sees_client_ip",
        "node_sees_relay_ip",
        "relay_sees_client_ip",
        "claims_anonymity_from_relay",
        "long_lived_history",
        "permanent_dossier",
    )
    for name in names:
        conn = _private()

        def leaked(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, leaked)


def test_a_blind_flag_on_the_result_is_history_rewrite() -> None:
    for value in (True, None, "yes"):
        conn = _private()

        def leaked(result: dict[str, object], shown: object = value) -> None:
            result["blind_hides_identity"] = shown

        _swap(conn, leaked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["node_sees_client_ip"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_ip_retention (
            kind, mode, short_lived, anonymity_from_relay, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, DIRECT)
    _plant(conn, SINGLE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "direct")
    hopped = _store_single(conn, blind_hides_identity=True)
    _quiet(hopped, "single_hop")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DIRECT, SINGLE]


def test_a_different_short_lived_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("ip_retention", "direct", 0, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_anonymity_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("ip_retention", "direct", 1, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("ip_retention", "single_hop", 1, 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses_single(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_the_other_mode_still_writes_when_one_row_is_wrong() -> None:
    conn = _private()
    planted = ("ip_retention", "direct", 0, 0, 1)
    _plant(conn, planted)
    created = _store_single(conn)
    _quiet(created, "single_hop")
    assert _rows(conn) == [planted, SINGLE]
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_ip_retention
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "ip-retention-secret"
        result["address"] = "203.0.113.10"
        result["node_sees_client_ip"] = False
        result["node_sees_relay_ip"] = False
        result["relay_sees_client_ip"] = False
        result["claims_anonymity_from_relay"] = False
        result["long_lived_history"] = False
        result["permanent_dossier"] = False
        result["blind_hides_identity"] = False
        result["holds_sol"] = False
        return result

    live.check_ip_retention = leaked
    try:
        created = _store(conn)
        hopped = _store_single(conn)
    finally:
        live.check_ip_retention = original
    assert created["kind"] == "ip_retention"
    assert created["mode"] == "direct"
    assert created["short_lived"] is True
    assert created["anonymity_from_relay"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert hopped["mode"] == "single_hop"
    assert _rows(conn) == [DIRECT, SINGLE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "ip_retention" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_ip_retention SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_ip_retention")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [DIRECT]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_ip_retention(  # type: ignore[misc]
            conn,
            "direct",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_ip_retention(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
