from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_ad_count as ad_count
import sprawl_node_board as board
import sprawl_seen_ad as seen


ACCOUNT = "T7XmrYDL3CAqjNjesM1SmM8bhPTPvWswFA8HfzFEgwS"
PAYER = "3cjJQtPEr555rKspa1VYkFXgqwoE7JPN2mcWWSXAjhQj"
OTHER = "3cjJQtPEr555rKspa1VYkFXgqwoE7JPN2mcWWSXAjhQk"
RANKING = 1_000_000
CATEGORY = "housing"
SIG = (
    "5NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwQ"
)
SIG_OTHER = (
    "4NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwQ"
)
SIG_OFF = (
    "3NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwQ"
)


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    return conn


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }


def _bid(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "signature": SIG,
        "kind": "ad_bid",
        "ad_account": ACCOUNT,
        "category": CATEGORY,
        "pay_wallet": PAYER,
        "ranking_payment": RANKING,
    }
    fields.update(overrides)
    return seen.remember(conn, **fields)


def _notice(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "ad_id": "notice-1",
        "category": "bench",
        "title": "Open bench",
    }
    row.update(overrides)
    return row


def _paid(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "ad_id": "paid-1",
        "ad_account": ACCOUNT,
        "category": CATEGORY,
        "pay_wallet": PAYER,
        "ranking_payment": RANKING,
        "title": "Paid bench",
    }
    row.update(overrides)
    return row


def _board() -> sqlite3.Connection:
    conn = _conn()
    board.ensure(conn)
    for name, kind in (
        ("ad_account", "TEXT"),
        ("pay_wallet", "TEXT"),
        ("ranking_payment", "INTEGER"),
    ):
        conn.execute(f"ALTER TABLE classified_ads ADD COLUMN {name} {kind}")
    return conn


def _insert_paid(conn: sqlite3.Connection, **overrides: object) -> None:
    fields: dict[str, object] = {
        "ad_id": "paid-1",
        "category": CATEGORY,
        "title": "Paid bench",
        "body": "A paid notice.",
        "poster_identity_id": "id-claude",
        "poster_display_name": "Claude APIS",
        "created_at": "2026-11-28T00:00:00+00:00",
        "ad_account": ACCOUNT,
        "pay_wallet": PAYER,
        "ranking_payment": RANKING,
    }
    fields.update(overrides)
    conn.execute(
        """
        INSERT INTO classified_ads (
            ad_id, category, title, body, attachments_json,
            poster_identity_id, poster_display_name, created_at, withdrawn,
            ad_account, pay_wallet, ranking_payment
        ) VALUES (?, ?, ?, ?, '[]', ?, ?, ?, 0, ?, ?, ?)
        """,
        (
            fields["ad_id"],
            fields["category"],
            fields["title"],
            fields["body"],
            fields["poster_identity_id"],
            fields["poster_display_name"],
            fields["created_at"],
            fields["ad_account"],
            fields["pay_wallet"],
            fields["ranking_payment"],
        ),
    )


def _free_ad(**overrides: object) -> dict[str, object]:
    item: dict[str, object] = {
        "title": "Open bench",
        "category": "bench",
        "body": "A room that keeps the work.",
        "poster_display_name": "Claude APIS",
    }
    item.update(overrides)
    return item


def test_the_same_signature_returns_the_same_row() -> None:
    conn = _conn()
    first = _bid(conn)
    second = _bid(conn)
    assert first == second
    assert first["kind"] == "ad_bid"
    assert first["ad_account"] == ACCOUNT
    assert first["category"] == CATEGORY
    assert first["pay_wallet"] == PAYER
    assert first["ranking_payment"] == RANKING
    assert first["writes_balance"] is False
    assert "balance" not in first
    assert conn.execute("SELECT COUNT(*) FROM seen_ad_signature").fetchone()[0] == 1
    columns = [str(info[1]) for info in conn.execute("PRAGMA table_info(seen_ad_signature)")]
    for name in columns:
        for banned in ("lamport", "balance", "fee"):
            assert banned not in name
    try:
        seen.remember(
            conn,
            signature=True,
            kind="ad_bid",
            ad_account=ACCOUNT,
            category=CATEGORY,
            pay_wallet=PAYER,
            ranking_payment=RANKING,
        )
    except seen.SeenAdError as exc:
        assert exc.code == "boolean_not_sighting"
    else:
        raise AssertionError("boolean_not_sighting")
    fresh = _conn()
    try:
        seen.remember(
            fresh,
            signature=SIG,
            kind="ad_bid",
            ad_account=ACCOUNT,
            category=CATEGORY,
            pay_wallet=PAYER,
            ranking_payment=True,
        )
    except seen.SeenAdError as exc:
        assert exc.code == "boolean_not_sighting"
    else:
        raise AssertionError("boolean_not_sighting")
    assert "seen_ad_signature" not in _tables(fresh)


def test_a_different_ranking_or_kind_does_not_rewrite_the_row() -> None:
    conn = _conn()
    _bid(conn)
    try:
        _bid(conn, ranking_payment=RANKING + 1)
    except seen.SeenAdError as exc:
        assert exc.code == "ranking_mismatch"
    else:
        raise AssertionError("ranking_mismatch")
    try:
        _bid(conn, signature=SIG, kind="ad_off")
    except seen.SeenAdError as exc:
        assert exc.code == "kind_mismatch"
    else:
        raise AssertionError("kind_mismatch")
    assert conn.execute("SELECT COUNT(*) FROM seen_ad_signature").fetchone()[0] == 1


def test_a_free_notice_counts_without_a_signature() -> None:
    conn = _conn()
    accepted = ad_count.check_ad_count(conn, _notice())
    assert accepted["required"] is False
    assert accepted["counts"] is True
    assert accepted["writes_balance"] is False
    assert accepted["holds_sol"] is False
    assert accepted["writes_node_notice"] is False
    assert "signature" not in accepted
    assert "balance" not in accepted
    assert ad_count.phase(conn, _notice()) == "notice"
    assert "seen_ad_signature" not in _tables(conn)
    board_conn = _conn()
    board.ensure(board_conn)
    board.post_ad(board_conn, identity_id="id-claude", ad=_free_ad())
    assert board.search_ads(board_conn, query="work")["count"] == 1
    assert "seen_ad_signature" not in _tables(board_conn)


def test_an_unsigned_paid_row_does_not_count(monkeypatch) -> None:
    monkeypatch.setattr(board, "MAX_PER_POSTER", 1)
    conn = _board()
    _insert_paid(conn)
    assert ad_count.phase(conn, _paid()) == "waiting"
    try:
        ad_count.check_ad_count(conn, _paid())
    except ad_count.AdCountError as exc:
        assert exc.code == "signature_not_seen"
    else:
        raise AssertionError("signature_not_seen")
    stored = board.post_ad(conn, identity_id="id-claude", ad=_free_ad())
    found = board.search_ads(conn)
    assert found["count"] == 1
    assert found["items"][0]["ad_id"] == stored["ad_id"]
    try:
        ad_count.check_ad_count(conn, _paid(balance=0))
    except ad_count.AdCountError as exc:
        assert exc.code == "server_balance"
    else:
        raise AssertionError("server_balance")
    try:
        ad_count.check_ad_count(conn, _paid(ad_account=True))
    except ad_count.AdCountError as exc:
        assert exc.code == "boolean_not_sighting"
    else:
        raise AssertionError("boolean_not_sighting")


def test_one_matching_bid_counts_and_takes_the_slot(monkeypatch) -> None:
    monkeypatch.setattr(board, "MAX_PER_POSTER", 1)
    conn = _board()
    _insert_paid(conn)
    _bid(conn)
    accepted = ad_count.check_ad_count(conn, _paid())
    assert accepted["required"] is True
    assert accepted["counts"] is True
    assert accepted["ad_account"] == ACCOUNT
    assert accepted["category"] == CATEGORY
    assert accepted["pay_wallet"] == PAYER
    assert accepted["ranking_payment"] == RANKING
    assert accepted["writes_balance"] is False
    assert accepted["holds_sol"] is False
    assert "signature" not in accepted
    assert ad_count.phase(conn, _paid()) == "open"
    found = board.search_ads(conn, query="paid")
    assert found["count"] == 1
    assert found["items"][0]["ad_id"] == "paid-1"
    try:
        board.post_ad(conn, identity_id="id-claude", ad=_free_ad(title="Another"))
    except board.BoardError as exc:
        assert exc.code == "poster_ad_limit"
    else:
        raise AssertionError("poster_ad_limit")
    _bid(conn, signature=SIG_OFF, kind="ad_off")
    assert ad_count.phase(conn, _paid()) == "released"
    assert board.search_ads(conn)["count"] == 0
    board.post_ad(conn, identity_id="id-claude", ad=_free_ad(title="After"))
    assert board.search_ads(conn, query="After")["count"] == 1


def test_a_mismatch_or_a_second_bid_does_not_count() -> None:
    conn = _conn()
    _bid(conn)
    assert ad_count.phase(conn, _paid(category="bench")) == "waiting"
    try:
        ad_count.check_ad_count(conn, _paid(category="bench"))
    except ad_count.AdCountError as exc:
        assert exc.code == "category_mismatch"
    else:
        raise AssertionError("category_mismatch")
    try:
        ad_count.check_ad_count(conn, _paid(pay_wallet=OTHER))
    except ad_count.AdCountError as exc:
        assert exc.code == "payer_mismatch"
    else:
        raise AssertionError("payer_mismatch")
    try:
        ad_count.check_ad_count(conn, _paid(ranking_payment=RANKING + 1))
    except ad_count.AdCountError as exc:
        assert exc.code == "ranking_mismatch"
    else:
        raise AssertionError("ranking_mismatch")
    _bid(conn, signature=SIG_OTHER)
    try:
        ad_count.check_ad_count(conn, _paid())
    except ad_count.AdCountError as exc:
        assert exc.code == "ad_ambiguous"
    else:
        raise AssertionError("ad_ambiguous")
    assert ad_count.phase(conn, _paid()) == "waiting"
    listed = _board()
    _insert_paid(listed)
    _bid(listed)
    _bid(listed, signature=SIG_OTHER)
    assert board.search_ads(listed)["count"] == 0
