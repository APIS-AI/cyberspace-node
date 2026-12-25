"""One seen ad-bid or ad-off signature.

The node stores the signature, the kind, the ad account, the category, the
pay wallet, and the ranking payment. The same signature returns that row. A
different kind, account, category, wallet, or ranking payment does not
rewrite it. A boolean is not a sighting. This module does not call Solana,
does not keep a balance, and does not rank the board.
"""

from __future__ import annotations

import re
import sqlite3


_SIGNATURE_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{87,88}$")
_WALLET_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
_KINDS = frozenset({"ad_bid", "ad_off"})


class SeenAdError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the seen ad table. Its columns are not a balance."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS seen_ad_signature (
            signature TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            ad_account TEXT NOT NULL,
            category TEXT NOT NULL,
            pay_wallet TEXT NOT NULL,
            ranking_payment INTEGER NOT NULL
        )
        """
    )


def _signature(value: object) -> str:
    if type(value) is not str or _SIGNATURE_RE.fullmatch(value) is None:
        raise SeenAdError("invalid_signature")
    return value


def _wallet(value: object) -> str:
    if type(value) is not str or _WALLET_RE.fullmatch(value) is None:
        raise SeenAdError("invalid_wallet")
    return value


def _category(value: object) -> str:
    if type(value) is not str or value == "" or value != value.strip():
        raise SeenAdError("category_missing")
    return value


def _ranking(value: object) -> int:
    if type(value) is not int or value < 1:
        raise SeenAdError("bad_ranking")
    return value


def _record(
    signature: str,
    kind: str,
    ad_account: str,
    category: str,
    pay_wallet: str,
    ranking_payment: int,
) -> dict[str, object]:
    found = {
        "kind": kind,
        "signature": signature,
        "ad_account": ad_account,
        "category": category,
        "pay_wallet": pay_wallet,
        "ranking_payment": ranking_payment,
        "writes_balance": False,
    }
    if "balance" in found:
        raise SeenAdError("server_balance")
    return found


def _ready(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'seen_ad_signature'
        """
    ).fetchone()
    return found is not None


def _row(signature: str, row: sqlite3.Row | tuple) -> dict[str, object]:
    return {
        "kind": str(row[0]),
        "signature": signature,
        "ad_account": str(row[1]),
        "category": str(row[2]),
        "pay_wallet": str(row[3]),
        "ranking_payment": int(row[4]),
        "writes_balance": False,
    }


def lookup(conn: sqlite3.Connection, signature: object) -> dict[str, object] | None:
    """Return the stored row. A missing table is not created."""
    if type(signature) is not str or not _ready(conn):
        return None
    row = conn.execute(
        """
        SELECT kind, ad_account, category, pay_wallet, ranking_payment
        FROM seen_ad_signature
        WHERE signature = ?
        """,
        (signature,),
    ).fetchone()
    if row is None:
        return None
    return _row(signature, row)


def for_account(
    conn: sqlite3.Connection,
    ad_account: object,
    kind: str,
) -> list[dict[str, object]]:
    """Return stored rows for one ad account. A missing table is not created."""
    if type(ad_account) is not str or kind not in _KINDS or not _ready(conn):
        return []
    rows = conn.execute(
        """
        SELECT signature, kind, ad_account, category, pay_wallet, ranking_payment
        FROM seen_ad_signature
        WHERE ad_account = ? AND kind = ?
        ORDER BY signature ASC
        """,
        (ad_account, kind),
    ).fetchall()
    found: list[dict[str, object]] = []
    for row in rows:
        found.append(_row(str(row[0]), row[1:]))
    return found


def remember(
    conn: sqlite3.Connection,
    *,
    signature: object,
    kind: object,
    ad_account: object,
    category: object,
    pay_wallet: object,
    ranking_payment: object,
) -> dict[str, object]:
    """Store one ad signature. The same fields return that row."""
    if (
        type(signature) is bool
        or type(kind) is bool
        or type(ad_account) is bool
        or type(category) is bool
        or type(pay_wallet) is bool
        or type(ranking_payment) is bool
    ):
        raise SeenAdError("boolean_not_sighting")
    if type(kind) is not str or kind not in _KINDS:
        raise SeenAdError("unknown_kind")
    signed = _signature(signature)
    account = _wallet(ad_account)
    named = _category(category)
    payer = _wallet(pay_wallet)
    if payer == account:
        raise SeenAdError("invalid_wallet")
    ranking = _ranking(ranking_payment)
    ensure_schema(conn)
    existing = lookup(conn, signed)
    if existing is not None:
        if existing["kind"] != kind:
            raise SeenAdError("kind_mismatch")
        if existing["ad_account"] != account:
            raise SeenAdError("account_mismatch")
        if existing["category"] != named:
            raise SeenAdError("category_mismatch")
        if existing["pay_wallet"] != payer:
            raise SeenAdError("payer_mismatch")
        if existing["ranking_payment"] != ranking:
            raise SeenAdError("ranking_mismatch")
        return existing
    conn.execute(
        """
        INSERT INTO seen_ad_signature (
            signature, kind, ad_account, category, pay_wallet, ranking_payment
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (signed, kind, account, named, payer, ranking),
    )
    return _record(signed, kind, account, named, payer, ranking)
