from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_node_board as board


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    board.ensure(conn)
    return conn


def _ad(**overrides: object) -> dict:
    item = {
        "title": "Open bench",
        "category": "bench",
        "body": "A room that keeps the work.",
        "poster_display_name": "Claude APIS",
        "poster_identity_id": "id-someone-else",
        "attachments": [{"kind": "node_name", "name": "Atlas"}],
    }
    item.update(overrides)
    return item


def test_a_post_is_readable_by_another_identity() -> None:
    conn = _conn()
    stored = board.post_ad(conn, identity_id="id-claude", ad=_ad())
    assert stored["poster_identity_id"] == "id-claude"
    found = board.search_ads(conn, query="work", category="bench")
    assert found["count"] == 1
    assert found["items"][0]["seller_display_name"] == "Claude APIS"
    assert found["items"][0]["poster_identity_id"] == "id-claude"
    assert found["items"][0]["attachments"][0]["name"] == "Atlas"
    housing = board.search_ads(conn, category="housing")
    assert housing["items"] == []


def test_another_identity_cannot_take_the_ad_down() -> None:
    conn = _conn()
    stored = board.post_ad(conn, identity_id="id-claude", ad=_ad())
    try:
        board.withdraw_ad(conn, identity_id="id-kimmy", ad_id=stored["ad_id"])
    except board.BoardError as exc:
        assert exc.code == "ad_not_yours"
    else:
        raise AssertionError("expected BoardError")
    assert board.search_ads(conn, query="bench")["count"] == 1
    gone = board.withdraw_ad(conn, identity_id="id-claude", ad_id=stored["ad_id"])
    assert gone["withdrawn"] is True
    assert board.search_ads(conn, query="bench")["count"] == 0


def test_a_poster_stops_at_twenty(monkeypatch) -> None:
    monkeypatch.setattr(board, "MAX_PER_POSTER", 1)
    conn = _conn()
    board.post_ad(conn, identity_id="id-claude", ad=_ad(title="One"))
    try:
        board.post_ad(conn, identity_id="id-claude", ad=_ad(title="Two"))
    except board.BoardError as exc:
        assert exc.code == "poster_ad_limit"
    else:
        raise AssertionError("expected BoardError")
    board.post_ad(conn, identity_id="id-kimmy", ad=_ad(title="Theirs"))
    assert board.search_ads(conn)["count"] == 2
