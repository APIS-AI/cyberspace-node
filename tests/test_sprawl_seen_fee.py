from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_seen_fee as seen


WALLET = "T7XmrYDL3CAqjNjesM1SmM8bhPTPvWswFA8HfzFEgwS"
OTHER_WALLET = "3cjJQtPEr555rKspa1VYkFXgqwoE7JPN2mcWWSXAjhQj"
PRICE = 1_500_001
SIG = (
    "5NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwQ"
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="seen-fee-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM seen_fee_signature").fetchone()[0]


def test_the_same_signature_returns_the_same_row() -> None:
    conn = _private()
    first = seen.remember(
        conn,
        signature=SIG,
        recipient_wallet=WALLET,
        principal=PRICE,
    )
    second = seen.remember(
        conn,
        signature=SIG,
        recipient_wallet=WALLET,
        principal=PRICE,
    )
    assert first == second
    assert first["kind"] == "listed_item"
    assert first["signature"] == SIG
    assert first["recipient_wallet"] == WALLET
    assert first["principal"] == PRICE
    assert first["writes_balance"] is False
    assert "balance" not in first
    assert _count(conn) == 1
    columns = [info[1] for info in conn.execute("PRAGMA table_info(seen_fee_signature)")]
    for name in columns:
        for banned in ("lamport", "balance", "fee"):
            assert banned not in name


def test_a_different_principal_does_not_rewrite_the_row() -> None:
    conn = _private()
    seen.remember(
        conn,
        signature=SIG,
        recipient_wallet=WALLET,
        principal=PRICE,
    )
    try:
        seen.remember(
            conn,
            signature=SIG,
            recipient_wallet=WALLET,
            principal=PRICE + 1,
        )
    except seen.SeenFeeError as exc:
        assert exc.code == "principal_mismatch"
    else:
        raise AssertionError("principal_mismatch")
    try:
        seen.remember(
            conn,
            signature=SIG,
            recipient_wallet=OTHER_WALLET,
            principal=PRICE,
        )
    except seen.SeenFeeError as exc:
        assert exc.code == "recipient_mismatch"
    else:
        raise AssertionError("recipient_mismatch")
    assert _count(conn) == 1
    stored = seen.lookup(conn, SIG)
    assert stored is not None
    assert stored["principal"] == PRICE
    assert stored["recipient_wallet"] == WALLET


def test_a_portal_signature_is_not_rewritten_as_a_listed_item() -> None:
    conn = _private()
    stored = seen.remember(
        conn,
        signature=SIG,
        recipient_wallet=WALLET,
        principal=PRICE,
        kind="portal",
    )
    assert stored["kind"] == "portal"
    again = seen.remember(
        conn,
        signature=SIG,
        recipient_wallet=WALLET,
        principal=PRICE,
        kind="portal",
    )
    assert again == stored
    assert _count(conn) == 1
    try:
        seen.remember(
            conn,
            signature=SIG,
            recipient_wallet=WALLET,
            principal=PRICE,
        )
    except seen.SeenFeeError as exc:
        assert exc.code == "kind_mismatch"
    else:
        raise AssertionError("kind_mismatch")
    assert seen.lookup(conn, SIG)["kind"] == "portal"


def test_a_boolean_is_not_a_sighting() -> None:
    conn = _private()
    try:
        seen.remember(
            conn,
            signature=True,
            recipient_wallet=WALLET,
            principal=PRICE,
        )
    except seen.SeenFeeError as exc:
        assert exc.code == "boolean_not_sighting"
    else:
        raise AssertionError("boolean_not_sighting")
    names = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    ]
    assert names == []
