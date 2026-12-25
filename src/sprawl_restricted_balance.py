"""A restricted spend, receipt, or issue.

The identity server publishes an allowlist. This module debits or credits one
published balance, and it can record a new balance. A spend or a receipt does
not create a missing balance table. Neither path debits another balance,
credits a commerce account, or calls Solana. This module does not load the
identity tree, does not edit an allowlist, and does not read a sanction.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

_SPEND_KINDS = frozenset({"transfer", "withdrawal", "wrap", "unwrap"})


class AllowlistError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def issue_restricted_balance(
    conn: sqlite3.Connection,
    *,
    balance_id: str,
    issuer_identity_id: str,
    owner_identity_id: str,
    allowlist_id: str,
    amount: str,
    payout_wallet: dict[str, str | None],
    incoming: list[dict[str, str | None]] | None = None,
    expires_at: str | None = None,
    lifetime_seconds: int | None = None,
    now: str | None = None,
) -> dict[str, Any]:
    """Record one restricted balance. A repeat returns the stored balance."""
    _ensure_schema(conn)
    balance_id = _required(balance_id, "balance_id")
    existing = _fetch_balance(conn, balance_id)
    if existing is not None:
        return existing
    issuer_identity_id = _required(issuer_identity_id, "issuer_identity_id")
    owner_identity_id = _required(owner_identity_id, "owner_identity_id")
    if issuer_identity_id == owner_identity_id:
        raise AllowlistError("issuer_is_owner")
    allowlist_id = _required(allowlist_id, "allowlist_id")
    wallet = _one_destination(payout_wallet)
    stored_incoming = _destinations(incoming, invalid_code="incoming_invalid")
    current = _fetch_allowlist(conn, allowlist_id)
    if current is None:
        _create_allowlist(
            conn,
            allowlist_id=allowlist_id,
            owner_identity_id=owner_identity_id,
            destinations=[wallet],
            incoming=stored_incoming,
            editor="issuer",
        )
    else:
        if current["owner_identity_id"] != owner_identity_id:
            raise AllowlistError("allowlist_owner_mismatch")
        if current["destinations"] != [wallet]:
            raise AllowlistError("payout_wallet_mismatch")
        if stored_incoming and current["incoming"] != stored_incoming:
            raise AllowlistError("incoming_mismatch")
    return _create_balance(
        conn,
        balance_id=balance_id,
        owner_identity_id=owner_identity_id,
        allowlist_id=allowlist_id,
        amount=amount,
        issuer_identity_id=issuer_identity_id,
        expires_at=_issued_expiry(
            expires_at=expires_at,
            lifetime_seconds=lifetime_seconds,
            now=now,
        ),
    )


def spend_restricted_balance(
    conn: sqlite3.Connection,
    *,
    balance_id: str,
    owner_identity_id: str,
    destination: str,
    amount: str,
    kind: str,
    client_request_id: str,
    now: str | None = None,
) -> dict[str, Any]:
    """Debit one restricted balance for a listed destination.

    The caller may already have a transaction open. This function does not
    commit that transaction. A refused spend leaves the balance as it was.
    """
    kind = _kind(kind)
    balance_id = _required(balance_id, "balance_id")
    owner_identity_id = _required(owner_identity_id, "owner_identity_id")
    client_request_id = _required(client_request_id, "client_request_id")
    destination = _required(destination, "destination_not_allowed")
    stored_amount = _amount(amount, allow_zero=False)
    owns = not conn.in_transaction
    if owns:
        conn.execute("BEGIN IMMEDIATE")
    try:
        result = _apply_spend(
            conn,
            balance_id=balance_id,
            owner_identity_id=owner_identity_id,
            destination=destination,
            amount=stored_amount,
            kind=kind,
            client_request_id=client_request_id,
            now=now,
        )
    except Exception:
        if owns:
            conn.rollback()
        raise
    if owns:
        conn.commit()
    return result


def receive_restricted_balance(
    conn: sqlite3.Connection,
    *,
    balance_id: str,
    owner_identity_id: str,
    source: str,
    amount: str,
    client_request_id: str,
    now: str | None = None,
) -> dict[str, Any]:
    """Credit one restricted balance from an incoming wallet.

    The caller may already have a transaction open. This function does not
    commit that transaction. A refused receipt leaves the balance as it was.
    """
    balance_id = _required(balance_id, "balance_id")
    owner_identity_id = _required(owner_identity_id, "owner_identity_id")
    client_request_id = _required(client_request_id, "client_request_id")
    source = _required(source, "source_not_allowed")
    stored_amount = _amount(amount, allow_zero=False)
    owns = not conn.in_transaction
    if owns:
        conn.execute("BEGIN IMMEDIATE")
    try:
        result = _apply_receipt(
            conn,
            balance_id=balance_id,
            owner_identity_id=owner_identity_id,
            source=source,
            amount=stored_amount,
            client_request_id=client_request_id,
            now=now,
        )
    except Exception:
        if owns:
            conn.rollback()
        raise
    if owns:
        conn.commit()
    return result


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS wallet_allowlists (
            allowlist_id TEXT PRIMARY KEY,
            owner_identity_id TEXT NOT NULL,
            destinations_json TEXT NOT NULL,
            incoming_json TEXT NOT NULL DEFAULT '[]',
            editor TEXT NOT NULL
        )
        """
    )
    columns = {
        str(row["name"])
        for row in conn.execute("PRAGMA table_info(wallet_allowlists)")
    }
    if "incoming_json" not in columns:
        conn.execute(
            "ALTER TABLE wallet_allowlists ADD COLUMN incoming_json TEXT NOT NULL DEFAULT '[]'"
        )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS restricted_balances (
            balance_id TEXT PRIMARY KEY,
            owner_identity_id TEXT NOT NULL,
            allowlist_id TEXT NOT NULL,
            amount TEXT NOT NULL,
            issuer_identity_id TEXT NOT NULL,
            expires_at TEXT
        )
        """
    )
    balance_columns = {
        str(row["name"])
        for row in conn.execute("PRAGMA table_info(restricted_balances)")
    }
    if "expires_at" not in balance_columns:
        conn.execute("ALTER TABLE restricted_balances ADD COLUMN expires_at TEXT")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS restricted_spends (
            spend_id TEXT PRIMARY KEY,
            balance_id TEXT NOT NULL,
            owner_identity_id TEXT NOT NULL,
            client_request_id TEXT NOT NULL,
            destination TEXT NOT NULL,
            amount TEXT NOT NULL,
            kind TEXT NOT NULL,
            UNIQUE (owner_identity_id, client_request_id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS restricted_receipts (
            receipt_id TEXT PRIMARY KEY,
            balance_id TEXT NOT NULL,
            owner_identity_id TEXT NOT NULL,
            client_request_id TEXT NOT NULL,
            source TEXT NOT NULL,
            amount TEXT NOT NULL,
            UNIQUE (owner_identity_id, client_request_id)
        )
        """
    )
    conn.commit()


def _create_allowlist(
    conn: sqlite3.Connection,
    *,
    allowlist_id: str,
    owner_identity_id: str,
    destinations: list[dict[str, str | None]] | None,
    editor: str,
    incoming: list[dict[str, str | None]] | None,
) -> dict[str, Any]:
    _ensure_schema(conn)
    allowlist_id = _required(allowlist_id, "allowlist_id")
    existing = _fetch_allowlist(conn, allowlist_id)
    if existing is not None:
        return existing
    owner_identity_id = _required(owner_identity_id, "owner_identity_id")
    editor = _editor(editor)
    stored = _destinations(destinations)
    stored_incoming = _destinations(incoming, invalid_code="incoming_invalid")
    conn.execute(
        """
        INSERT INTO wallet_allowlists (
            allowlist_id, owner_identity_id, destinations_json, incoming_json, editor
        ) VALUES (?, ?, ?, ?, ?)
        """,
        (
            allowlist_id,
            owner_identity_id,
            json.dumps(stored),
            json.dumps(stored_incoming),
            editor,
        ),
    )
    conn.commit()
    row = _fetch_allowlist(conn, allowlist_id)
    if row is None:
        raise AllowlistError("allowlist_not_found")
    return row


def _create_balance(
    conn: sqlite3.Connection,
    *,
    balance_id: str,
    owner_identity_id: str,
    allowlist_id: str,
    amount: str,
    issuer_identity_id: str,
    expires_at: str | None,
) -> dict[str, Any]:
    _ensure_schema(conn)
    balance_id = _required(balance_id, "balance_id")
    existing = _fetch_balance(conn, balance_id)
    if existing is not None:
        return existing
    owner_identity_id = _required(owner_identity_id, "owner_identity_id")
    issuer_identity_id = _required(issuer_identity_id, "issuer_identity_id")
    if issuer_identity_id == owner_identity_id:
        raise AllowlistError("issuer_is_owner")
    allowlist_id = _required(allowlist_id, "allowlist_id")
    if _fetch_allowlist(conn, allowlist_id) is None:
        raise AllowlistError("allowlist_not_found")
    stored_amount = _amount(amount, allow_zero=False)
    conn.execute(
        """
        INSERT INTO restricted_balances (
            balance_id, owner_identity_id, allowlist_id, amount, issuer_identity_id, expires_at
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            balance_id,
            owner_identity_id,
            allowlist_id,
            stored_amount,
            issuer_identity_id,
            expires_at,
        ),
    )
    conn.commit()
    row = _fetch_balance(conn, balance_id)
    if row is None:
        raise AllowlistError("balance_not_found")
    return row


def _apply_spend(
    conn: sqlite3.Connection,
    *,
    balance_id: str,
    owner_identity_id: str,
    destination: str,
    amount: str,
    kind: str,
    client_request_id: str,
    now: str | None,
) -> dict[str, Any]:
    conn.row_factory = sqlite3.Row
    if not _table_ready(conn, "restricted_balances"):
        raise AllowlistError("balance_not_found")
    if not _table_ready(conn, "restricted_spends"):
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS restricted_spends (
                spend_id TEXT PRIMARY KEY,
                balance_id TEXT NOT NULL,
                owner_identity_id TEXT NOT NULL,
                client_request_id TEXT NOT NULL,
                destination TEXT NOT NULL,
                amount TEXT NOT NULL,
                kind TEXT NOT NULL,
                UNIQUE (owner_identity_id, client_request_id)
            )
            """
        )
    existing = conn.execute(
        """
        SELECT * FROM restricted_spends
        WHERE owner_identity_id = ? AND client_request_id = ?
        """,
        (owner_identity_id, client_request_id),
    ).fetchone()
    if existing is not None:
        if (
            str(existing["balance_id"]) != balance_id
            or str(existing["destination"]) != destination
            or str(existing["amount"]) != amount
            or str(existing["kind"]) != kind
        ):
            raise AllowlistError("client_request_conflict")
        return _spend_dict(existing)
    balance = _fetch_balance(conn, balance_id)
    if balance is None:
        raise AllowlistError("balance_not_found")
    if balance["owner_identity_id"] != owner_identity_id:
        raise AllowlistError("owner_mismatch")
    if _balance_expired(balance, now):
        raise AllowlistError("balance_expired")
    current = Decimal(balance["amount"])
    spending = Decimal(amount)
    if spending > current:
        raise AllowlistError("insufficient_balance")
    if not _destination_listed(conn, balance["allowlist_id"], destination):
        raise AllowlistError("destination_not_allowed")
    remaining = format(current - spending, "f")
    updated = conn.execute(
        """
        UPDATE restricted_balances
        SET amount = ?
        WHERE balance_id = ? AND amount = ?
        """,
        (remaining, balance_id, balance["amount"]),
    )
    if updated.rowcount != 1:
        raise AllowlistError("insufficient_balance")
    spend_id = str(uuid.uuid4())
    try:
        conn.execute(
            """
            INSERT INTO restricted_spends (
                spend_id, balance_id, owner_identity_id, client_request_id,
                destination, amount, kind
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                spend_id,
                balance_id,
                owner_identity_id,
                client_request_id,
                destination,
                amount,
                kind,
            ),
        )
    except sqlite3.IntegrityError as exc:
        raise AllowlistError("client_request_conflict") from exc
    row = conn.execute(
        "SELECT * FROM restricted_spends WHERE spend_id = ?",
        (spend_id,),
    ).fetchone()
    if row is None:
        raise AllowlistError("balance_not_found")
    return _spend_dict(row)


def _apply_receipt(
    conn: sqlite3.Connection,
    *,
    balance_id: str,
    owner_identity_id: str,
    source: str,
    amount: str,
    client_request_id: str,
    now: str | None,
) -> dict[str, Any]:
    conn.row_factory = sqlite3.Row
    if not _table_ready(conn, "restricted_balances"):
        raise AllowlistError("balance_not_found")
    if not _table_ready(conn, "restricted_receipts"):
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS restricted_receipts (
                receipt_id TEXT PRIMARY KEY,
                balance_id TEXT NOT NULL,
                owner_identity_id TEXT NOT NULL,
                client_request_id TEXT NOT NULL,
                source TEXT NOT NULL,
                amount TEXT NOT NULL,
                UNIQUE (owner_identity_id, client_request_id)
            )
            """
        )
    existing = conn.execute(
        """
        SELECT * FROM restricted_receipts
        WHERE owner_identity_id = ? AND client_request_id = ?
        """,
        (owner_identity_id, client_request_id),
    ).fetchone()
    if existing is not None:
        if (
            str(existing["balance_id"]) != balance_id
            or str(existing["source"]) != source
            or str(existing["amount"]) != amount
        ):
            raise AllowlistError("client_request_conflict")
        return _receipt_dict(existing)
    balance = _fetch_balance(conn, balance_id)
    if balance is None:
        raise AllowlistError("balance_not_found")
    if balance["owner_identity_id"] != owner_identity_id:
        raise AllowlistError("owner_mismatch")
    if _balance_expired(balance, now):
        raise AllowlistError("balance_expired")
    allowlist = _fetch_allowlist(conn, balance["allowlist_id"])
    if allowlist is None or not _wallet_listed(allowlist["incoming"], source):
        raise AllowlistError("source_not_allowed")
    current = Decimal(balance["amount"])
    credited = format(current + Decimal(amount), "f")
    updated = conn.execute(
        """
        UPDATE restricted_balances
        SET amount = ?
        WHERE balance_id = ? AND amount = ?
        """,
        (credited, balance_id, balance["amount"]),
    )
    if updated.rowcount != 1:
        raise AllowlistError("balance_not_found")
    receipt_id = str(uuid.uuid4())
    try:
        conn.execute(
            """
            INSERT INTO restricted_receipts (
                receipt_id, balance_id, owner_identity_id, client_request_id,
                source, amount
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (receipt_id, balance_id, owner_identity_id, client_request_id, source, amount),
        )
    except sqlite3.IntegrityError as exc:
        raise AllowlistError("client_request_conflict") from exc
    row = conn.execute(
        "SELECT * FROM restricted_receipts WHERE receipt_id = ?",
        (receipt_id,),
    ).fetchone()
    if row is None:
        raise AllowlistError("balance_not_found")
    return _receipt_dict(row)


def _table_ready(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (name,),
    ).fetchone()
    return row is not None


def _destination_listed(conn: sqlite3.Connection, allowlist_id: str, destination: str) -> bool:
    allowlist = _fetch_allowlist(conn, allowlist_id)
    if allowlist is None:
        return False
    return _wallet_listed(allowlist["destinations"], destination)


def _wallet_listed(items: list[dict[str, str | None]], wallet: str) -> bool:
    for item in items:
        if wallet == item["canonical_identity_id"] or wallet == item["solana_address"]:
            return True
    return False


def _spend_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "spend_id": row["spend_id"],
        "balance_id": row["balance_id"],
        "owner_identity_id": row["owner_identity_id"],
        "client_request_id": row["client_request_id"],
        "destination": row["destination"],
        "amount": row["amount"],
        "kind": row["kind"],
    }


def _receipt_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "receipt_id": row["receipt_id"],
        "balance_id": row["balance_id"],
        "owner_identity_id": row["owner_identity_id"],
        "client_request_id": row["client_request_id"],
        "source": row["source"],
        "amount": row["amount"],
    }


def _kind(value: str) -> str:
    text = _required(value, "invalid_kind")
    if text not in _SPEND_KINDS:
        raise AllowlistError("invalid_kind")
    return text


def _issued_expiry(
    *,
    expires_at: str | None,
    lifetime_seconds: int | None,
    now: str | None,
) -> str | None:
    if expires_at is None and lifetime_seconds is None:
        return None
    if expires_at is not None and lifetime_seconds is not None:
        raise AllowlistError("lifetime_conflict")
    moment = _moment(now)
    if lifetime_seconds is not None:
        if isinstance(lifetime_seconds, bool) or not isinstance(lifetime_seconds, int) or lifetime_seconds <= 0:
            raise AllowlistError("lifetime_invalid")
        return (moment + timedelta(seconds=lifetime_seconds)).isoformat()
    if not isinstance(expires_at, str) or not expires_at.strip():
        raise AllowlistError("lifetime_invalid")
    parsed = _parse_time(expires_at.strip())
    if parsed is None or parsed <= moment:
        raise AllowlistError("lifetime_invalid")
    return parsed.isoformat()


def _balance_expired(balance: dict[str, Any], now: str | None) -> bool:
    expires_at = balance.get("expires_at")
    if not isinstance(expires_at, str) or not expires_at.strip():
        return False
    return _expired(expires_at.strip(), _moment(now))


def _moment(now: str | None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if not isinstance(now, str) or not now.strip():
        raise AllowlistError("invalid_time")
    parsed = _parse_time(now.strip())
    if parsed is None:
        raise AllowlistError("invalid_time")
    return parsed


def _expired(expires_at: str, now: datetime) -> bool:
    parsed = _parse_time(expires_at)
    if parsed is None:
        return False
    return parsed <= now


def _parse_time(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _stored_expiry(row: sqlite3.Row) -> str | None:
    if "expires_at" not in row.keys():
        return None
    value = row["expires_at"]
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()


def _fetch_allowlist(conn: sqlite3.Connection, allowlist_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM wallet_allowlists WHERE allowlist_id = ?",
        (allowlist_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "allowlist_id": row["allowlist_id"],
        "owner_identity_id": row["owner_identity_id"],
        "destinations": _stored_wallets(row, "destinations_json"),
        "incoming": _stored_wallets(row, "incoming_json"),
        "editor": row["editor"],
    }


def _stored_wallets(row: sqlite3.Row, column: str) -> list[dict[str, str | None]]:
    if column not in row.keys():
        return []
    raw = row[column]
    if not isinstance(raw, str) or not raw.strip():
        return []
    loaded = json.loads(raw)
    if not isinstance(loaded, list):
        return []
    return loaded


def _fetch_balance(conn: sqlite3.Connection, balance_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM restricted_balances WHERE balance_id = ?",
        (balance_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "balance_id": row["balance_id"],
        "owner_identity_id": row["owner_identity_id"],
        "allowlist_id": row["allowlist_id"],
        "amount": row["amount"],
        "issuer_identity_id": row["issuer_identity_id"],
        "expires_at": _stored_expiry(row),
    }


def _destinations(
    values: list[dict[str, str | None]] | None,
    *,
    invalid_code: str = "destinations_invalid",
) -> list[dict[str, str | None]]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise AllowlistError(invalid_code)
    cleaned = [_one_destination(item) for item in values]
    unique: list[dict[str, str | None]] = []
    for item in cleaned:
        if item in unique:
            raise AllowlistError("destination_exists")
        unique.append(item)
    return unique


def _one_destination(value: dict[str, str | None]) -> dict[str, str | None]:
    if not isinstance(value, dict):
        raise AllowlistError("destination_incomplete")
    canonical = _blank_to_none(value.get("canonical_identity_id"), "destination_incomplete")
    solana = _blank_to_none(value.get("solana_address"), "destination_incomplete")
    if canonical is None and solana is None:
        raise AllowlistError("destination_incomplete")
    return {"canonical_identity_id": canonical, "solana_address": solana}


def _editor(value: str) -> str:
    text = _required(value, "editor_invalid")
    if text not in {"owner", "issuer"}:
        raise AllowlistError("editor_invalid")
    return text


def _amount(value: str, *, allow_zero: bool) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AllowlistError("amount_invalid")
    try:
        number = Decimal(value.strip())
    except InvalidOperation as exc:
        raise AllowlistError("amount_invalid") from exc
    if not number.is_finite():
        raise AllowlistError("amount_invalid")
    if number < 0 or (number == 0 and not allow_zero):
        raise AllowlistError("amount_not_positive")
    return format(number, "f")


def _required(value: str, code: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AllowlistError(code)
    return value.strip()


def _blank_to_none(value: Any, code: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise AllowlistError(code)
    text = value.strip()
    return text or None
