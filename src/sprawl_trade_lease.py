"""Observe an item lease.

protocol/specs/SPRAWL_TRADE_AND_MARKET_SPEC_V1.md sections 4.5, 7.5, 9, 11, and 12.
Ownership stays with the owner. The lessee receives possession for the term.
A lease does not silently transfer ownership. Recall is blocked only when the
lease says so, and the blocking record is this lease id. This lease does not
hold SOL. Parcel rent is SPRAWL_RENT_PROGRAM_SPEC_V1.md. This module writes
nothing.
"""

from __future__ import annotations


class TradeLeaseError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _name(value: object, code: str) -> str:
    if not isinstance(value, str) or value == "":
        raise TradeLeaseError(code)
    return value


def _assets(asset_refs: object) -> tuple[str, ...]:
    if type(asset_refs) is not list or len(asset_refs) == 0:
        raise TradeLeaseError("asset_missing")
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in asset_refs:
        if not isinstance(item, str) or item == "":
            raise TradeLeaseError("asset_missing")
        if item in seen:
            raise TradeLeaseError("repeated_asset")
        seen.add(item)
        cleaned.append(item)
    return tuple(cleaned)


def _window(*, started_at: object, expires_at: object) -> tuple[int, int]:
    if (
        type(started_at) is not int
        or type(expires_at) is not int
        or expires_at <= started_at
    ):
        raise TradeLeaseError("bad_time")
    return started_at, expires_at


def _ended(*, ended_at: object, expires_at: object) -> tuple[int, int]:
    if type(ended_at) is not int or type(expires_at) is not int:
        raise TradeLeaseError("bad_time")
    return ended_at, expires_at


def _flag(value: object) -> bool:
    if type(value) is not bool:
        raise TradeLeaseError("bad_recall")
    return value


def _refuse_start(
    *,
    parcel_rent: bool,
    holds_sol: bool,
    writes_balance: bool,
    transfers_ownership: bool,
) -> None:
    if parcel_rent:
        raise TradeLeaseError("parcel_rent")
    if holds_sol:
        raise TradeLeaseError("holds_sol")
    if writes_balance:
        raise TradeLeaseError("server_balance")
    if transfers_ownership:
        raise TradeLeaseError("ownership_stays")


def _refuse_end(
    *,
    holds_sol: bool,
    writes_balance: bool,
    transfers_ownership: bool,
) -> None:
    if holds_sol:
        raise TradeLeaseError("holds_sol")
    if writes_balance:
        raise TradeLeaseError("server_balance")
    if transfers_ownership:
        raise TradeLeaseError("ownership_stays")


def check_lease_start(
    *,
    lease_id: str,
    owner_subject_id: str,
    lessee_subject_id: str,
    asset_refs: list[str],
    lease_scope: str,
    status: str,
    started_at: int,
    expires_at: int,
    recall_blocked: bool,
    possession_subject_id: str,
    parcel_rent: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    transfers_ownership: bool = False,
) -> dict[str, object]:
    """Accept one open item lease. Ownership stays. Possession moves."""
    _refuse_start(
        parcel_rent=parcel_rent,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        transfers_ownership=transfers_ownership,
    )
    lease = _name(lease_id, "lease_missing")
    owner = _name(owner_subject_id, "owner_missing")
    lessee = _name(lessee_subject_id, "lessee_missing")
    if owner == lessee:
        raise TradeLeaseError("same_party")
    assets = _assets(asset_refs)
    scope = _name(lease_scope, "scope_missing")
    if status != "lease_open":
        raise TradeLeaseError("status_not_open")
    opened_at, closes_at = _window(started_at=started_at, expires_at=expires_at)
    blocked = _flag(recall_blocked)
    if possession_subject_id != lessee:
        raise TradeLeaseError("possession_mismatch")
    return {
        "kind": "lease_started",
        "lease_id": lease,
        "owner_subject_id": owner,
        "lessee_subject_id": lessee,
        "asset_refs": assets,
        "lease_scope": scope,
        "status": "lease_open",
        "started_at": opened_at,
        "expires_at": closes_at,
        "event": "market.lease_started",
        "recall_blocked": blocked,
        "blocking_lease_id": lease if blocked else "",
        "possession_subject_id": lessee,
        "holds_sol": False,
        "writes_balance": False,
        "transfers_ownership": False,
        "parcel_rent": False,
    }


def check_lease_end(
    *,
    lease_id: str,
    owner_subject_id: str,
    lessee_subject_id: str,
    from_status: str,
    ended_at: int,
    expires_at: int,
    possession_subject_id: str,
    recall_blocked: bool,
    writes_balance: bool = False,
    transfers_ownership: bool = False,
    holds_sol: bool = False,
) -> dict[str, object]:
    """End the lease. Possession returns to the owner. The record stays."""
    _refuse_end(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        transfers_ownership=transfers_ownership,
    )
    lease = _name(lease_id, "lease_missing")
    owner = _name(owner_subject_id, "owner_missing")
    lessee = _name(lessee_subject_id, "lessee_missing")
    if owner == lessee:
        raise TradeLeaseError("same_party")
    if from_status != "lease_open":
        raise TradeLeaseError("not_open")
    closed_at, closes_at = _ended(ended_at=ended_at, expires_at=expires_at)
    _flag(recall_blocked)
    if possession_subject_id != owner:
        raise TradeLeaseError("possession_mismatch")
    return {
        "kind": "lease_ended",
        "lease_id": lease,
        "owner_subject_id": owner,
        "lessee_subject_id": lessee,
        "status": "lease_ended",
        "ended_at": closed_at,
        "expires_at": closes_at,
        "event": "market.lease_ended",
        "possession_subject_id": owner,
        "recall_blocked": False,
        "blocking_lease_id": "",
        "deleted": False,
        "holds_sol": False,
        "writes_balance": False,
        "transfers_ownership": False,
    }
