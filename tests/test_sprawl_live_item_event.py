from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_event as event  # noqa: E402
import sprawl_live_item_event as live  # noqa: E402


COLUMNS = [
    "event_id",
    "event_type",
    "actor_subject_id",
    "occurred_at",
    "prior_state_ref",
    "item_id",
    "definition_id",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-item-event-")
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


def _append(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "event_id": "evt-1",
        "event_type": "item.created",
        "actor_subject_id": "actor-1",
        "occurred_at": "2026-10-06T00:00:00Z",
        "prior_state_ref": "",
        "item_id": "item-1",
        "definition_id": "",
        "rewrites_history": False,
    }
    body.update(overrides)
    return live.append_item_event(conn, **body)


def _row(conn: sqlite3.Connection, event_id: str = "evt-1") -> tuple:
    found = conn.execute(
        """
        SELECT event_id, event_type, actor_subject_id, occurred_at,
               prior_state_ref, item_id, definition_id
        FROM live_item_event
        WHERE event_id = ?
        """,
        (event_id,),
    ).fetchone()
    assert found is not None
    return found


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT event_id, event_type, actor_subject_id, occurred_at,
                   prior_state_ref, item_id, definition_id
            FROM live_item_event
            ORDER BY rowid
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _append(conn, **overrides)
    except event.ItemEventError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_created_event_appends_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _append(conn)
    assert created == {
        "event_id": "evt-1",
        "event_type": "item.created",
        "actor_subject_id": "actor-1",
        "occurred_at": "2026-10-06T00:00:00Z",
        "prior_state_ref": "",
        "item_id": "item-1",
        "definition_id": "",
        "rewrites_history": False,
        "appended": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _tables(conn) == ["live_item_event"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_item_event)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _row(conn) == (
        "evt-1",
        "item.created",
        "actor-1",
        "2026-10-06T00:00:00Z",
        "",
        "item-1",
        "",
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _append(conn)
    assert again == created
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_item_event").fetchone()[0] == 1


def test_a_refused_event_appends_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_event", {"event_type": "item.nope"}),
        ("id_missing", {"event_id": ""}),
        ("id_missing", {"actor_subject_id": ""}),
        ("id_missing", {"occurred_at": ""}),
        ("subject_missing", {"item_id": ""}),
        ("prior_missing", {"event_type": "item.destroyed", "prior_state_ref": ""}),
        ("history_rewrite", {"rewrites_history": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", rewrites_history=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_item_event").fetchone()[0] == 0


def test_a_later_event_stays_beside_the_first() -> None:
    conn = _private()
    _append(conn)
    changed = _append(
        conn,
        event_id="evt-2",
        event_type="item.possession_changed",
        occurred_at="2026-10-06T00:01:00Z",
        prior_state_ref="evt-1",
    )
    assert changed["event_type"] == "item.possession_changed"
    assert changed["prior_state_ref"] == "evt-1"
    assert changed["holds_sol"] is False
    assert changed["writes_balance"] is False
    defined = _append(
        conn,
        event_id="evt-def",
        event_type="item.definition_created",
        occurred_at="2026-10-06T00:02:00Z",
        prior_state_ref="",
        item_id="",
        definition_id="def-1",
    )
    assert defined["item_id"] == ""
    assert defined["definition_id"] == "def-1"
    assert defined["holds_sol"] is False
    assert _rows(conn) == [
        (
            "evt-1",
            "item.created",
            "actor-1",
            "2026-10-06T00:00:00Z",
            "",
            "item-1",
            "",
        ),
        (
            "evt-2",
            "item.possession_changed",
            "actor-1",
            "2026-10-06T00:01:00Z",
            "evt-1",
            "item-1",
            "",
        ),
        (
            "evt-def",
            "item.definition_created",
            "actor-1",
            "2026-10-06T00:02:00Z",
            "",
            "",
            "def-1",
        ),
    ]


def test_a_different_event_does_not_rewrite_the_row() -> None:
    conn = _private()
    _append(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        event_type="item.destroyed",
        prior_state_ref="evt-0",
        occurred_at="2026-10-06T00:03:00Z",
    )
    _refuses(conn, "bad_event", event_id="evt-2", event_type="item.nope")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[1] == "item.created"


def test_the_table_rejects_an_update_and_a_delete() -> None:
    conn = _private()
    _append(conn)
    _append(
        conn,
        event_id="evt-2",
        event_type="item.status_changed",
        occurred_at="2026-10-06T00:01:00Z",
        prior_state_ref="evt-1",
    )
    before = _rows(conn)
    for sql in (
        "UPDATE live_item_event SET event_type = 'item.destroyed'",
        "DELETE FROM live_item_event",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == before


def test_the_store_does_not_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_item_event.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
