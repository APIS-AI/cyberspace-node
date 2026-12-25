"""Store one live ownership row after an accepted ownership transfer.

The transfer rules live in sprawl_ownership.check_ownership_transfer.
A priced transfer is written only when a stored listed-item signature
matches the one open sol listing for that asset. A gift does not need
one. This module keeps one live_ownership row and does not hold SOL.
The signature text stays off that row.
"""

from __future__ import annotations

import json
import sqlite3

import sprawl_seen_fee as seen_fee
from sprawl_ownership import OwnershipTransferError, check_ownership_transfer


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_ownership (
            ownership_id TEXT PRIMARY KEY,
            asset_ref TEXT NOT NULL,
            owner_subject_id TEXT NOT NULL,
            owner_subject_type TEXT NOT NULL,
            prior_owner_subject_id TEXT NOT NULL,
            buyer_subject_id TEXT NOT NULL,
            acquired_via_event_id TEXT NOT NULL,
            acquired_at INTEGER NOT NULL,
            record_state TEXT NOT NULL,
            prior_visible INTEGER NOT NULL,
            signature_seen INTEGER NOT NULL,
            direct_gift INTEGER NOT NULL
        )
        """
    )


def _bit(value: object) -> int:
    return 1 if value else 0


def _call_kind(
    record_state: str,
    prior_owner_subject_id: str,
    buyer_subject_id: str,
) -> str:
    if (
        record_state == "active"
        and prior_owner_subject_id == ""
        and buyer_subject_id == ""
    ):
        return "open"
    if record_state == "pending_transfer":
        return "pending"
    if record_state == "suspended":
        return "suspend"
    if (
        record_state == "active"
        and prior_owner_subject_id != ""
        and buyer_subject_id != ""
    ):
        return "transfer"
    return "other"


def _stored_kind(
    record_state: object,
    buyer_subject_id: object,
    signature_seen: object,
    direct_gift: object,
) -> str:
    if (
        record_state == "active"
        and buyer_subject_id == ""
        and not signature_seen
        and not direct_gift
    ):
        return "opened"
    if record_state == "pending_transfer":
        return "pending"
    if record_state == "suspended":
        return "suspended"
    if record_state == "active":
        return "transferred"
    return "other"


_ALLOWED: dict[str, frozenset[str]] = {
    "opened": frozenset({"pending", "suspend", "transfer"}),
    "pending": frozenset({"transfer"}),
    "suspended": frozenset(),
    "transferred": frozenset(),
}


def _load_row(conn: sqlite3.Connection, ownership_id: str) -> tuple | None:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'live_ownership'"
    ).fetchone()
    if found is None:
        return None
    return conn.execute(
        """
        SELECT asset_ref, owner_subject_id, owner_subject_type,
               buyer_subject_id, record_state, signature_seen, direct_gift
        FROM live_ownership
        WHERE ownership_id = ?
        """,
        (ownership_id,),
    ).fetchone()


def _observe(
    *,
    ownership_id: str,
    asset_ref: str,
    owner_subject_id: str,
    owner_subject_type: str,
    prior_owner_subject_id: str,
    buyer_subject_id: str,
    acquired_via_event_id: str,
    acquired_at: int,
    record_state: str,
    prior_visible: bool,
    signature_seen: bool,
    direct_gift: bool,
    two_active: bool,
    holds_sol: bool,
    writes_balance: bool,
    timer_expired: bool,
) -> dict[str, object]:
    return check_ownership_transfer(
        ownership_id=ownership_id,
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        owner_subject_type=owner_subject_type,
        prior_owner_subject_id=prior_owner_subject_id,
        buyer_subject_id=buyer_subject_id,
        acquired_via_event_id=acquired_via_event_id,
        acquired_at=acquired_at,
        record_state=record_state,
        prior_visible=prior_visible,
        signature_seen=signature_seen,
        direct_gift=direct_gift,
        two_active=two_active,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        timer_expired=timer_expired,
    )


def _insert(conn: sqlite3.Connection, accepted: dict[str, object]) -> None:
    ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_ownership (
            ownership_id,
            asset_ref,
            owner_subject_id,
            owner_subject_type,
            prior_owner_subject_id,
            buyer_subject_id,
            acquired_via_event_id,
            acquired_at,
            record_state,
            prior_visible,
            signature_seen,
            direct_gift
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            accepted["ownership_id"],
            accepted["asset_ref"],
            accepted["owner_subject_id"],
            accepted["owner_subject_type"],
            accepted["prior_owner_subject_id"],
            accepted["buyer_subject_id"],
            accepted["acquired_via_event_id"],
            accepted["acquired_at"],
            accepted["record_state"],
            _bit(accepted["prior_visible"]),
            _bit(accepted["signature_seen"]),
            _bit(accepted["direct_gift"]),
        ),
    )


def _update(
    conn: sqlite3.Connection,
    accepted: dict[str, object],
    ownership_id: str,
    read_record_state: object,
) -> None:
    cursor = conn.execute(
        """
        UPDATE live_ownership
        SET owner_subject_id = ?,
            owner_subject_type = ?,
            prior_owner_subject_id = ?,
            buyer_subject_id = ?,
            acquired_via_event_id = ?,
            acquired_at = ?,
            record_state = ?,
            prior_visible = ?,
            signature_seen = ?,
            direct_gift = ?
        WHERE ownership_id = ? AND record_state = ?
        """,
        (
            accepted["owner_subject_id"],
            accepted["owner_subject_type"],
            accepted["prior_owner_subject_id"],
            accepted["buyer_subject_id"],
            accepted["acquired_via_event_id"],
            accepted["acquired_at"],
            accepted["record_state"],
            _bit(accepted["prior_visible"]),
            _bit(accepted["signature_seen"]),
            _bit(accepted["direct_gift"]),
            ownership_id,
            read_record_state,
        ),
    )
    if cursor.rowcount != 1:
        raise OwnershipTransferError("ownership_missing")


def _open_sol_listings(
    conn: sqlite3.Connection,
    asset_ref: str,
) -> list[tuple[int, str]]:
    ready = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_listing'
        """
    ).fetchone()
    if ready is None:
        return []
    rows = conn.execute(
        """
        SELECT asset_refs, listed_price, listing_wallet
        FROM live_listing
        WHERE status = 'listing_open' AND payment = 'sol'
        """
    ).fetchall()
    found: list[tuple[int, str]] = []
    for raw, price, wallet in rows:
        try:
            assets = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            continue
        if (
            isinstance(assets, list)
            and asset_ref in assets
            and type(price) is int
            and isinstance(wallet, str)
        ):
            found.append((price, wallet))
    return found


def _require_listed_signature(
    conn: sqlite3.Connection,
    asset_ref: str,
    fee_signature: object,
) -> None:
    listings = _open_sol_listings(conn, asset_ref)
    if len(listings) == 0:
        raise OwnershipTransferError("listing_missing")
    if len(listings) > 1:
        raise OwnershipTransferError("listing_ambiguous")
    price, wallet = listings[0]
    stored = seen_fee.lookup(conn, fee_signature)
    if stored is None or stored.get("kind") != "listed_item":
        raise OwnershipTransferError("signature_not_seen")
    if stored["recipient_wallet"] != wallet:
        raise OwnershipTransferError("recipient_mismatch")
    if stored["principal"] != price:
        raise OwnershipTransferError("principal_mismatch")


def store_ownership(
    conn: sqlite3.Connection,
    *,
    ownership_id: str,
    asset_ref: str,
    owner_subject_id: str,
    owner_subject_type: str,
    prior_owner_subject_id: str,
    buyer_subject_id: str,
    acquired_via_event_id: str,
    acquired_at: int,
    record_state: str,
    prior_visible: bool,
    signature_seen: bool,
    direct_gift: bool,
    two_active: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    timer_expired: bool = False,
    fee_signature: str | None = None,
) -> dict[str, object]:
    row = _load_row(conn, ownership_id)
    observed = dict(
        ownership_id=ownership_id,
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        owner_subject_type=owner_subject_type,
        prior_owner_subject_id=prior_owner_subject_id,
        buyer_subject_id=buyer_subject_id,
        acquired_via_event_id=acquired_via_event_id,
        acquired_at=acquired_at,
        record_state=record_state,
        prior_visible=prior_visible,
        signature_seen=signature_seen,
        direct_gift=direct_gift,
        two_active=two_active,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        timer_expired=timer_expired,
    )
    if row is None:
        accepted = _observe(**observed)
        if accepted["event"] != "ownership_opened":
            raise OwnershipTransferError("ownership_missing")
        _insert(conn, accepted)
        return accepted

    (
        stored_asset,
        stored_owner,
        stored_type,
        stored_buyer,
        stored_state,
        stored_seen,
        stored_gift,
    ) = row
    stored_kind = _stored_kind(stored_state, stored_buyer, stored_seen, stored_gift)
    call_kind = _call_kind(record_state, prior_owner_subject_id, buyer_subject_id)
    if call_kind not in _ALLOWED.get(stored_kind, frozenset()):
        raise OwnershipTransferError("status_mismatch")
    if asset_ref != stored_asset:
        raise OwnershipTransferError("ownership_mismatch")
    if call_kind in {"pending", "suspend"}:
        if owner_subject_id != stored_owner or owner_subject_type != stored_type:
            raise OwnershipTransferError("ownership_mismatch")
    elif call_kind == "transfer" and prior_owner_subject_id != stored_owner:
        raise OwnershipTransferError("ownership_mismatch")
    accepted = _observe(**observed)
    if (
        accepted["event"] == "ownership_transferred"
        and accepted["signature_seen"] is True
        and accepted["direct_gift"] is False
    ):
        _require_listed_signature(conn, asset_ref, fee_signature)
    _update(conn, accepted, ownership_id, stored_state)
    return accepted
