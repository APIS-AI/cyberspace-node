"""One seen rent-open or rent-release signature.

The node stores the signature, the kind, the contract, the two wallets, and
the principal. The same signature returns that row. A different kind,
contract, wallet, or principal does not rewrite it. A boolean is not a
sighting. This module does not call Solana, does not keep a balance, and
does not lock a room.
"""

from __future__ import annotations

import re
import sqlite3


_SIGNATURE_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{87,88}$")
_WALLET_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
_KINDS = frozenset({"rent_open", "rent_release"})


class SeenRentError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the seen rent table. Its columns are not a balance."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS seen_rent_signature (
            signature TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            contract_id TEXT NOT NULL,
            renter_wallet TEXT NOT NULL,
            landlord_wallet TEXT NOT NULL,
            principal INTEGER NOT NULL
        )
        """
    )


def _signature(value: object) -> str:
    if type(value) is not str or _SIGNATURE_RE.fullmatch(value) is None:
        raise SeenRentError("invalid_signature")
    return value


def _wallet(value: object) -> str:
    if type(value) is not str or _WALLET_RE.fullmatch(value) is None:
        raise SeenRentError("invalid_wallet")
    return value


def _principal(value: object) -> int:
    if type(value) is not int or value < 1:
        raise SeenRentError("bad_principal")
    return value


def _contract(value: object) -> str:
    if type(value) is not str or value == "" or value != value.strip():
        raise SeenRentError("contract_missing")
    return value


def _record(
    signature: str,
    kind: str,
    contract_id: str,
    renter_wallet: str,
    landlord_wallet: str,
    principal: int,
) -> dict[str, object]:
    found = {
        "kind": kind,
        "signature": signature,
        "contract_id": contract_id,
        "renter_wallet": renter_wallet,
        "landlord_wallet": landlord_wallet,
        "principal": principal,
        "writes_balance": False,
    }
    if "balance" in found:
        raise SeenRentError("server_balance")
    return found


def _ready(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'seen_rent_signature'
        """
    ).fetchone()
    return found is not None


def _row(signature: str, row: sqlite3.Row | tuple) -> dict[str, object]:
    return {
        "kind": str(row[0]),
        "signature": signature,
        "contract_id": str(row[1]),
        "renter_wallet": str(row[2]),
        "landlord_wallet": str(row[3]),
        "principal": int(row[4]),
        "writes_balance": False,
    }


def lookup(conn: sqlite3.Connection, signature: object) -> dict[str, object] | None:
    """Return the stored row. A missing table is not created."""
    if type(signature) is not str or not _ready(conn):
        return None
    row = conn.execute(
        """
        SELECT kind, contract_id, renter_wallet, landlord_wallet, principal
        FROM seen_rent_signature
        WHERE signature = ?
        """,
        (signature,),
    ).fetchone()
    if row is None:
        return None
    return _row(signature, row)


def for_contract(
    conn: sqlite3.Connection,
    contract_id: object,
    kind: str,
) -> list[dict[str, object]]:
    """Return stored rows for one contract. A missing table is not created."""
    if type(contract_id) is not str or kind not in _KINDS or not _ready(conn):
        return []
    rows = conn.execute(
        """
        SELECT signature, kind, contract_id, renter_wallet, landlord_wallet, principal
        FROM seen_rent_signature
        WHERE contract_id = ? AND kind = ?
        ORDER BY signature ASC
        """,
        (contract_id, kind),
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
    contract_id: object,
    renter_wallet: object,
    landlord_wallet: object,
    principal: object,
) -> dict[str, object]:
    """Store one rent signature. The same fields return that row."""
    if (
        type(signature) is bool
        or type(kind) is bool
        or type(contract_id) is bool
        or type(renter_wallet) is bool
        or type(landlord_wallet) is bool
        or type(principal) is bool
    ):
        raise SeenRentError("boolean_not_sighting")
    if type(kind) is not str or kind not in _KINDS:
        raise SeenRentError("unknown_kind")
    signed = _signature(signature)
    contract = _contract(contract_id)
    renter = _wallet(renter_wallet)
    landlord = _wallet(landlord_wallet)
    if renter == landlord:
        raise SeenRentError("invalid_wallet")
    amount = _principal(principal)
    ensure_schema(conn)
    existing = lookup(conn, signed)
    if existing is not None:
        if existing["kind"] != kind:
            raise SeenRentError("kind_mismatch")
        if existing["contract_id"] != contract:
            raise SeenRentError("contract_mismatch")
        if existing["renter_wallet"] != renter:
            raise SeenRentError("renter_mismatch")
        if existing["landlord_wallet"] != landlord:
            raise SeenRentError("landlord_mismatch")
        if existing["principal"] != amount:
            raise SeenRentError("principal_mismatch")
        return existing
    conn.execute(
        """
        INSERT INTO seen_rent_signature (
            signature, kind, contract_id, renter_wallet, landlord_wallet, principal
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (signed, kind, contract, renter, landlord, amount),
    )
    return _record(signed, kind, contract, renter, landlord, amount)
