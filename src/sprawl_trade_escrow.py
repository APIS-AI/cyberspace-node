"""Observe item custody on an escrow record.

protocol/specs/SPRAWL_TRADE_AND_MARKET_SPEC_V1.md sections 4.4, 6, 7.4, 11, and 12.
Escrow does not hold SOL. escrow_funded is not a SOL balance
and not a hold of principal. A listed price is section 15 and is not this
module. The record may name a payment_ref string. It does not store lamports.
Ownership does not change. Custody can move. Release appends custody. It does
not rewrite earlier custody.
"""

from __future__ import annotations


class TradeEscrowError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_AGENT = "agent"
_OWNER = "owner"

# who holds custody, event, funded, payment_ref must stay empty
_TRANSITIONS: dict[tuple[str, str], tuple[str, str, bool, bool]] = {
    ("escrow_offered", "escrow_opened"): (
        _AGENT,
        "market.escrow_opened",
        False,
        True,
    ),
    ("escrow_opened", "escrow_funded"): (
        _AGENT,
        "market.escrow_opened",
        True,
        False,
    ),
    ("escrow_funded", "escrow_released"): (
        _OWNER,
        "market.escrow_released",
        False,
        False,
    ),
    ("escrow_opened", "escrow_expired"): (
        _OWNER,
        "market.escrow_expired",
        False,
        False,
    ),
    ("escrow_funded", "escrow_expired"): (
        _OWNER,
        "market.escrow_expired",
        False,
        False,
    ),
    ("escrow_funded", "escrow_disputed"): (
        _AGENT,
        "market.escrow_disputed",
        False,
        False,
    ),
    ("escrow_opened", "escrow_defaulted"): (
        _OWNER,
        "market.escrow_defaulted",
        False,
        False,
    ),
    ("escrow_funded", "escrow_defaulted"): (
        _OWNER,
        "market.escrow_defaulted",
        False,
        False,
    ),
}


def _text(value: object, code: str) -> str:
    if not isinstance(value, str) or value == "":
        raise TradeEscrowError(code)
    return value


def _assets(asset_refs: object) -> tuple[str, ...]:
    if type(asset_refs) is not list or len(asset_refs) == 0:
        raise TradeEscrowError("asset_missing")
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in asset_refs:
        if not isinstance(item, str) or item == "":
            raise TradeEscrowError("asset_missing")
        if item in seen:
            raise TradeEscrowError("repeated_asset")
        seen.add(item)
        cleaned.append(item)
    return tuple(cleaned)


def _prior(prior_custody: object) -> list[str]:
    if type(prior_custody) is not list:
        raise TradeEscrowError("bad_custody")
    cleaned: list[str] = []
    for item in prior_custody:
        if not isinstance(item, str) or item == "":
            raise TradeEscrowError("bad_custody")
        cleaned.append(item)
    return cleaned


def _times(*, opened_at: object, expires_at: object) -> tuple[int, int]:
    if (
        type(opened_at) is not int
        or type(expires_at) is not int
        or expires_at <= opened_at
    ):
        raise TradeEscrowError("bad_time")
    return opened_at, expires_at


def _payment(payment_ref: object) -> str:
    if not isinstance(payment_ref, str):
        raise TradeEscrowError("payment_ref")
    return payment_ref


def _refuse(
    *,
    holds_sol: bool,
    sol_in_escrow: object,
    writes_balance: bool,
    rewrites_history: bool,
    transfers_ownership: bool,
) -> None:
    if holds_sol or type(sol_in_escrow) is not int or sol_in_escrow != 0:
        raise TradeEscrowError("escrow_holds_sol")
    if writes_balance:
        raise TradeEscrowError("server_balance")
    if rewrites_history:
        raise TradeEscrowError("provenance_rewritten")
    if transfers_ownership:
        raise TradeEscrowError("ownership_stays")


def check_escrow_transition(
    *,
    escrow_id: str,
    sale_id: str,
    owner_subject_id: str,
    escrow_agent_subject_id: str,
    asset_refs: list[str],
    payment_ref: str,
    from_status: str,
    to_status: str,
    custody_subject_id: str,
    prior_custody: list[str],
    opened_at: int,
    expires_at: int,
    holds_sol: bool = False,
    sol_in_escrow: int = 0,
    writes_balance: bool = False,
    rewrites_history: bool = False,
    transfers_ownership: bool = False,
) -> dict[str, object]:
    """Accept one item-custody transition. The record does not hold SOL."""
    _refuse(
        holds_sol=holds_sol,
        sol_in_escrow=sol_in_escrow,
        writes_balance=writes_balance,
        rewrites_history=rewrites_history,
        transfers_ownership=transfers_ownership,
    )
    escrow = _text(escrow_id, "escrow_missing")
    sale = _text(sale_id, "sale_missing")
    owner = _text(owner_subject_id, "owner_missing")
    agent = _text(escrow_agent_subject_id, "agent_missing")
    custody = _text(custody_subject_id, "custody_missing")
    if owner == agent:
        raise TradeEscrowError("same_party")
    assets = _assets(asset_refs)
    payment = _payment(payment_ref)
    opened, expires = _times(opened_at=opened_at, expires_at=expires_at)
    earlier = _prior(prior_custody)
    rule = _TRANSITIONS.get((from_status, to_status))
    if rule is None:
        raise TradeEscrowError("bad_transition")
    who, event, funded, payment_empty = rule
    if payment_empty and payment != "":
        raise TradeEscrowError("payment_stays_empty")
    expected = agent if who == _AGENT else owner
    if custody != expected:
        raise TradeEscrowError("custody_mismatch")
    history = earlier + [custody]
    return {
        "kind": "escrow_transition",
        "escrow_id": escrow,
        "sale_id": sale,
        "owner_subject_id": owner,
        "escrow_agent_subject_id": agent,
        "asset_refs": assets,
        "payment_ref": payment,
        "from_status": from_status,
        "status": to_status,
        "custody_subject_id": custody,
        "custody_history": history,
        "opened_at": opened,
        "expires_at": expires,
        "event": event,
        "funded": funded,
        "holds_sol": False,
        "writes_balance": False,
        "transfers_ownership": False,
    }
