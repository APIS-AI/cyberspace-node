from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_attached_good as good  # noqa: E402
import sprawl_live_attached_good as live  # noqa: E402


COLUMNS = [
    "attached_good_id",
    "attached_good_type",
    "issuer_subject_id",
    "payload_ref",
    "good_state",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-attached-good-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "attached_good_id": "good-1",
        "attached_good_type": "shard",
        "issuer_subject_id": "issuer-1",
        "payload_ref": "payload-1",
        "good_state": "active",
        "is_item_instance": False,
        "visible_only_when_attached": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    body.update(overrides)
    return live.store_attached_good(conn, **body)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT attached_good_id, attached_good_type, issuer_subject_id,
                   payload_ref, good_state
            FROM live_attached_good
            ORDER BY attached_good_id
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except good.AttachedGoodError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_good_stores_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created == {
        "kind": "attached_good",
        "event": "attached_good.recorded",
        "attached_good_id": "good-1",
        "attached_good_type": "shard",
        "issuer_subject_id": "issuer-1",
        "payload_ref": "payload-1",
        "good_state": "active",
        "readable": True,
        "item_deleted": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert _tables(conn) == ["live_attached_good"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_attached_good)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _rows(conn) == [
        ("good-1", "shard", "issuer-1", "payload-1", "active"),
    ]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    assert again == created
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_attached_good").fetchone()[0] == 1


def test_a_refused_good_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"attached_good_id": ""}),
        ("id_missing", {"issuer_subject_id": ""}),
        ("id_missing", {"payload_ref": ""}),
        ("bad_type", {"attached_good_type": "license_fragment"}),
        ("bad_state", {"good_state": "gone"}),
        ("not_an_item", {"is_item_instance": True}),
        ("hidden_good", {"visible_only_when_attached": True}),
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("not_an_item", {"is_item_instance": "no"}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "hidden_good", visible_only_when_attached=True)
    _refuses(conn, "server_balance", writes_balance=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_attached_good").fetchone()[0] == 0


def test_each_type_stores_its_good() -> None:
    conn = _private()
    kinds = ("shard", "essence", "executable", "recipe", "document")
    for kind in kinds:
        stored = _store(
            conn,
            attached_good_id="good-" + kind,
            attached_good_type=kind,
            issuer_subject_id="issuer-" + kind,
            payload_ref="payload-" + kind,
        )
        assert stored["attached_good_type"] == kind
        assert stored["readable"] is True
        assert stored["item_deleted"] is False
        assert stored["routes_sol"] is False
        assert stored["holds_sol"] is False
        assert stored["writes_balance"] is False
        assert "live_attachment" not in _tables(conn)
    assert len(_rows(conn)) == 5


def test_a_different_record_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", payload_ref="payload-other")
    _refuses(conn, "history_rewrite", attached_good_type="recipe")
    _refuses(conn, "history_rewrite", issuer_subject_id="issuer-other")
    _refuses(conn, "history_rewrite", good_state="consumed")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "not_an_item", is_item_instance=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(
        conn,
        attached_good_id="good-2",
        attached_good_type="essence",
        issuer_subject_id="issuer-2",
        payload_ref="payload-2",
        good_state="suspended",
    )
    assert other["attached_good_id"] == "good-2"
    assert other["readable"] is True
    assert other["item_deleted"] is False
    assert other["routes_sol"] is False
    assert _rows(conn) == [
        ("good-1", "shard", "issuer-1", "payload-1", "active"),
        ("good-2", "essence", "issuer-2", "payload-2", "suspended"),
    ]
    assert "live_attachment" not in _tables(conn)


def test_a_consumed_good_stays_readable() -> None:
    conn = _private()
    kept = _store(
        conn,
        attached_good_id="good-gone",
        attached_good_type="document",
        issuer_subject_id="issuer-1",
        payload_ref="payload-gone",
        good_state="consumed",
    )
    assert kept["readable"] is True
    assert kept["item_deleted"] is False
    assert kept["good_state"] == "consumed"
    assert kept["event"] == "attached_good.recorded"
    assert kept["routes_sol"] is False
    assert kept["holds_sol"] is False
    assert kept["writes_balance"] is False
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        attached_good_id="good-gone",
        attached_good_type="document",
        issuer_subject_id="issuer-1",
        payload_ref="payload-gone",
        good_state="consumed",
    )
    assert again == kept
    _refuses(
        conn,
        "history_rewrite",
        attached_good_id="good-gone",
        attached_good_type="document",
        good_state="active",
    )
    _refuses(
        conn,
        "server_balance",
        attached_good_id="good-gone",
        writes_balance=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("good-gone", "document", "issuer-1", "payload-gone", "consumed"),
    ]


def test_the_table_rejects_an_update_and_a_delete() -> None:
    conn = _private()
    _store(conn)
    _store(
        conn,
        attached_good_id="good-gone",
        attached_good_type="document",
        payload_ref="payload-gone",
        good_state="consumed",
    )
    before = _rows(conn)
    for sql in (
        "UPDATE live_attached_good SET good_state = 'active'",
        "DELETE FROM live_attached_good",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == before


def test_store_attached_good_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_attached_good(  # type: ignore[misc]
            conn,
            "good-1",
            "shard",
            "issuer-1",
            "payload-1",
            "active",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("good")
    assert _tables(conn) == []


def test_the_store_does_not_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_attached_good.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
