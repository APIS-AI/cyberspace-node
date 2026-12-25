from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_attachment_group as groups  # noqa: E402
import sprawl_live_attached_good as good  # noqa: E402
import sprawl_live_attachment_group as live  # noqa: E402


COLUMNS = [
    "attachment_group_id",
    "group_type",
    "group_state",
    "member_ids",
    "detach_scope",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-attachment-group-")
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
        "attachment_group_id": "group-1",
        "group_type": "paired_render_shards",
        "group_state": "active",
        "member_ids": ["good-a", "good-b", "good-c"],
        "detach_scope": "individual",
        "is_license": False,
        "is_item": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    body.update(overrides)
    return live.store_attachment_group(conn, **body)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT attachment_group_id, group_type, group_state, member_ids,
                   detach_scope
            FROM live_attachment_group
            ORDER BY attachment_group_id
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except groups.AttachmentGroupError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_an_active_group_stores_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created["kind"] == "attachment_group"
    assert created["event"] == "attachment_group.recorded"
    assert created["attachment_group_id"] == "group-1"
    assert created["group_type"] == "paired_render_shards"
    assert created["group_state"] == "active"
    assert created["member_ids"] == ["good-a", "good-b", "good-c"]
    assert created["detach_scope"] == "individual"
    assert created["item_deleted"] is False
    assert created["is_license"] is False
    assert created["is_item"] is False
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert _tables(conn) == ["live_attachment_group"]
    assert "live_attached_good" not in _tables(conn)
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_attachment_group)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _rows(conn) == [
        (
            "group-1",
            "paired_render_shards",
            "active",
            '["good-a","good-b","good-c"]',
            "individual",
        ),
    ]
    assert json.loads(_rows(conn)[0][3]) == ["good-a", "good-b", "good-c"]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    assert again == created
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_attachment_group").fetchone()[0] == 1


def test_a_refused_group_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"attachment_group_id": ""}),
        ("id_missing", {"group_type": ""}),
        ("bad_state", {"group_state": "gone"}),
        ("members_missing", {"member_ids": []}),
        ("id_missing", {"member_ids": ["good-a", ""]}),
        ("duplicate_member", {"member_ids": ["good-a", "good-a"]}),
        ("bad_scope", {"detach_scope": "all"}),
        ("not_a_group", {"is_license": True}),
        ("not_a_group", {"is_item": True}),
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "server_balance", writes_balance=True)
    _refuses(conn, "not_a_group", is_license=True)
    _refuses(conn, "members_missing", member_ids=[])
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_attachment_group").fetchone()[0] == 0


def test_a_different_record_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", group_type="recipe_plus_provenance")
    _refuses(conn, "history_rewrite", group_state="closed")
    _refuses(conn, "history_rewrite", detach_scope="group")
    _refuses(conn, "history_rewrite", member_ids=["good-a"])
    _refuses(conn, "history_rewrite", member_ids=["good-c", "good-b", "good-a"])
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(
        conn,
        attachment_group_id="group-2",
        group_type="recipe_plus_provenance",
        member_ids=["good-z", "good-y"],
        detach_scope="group",
    )
    assert other["attachment_group_id"] == "group-2"
    assert other["member_ids"] == ["good-z", "good-y"]
    assert other["item_deleted"] is False
    assert _rows(conn)[0][3] == '["good-a","good-b","good-c"]'
    assert _rows(conn)[1][3] == '["good-z","good-y"]'


def test_a_closed_group_stays_readable() -> None:
    conn = _private()
    good.store_attached_good(
        conn,
        attached_good_id="good-z",
        attached_good_type="document",
        issuer_subject_id="issuer-1",
        payload_ref="payload-z",
        good_state="active",
    )
    good.store_attached_good(
        conn,
        attached_good_id="good-y",
        attached_good_type="recipe",
        issuer_subject_id="issuer-1",
        payload_ref="payload-y",
        good_state="active",
    )
    goods_before = conn.execute(
        """
        SELECT attached_good_id, good_state
        FROM live_attached_good
        ORDER BY attached_good_id
        """
    ).fetchall()
    closed = _store(
        conn,
        attachment_group_id="group-closed",
        group_type="recipe_plus_provenance",
        group_state="closed",
        member_ids=["good-z", "good-y"],
        detach_scope="group",
    )
    assert closed["group_state"] == "closed"
    assert closed["detach_scope"] == "group"
    assert closed["member_ids"] == ["good-z", "good-y"]
    assert closed["item_deleted"] is False
    assert closed["holds_sol"] is False
    assert closed["writes_balance"] is False
    assert closed["routes_sol"] is False
    again = _store(
        conn,
        attachment_group_id="group-closed",
        group_type="recipe_plus_provenance",
        group_state="closed",
        member_ids=["good-z", "good-y"],
        detach_scope="group",
    )
    assert again == closed
    assert conn.execute(
        """
        SELECT attached_good_id, good_state
        FROM live_attached_good
        ORDER BY attached_good_id
        """
    ).fetchall() == goods_before
    assert json.loads(_rows(conn)[0][3]) == ["good-z", "good-y"]
    before = _rows(conn)
    for sql in (
        "UPDATE live_attachment_group SET group_state = 'active'",
        "UPDATE live_attachment_group SET member_ids = '[\"good-z\"]'",
        "UPDATE live_attachment_group SET detach_scope = 'individual'",
        "DELETE FROM live_attachment_group",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == before
    assert json.loads(_rows(conn)[0][3]) == ["good-z", "good-y"]


def test_neither_detach_scope_removes_a_member() -> None:
    conn = _private()
    individual = _store(conn, detach_scope="individual", member_ids=["only-one"])
    whole = _store(
        conn,
        attachment_group_id="group-whole",
        detach_scope="group",
        member_ids=["left", "right"],
    )
    assert individual["detach_scope"] == "individual"
    assert individual["member_ids"] == ["only-one"]
    assert individual["item_deleted"] is False
    assert whole["detach_scope"] == "group"
    assert whole["member_ids"] == ["left", "right"]
    assert whole["item_deleted"] is False
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", member_ids=["good-a"])
    _refuses(
        conn,
        "history_rewrite",
        attachment_group_id="group-whole",
        detach_scope="group",
        member_ids=["left"],
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert [json.loads(row[3]) for row in _rows(conn)] == [
        ["only-one"],
        ["left", "right"],
    ]


def test_store_attachment_group_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_attachment_group(  # type: ignore[misc]
            conn,
            "group-1",
            "paired_render_shards",
            "active",
            ["good-a"],
            "individual",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("group")
    assert _tables(conn) == []


def test_the_store_does_not_call_solana_or_delete_a_member() -> None:
    source = (NODE / "src" / "sprawl_live_attachment_group.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "live_attached_good" not in source
    assert "DELETE FROM" not in source
