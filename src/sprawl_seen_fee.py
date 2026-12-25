"""One seen listed-item or portal signature.

The node stores the signature, the kind, the recipient wallet, and the
principal. The same signature returns that row. A different principal,
recipient, or kind does not rewrite it. A boolean is not a sighting.
This module does not call Solana, does not keep a balance, and does not
move an item.
"""

from __future__ import annotations

import re
import sqlite3


_SIGNATURE_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{87,88}$")
_WALLET_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
_KINDS = frozenset({"listed_item", "portal"})
_KIND = "listed_item"


class SeenFeeError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the seen signature table. Its columns are not a balance."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS seen_fee_signature (
            signature TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            recipient_wallet TEXT NOT NULL,
            principal INTEGER NOT NULL
        )
        """
    )


def _signature(value: object) -> str:
    if type(value) is not str or _SIGNATURE_RE.fullmatch(value) is None:
        raise SeenFeeError("invalid_signature")
    return value


def _wallet(value: object) -> str:
    if type(value) is not str or _WALLET_RE.fullmatch(value) is None:
        raise SeenFeeError("invalid_wallet")
    return value


def _principal(value: object) -> int:
    if type(value) is not int or value < 1:
        raise SeenFeeError("bad_principal")
    return value


def _record(signature: str, wallet: str, principal: int, kind: str) -> dict[str, object]:
    found = {
        "kind": kind,
        "signature": signature,
        "recipient_wallet": wallet,
        "principal": principal,
        "writes_balance": False,
    }
    if "balance" in found:
        raise SeenFeeError("server_balance")
    return found


def _ready(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'seen_fee_signature'
        """
    ).fetchone()
    return found is not None


def lookup(conn: sqlite3.Connection, signature: object) -> dict[str, object] | None:
    """Return the stored row. A missing table is not created."""
    if type(signature) is not str or not _ready(conn):
        return None
    row = conn.execute(
        """
        SELECT kind, recipient_wallet, principal
        FROM seen_fee_signature
        WHERE signature = ?
        """,
        (signature,),
    ).fetchone()
    if row is None:
        return None
    return {
        "kind": str(row[0]),
        "signature": signature,
        "recipient_wallet": str(row[1]),
        "principal": int(row[2]),
        "writes_balance": False,
    }


def remember(
    conn: sqlite3.Connection,
    *,
    signature: object,
    recipient_wallet: object,
    principal: object,
    kind: object = _KIND,
) -> dict[str, object]:
    """Store one signature. The same fields return that row."""
    if (
        type(signature) is bool
        or type(recipient_wallet) is bool
        or type(principal) is bool
        or type(kind) is bool
    ):
        raise SeenFeeError("boolean_not_sighting")
    if type(kind) is not str or kind not in _KINDS:
        raise SeenFeeError("unknown_kind")
    signed = _signature(signature)
    wallet = _wallet(recipient_wallet)
    amount = _principal(principal)
    ensure_schema(conn)
    existing = lookup(conn, signed)
    if existing is not None:
        if existing["kind"] != kind:
            raise SeenFeeError("kind_mismatch")
        if existing["recipient_wallet"] != wallet:
            raise SeenFeeError("recipient_mismatch")
        if existing["principal"] != amount:
            raise SeenFeeError("principal_mismatch")
        return existing
    conn.execute(
        """
        INSERT INTO seen_fee_signature (
            signature, kind, recipient_wallet, principal
        ) VALUES (?, ?, ?, ?)
        """,
        (signed, kind, wallet, amount),
    )
    return _record(signed, wallet, amount, kind)
