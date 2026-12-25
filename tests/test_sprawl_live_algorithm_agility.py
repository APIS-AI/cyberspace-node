"""An algorithm agility is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_algorithm_agility as agility_check  # noqa: E402
import sprawl_live_algorithm_agility as live  # noqa: E402


COLUMNS = [
    "key_type",
    "pq_ready",
    "verified",
    "one_forever",
    "readable",
]

ED25519 = ("ed25519", 0, 0, 0, 1)
ML_DSA = ("ml_dsa", 1, 0, 0, 1)
SLH_DSA = ("slh_dsa", 1, 0, 0, 1)
X25519 = ("x25519", 0, 0, 0, 1)

_ALLOW = ["ed25519", "ml_dsa", "slh_dsa", "allow-agility-secret"]

_FIELDS = {
    "key_type": "ed25519",
    "allowlist": _ALLOW,
    "assumes_one_forever": False,
    "downgrade": False,
    "pq_only": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-algorithm-agility-")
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
    return live.store_algorithm_agility(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT key_type, pq_ready, verified, one_forever, readable
            FROM live_algorithm_agility
            ORDER BY key_type
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except agility_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], key_type: str, pq_ready: bool) -> None:
    assert result == {
        "kind": "algorithm_agility",
        "readable": True,
        "stored": False,
        "verified": False,
        "key_type": key_type,
        "pq_ready": pq_ready,
        "one_forever": False,
    }
    assert "allowlist" not in result
    assert "assumes_one_forever" not in result
    assert "downgrade" not in result
    assert "pq_only" not in result
    rendered = repr(result)
    assert "allow-agility-secret" not in rendered
    assert "allow-agility-again" not in rendered
    assert "weak-agility-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "allow-agility-secret" not in dumped
    assert "allow-agility-again" not in dumped
    assert "weak-agility-secret" not in dumped
    assert "leaked-allow" not in dumped
    assert "leaked-downgrade" not in dumped
    assert "leaked-pq-only" not in dumped
    assert "allowlist" not in dumped
    assert "assumes_one_forever" not in dumped
    assert "downgrade" not in dumped
    assert "pq_only" not in dumped
    assert "lamport" not in dumped
    assert "live_key_record" not in dumped
    assert "participant_positions" not in dumped


def test_a_key_type_records_readiness_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "ed25519", False)
    assert _tables(conn) == ["live_algorithm_agility"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_algorithm_agility)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "allowlist" not in lowered
        assert "downgrade" not in lowered
        assert "pq_only" not in lowered
        assert "private" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, allowlist=("ed25519", "allow-agility-again"))
    _quiet(again, "ed25519", False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    ml_dsa = _store(conn, key_type="ml_dsa")
    _quiet(ml_dsa, "ml_dsa", True)
    slh = _store(
        conn,
        key_type="slh_dsa",
        allowlist=("slh_dsa", "ml_dsa", "allow-agility-secret"),
    )
    _quiet(slh, "slh_dsa", True)
    other = _store(
        conn,
        key_type="x25519",
        allowlist=["x25519", "allow-agility-again"],
    )
    _quiet(other, "x25519", False)
    before = _dump(conn)
    changes = conn.total_changes
    again_ml = _store(conn, key_type="ml_dsa", allowlist=["ml_dsa"])
    _quiet(again_ml, "ml_dsa", True)
    again_slh = _store(conn, key_type="slh_dsa")
    _quiet(again_slh, "slh_dsa", True)
    again_other = _store(conn, key_type="x25519", allowlist=["x25519"])
    _quiet(again_other, "x25519", False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "one_forever", assumes_one_forever=True)
    _refuses(conn, "downgrade", downgrade=True)
    _refuses(conn, "pq_only_deferred", pq_only=True, key_type="ml_dsa")
    _refuses(conn, "no_allowlist", allowlist=None)
    _refuses(conn, "no_allowlist", allowlist=[])
    _refuses(conn, "no_allowlist", allowlist=())
    _refuses(conn, "no_allowlist", allowlist="ed25519")
    _refuses(conn, "no_allowlist", allowlist=["ed25519", ""])
    _refuses(conn, "no_allowlist", allowlist=["ed25519", 1])
    _refuses(conn, "missing_key_type", key_type="")
    _refuses(conn, "missing_key_type", key_type=None)
    _refuses(conn, "weak_algorithm", key_type="weak-agility-secret")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=1)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ED25519, ML_DSA, SLH_DSA, X25519]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_algorithm_agility" in dumped
    assert "ed25519" in dumped
    assert "ml_dsa" in dumped
    assert "slh_dsa" in dumped
    assert "x25519" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("one_forever", {"assumes_one_forever": True}),
        ("downgrade", {"downgrade": True}),
        ("pq_only_deferred", {"pq_only": True}),
        ("no_allowlist", {"allowlist": None}),
        ("no_allowlist", {"allowlist": []}),
        ("no_allowlist", {"allowlist": ()}),
        ("no_allowlist", {"allowlist": "ed25519"}),
        ("no_allowlist", {"allowlist": ["ed25519", ""]}),
        ("no_allowlist", {"allowlist": ["ed25519", 1]}),
        ("missing_key_type", {"key_type": ""}),
        ("missing_key_type", {"key_type": None}),
        ("weak_algorithm", {"key_type": "weak-agility-secret"}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 0}),
        ("dishonest_claim", {"routes_sol": "yes"}),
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
    _refuses(conn, "downgrade", downgrade=True)
    _refuses(conn, "weak_algorithm", key_type="weak-agility-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_algorithm_agility"
    ).fetchone()[0]
    assert count == 0
    assert "allow-agility-secret" not in before
    assert "weak-agility-secret" not in before


def test_a_result_that_is_not_agility_writes_nothing() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "agility"
        return result

    live.check_algorithm_agility = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_algorithm_agility = original
    assert created["kind"] == "agility"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_algorithm_agility = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_algorithm_agility = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_algorithm_agility = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_algorithm_agility = original
    assert _tables(conn) == []


def test_a_missing_key_type_is_history_rewrite() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["key_type"]
        return result

    live.check_algorithm_agility = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_algorithm_agility = original
    assert _tables(conn) == []


def test_an_empty_key_type_is_history_rewrite() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["key_type"] = ""
        return result

    live.check_algorithm_agility = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_algorithm_agility = original
    assert _tables(conn) == []


def test_a_non_string_key_type_is_history_rewrite() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def number(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["key_type"] = 1
        return result

    live.check_algorithm_agility = number
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_algorithm_agility = original
    assert _tables(conn) == []


def test_a_verified_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def verified(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["verified"] = True
        return result

    live.check_algorithm_agility = verified
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_algorithm_agility = original
    assert _tables(conn) == []


def test_a_one_forever_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def forever(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["one_forever"] = True
        return result

    live.check_algorithm_agility = forever
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_algorithm_agility = original
    assert _tables(conn) == []


def test_a_readiness_bit_that_does_not_match_is_history_rewrite() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def ready(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["pq_ready"] = True
        return result

    def not_ready(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["pq_ready"] = False
        return result

    live.check_algorithm_agility = ready
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_algorithm_agility = original
    live.check_algorithm_agility = not_ready
    try:
        _refuses(conn, "history_rewrite", key_type="ml_dsa")
    finally:
        live.check_algorithm_agility = original
    assert _tables(conn) == []


def test_a_missing_readiness_bit_writes_nothing() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["pq_ready"]
        return result

    live.check_algorithm_agility = missing
    try:
        created = _store(conn)
    finally:
        live.check_algorithm_agility = original
    assert "pq_ready" not in created
    assert _tables(conn) == []


def test_a_missing_verified_bit_writes_nothing() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["verified"]
        return result

    live.check_algorithm_agility = missing
    try:
        created = _store(conn)
    finally:
        live.check_algorithm_agility = original
    assert "verified" not in created
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["pq_ready"] = "yes"
        return result

    live.check_algorithm_agility = noisy
    try:
        created = _store(conn)
    finally:
        live.check_algorithm_agility = original
    assert created["pq_ready"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_algorithm_agility = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_algorithm_agility = original
    assert _tables(conn) == []


def test_a_different_readiness_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_algorithm_agility (
            key_type, pq_ready, verified, one_forever, readable
        ) VALUES ('ed25519', 1, 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("ed25519", 1, 0, 0, 1)]


def test_a_different_verified_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_algorithm_agility (
            key_type, pq_ready, verified, one_forever, readable
        ) VALUES ('ml_dsa', 1, 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", key_type="ml_dsa")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("ml_dsa", 1, 1, 0, 1)]


def test_a_different_one_forever_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_algorithm_agility (
            key_type, pq_ready, verified, one_forever, readable
        ) VALUES ('slh_dsa', 1, 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", key_type="slh_dsa")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("slh_dsa", 1, 0, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_algorithm_agility (
            key_type, pq_ready, verified, one_forever, readable
        ) VALUES ('x25519', 0, 0, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        key_type="x25519",
        allowlist=["x25519"],
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("x25519", 0, 0, 0, 0)]


def test_a_leaked_allowlist_stays_off_the_row() -> None:
    original = live.check_algorithm_agility
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["allowlist"] = ["leaked-allow"]
        result["downgrade"] = "leaked-downgrade"
        result["pq_only"] = "leaked-pq-only"
        result["assumes_one_forever"] = True
        return result

    live.check_algorithm_agility = leaked
    try:
        created = _store(conn, key_type="ml_dsa")
    finally:
        live.check_algorithm_agility = original
    assert created["kind"] == "algorithm_agility"
    assert created["allowlist"] == ["leaked-allow"]
    assert created["key_type"] == "ml_dsa"
    assert created["pq_ready"] is True
    assert _rows(conn) == [ML_DSA]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_algorithm_agility SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_algorithm_agility")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ED25519]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_algorithm_agility(conn, "ed25519")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
