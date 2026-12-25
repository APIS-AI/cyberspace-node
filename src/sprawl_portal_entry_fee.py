"""Decide whether one portal entry has a stored fee signature.

A free portal names no fee and does not need a signature.
A flat fee names one recipient wallet and one principal.
The stored row has to be kind portal, that wallet, and that principal.
A boolean is not that row. This module writes nothing, keeps no balance,
and does not call Solana.
"""

from __future__ import annotations

import re


_WALLET_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
_TERMS = frozenset({"recipient_wallet", "principal"})


class PortalEntryFeeError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _free() -> dict[str, object]:
    return {
        "kind": "portal_entry",
        "required": False,
        "fee_mode": "none",
        "recipient_wallet": "",
        "principal": 0,
        "signature_seen": False,
        "writes_balance": False,
        "holds_sol": False,
    }


def _terms(value: object) -> tuple[str, int]:
    if type(value) is not dict:
        raise PortalEntryFeeError("portal_fee_unpublished")
    if "balance" in value:
        raise PortalEntryFeeError("server_balance")
    if set(value) != _TERMS:
        raise PortalEntryFeeError("portal_fee_unpublished")
    wallet = value.get("recipient_wallet")
    principal = value.get("principal")
    if type(wallet) is not str or _WALLET_RE.fullmatch(wallet) is None:
        raise PortalEntryFeeError("portal_fee_unpublished")
    if type(principal) is not int or principal < 1:
        raise PortalEntryFeeError("portal_fee_unpublished")
    return wallet, principal


def _published(parts: object) -> tuple[str, int] | None:
    if type(parts) is not list or len(parts) == 0:
        raise PortalEntryFeeError("portal_fee_unpublished")
    found: list[tuple[str, int]] = []
    for part in parts:
        if type(part) is not dict:
            raise PortalEntryFeeError("portal_fee_unpublished")
        mode = part.get("fee_mode", "none")
        if mode == "none":
            continue
        if mode != "flat_fee":
            raise PortalEntryFeeError("portal_fee_unpublished")
        found.append(_terms(part.get("fee_terms")))
    if len(found) == 0:
        return None
    if any(item != found[0] for item in found):
        raise PortalEntryFeeError("portal_fee_ambiguous")
    return found[0]


def check_portal_entry_fee(
    *,
    parts: object,
    stored: object,
    fee_signature: object = None,
) -> dict[str, object]:
    """Accept a free entry, or a flat fee whose stored signature matches."""
    published = _published(parts)
    if published is None:
        return _free()
    if type(fee_signature) is bool or type(stored) is bool:
        raise PortalEntryFeeError("boolean_not_sighting")
    wallet, principal = published
    if type(stored) is not dict or stored.get("kind") != "portal":
        raise PortalEntryFeeError("signature_not_seen")
    if "balance" in stored or stored.get("writes_balance") is not False:
        raise PortalEntryFeeError("server_balance")
    if type(fee_signature) is str and stored.get("signature") not in (None, fee_signature):
        raise PortalEntryFeeError("signature_not_seen")
    if stored.get("recipient_wallet") != wallet:
        raise PortalEntryFeeError("recipient_mismatch")
    if stored.get("principal") != principal:
        raise PortalEntryFeeError("principal_mismatch")
    accepted = {
        "kind": "portal_entry",
        "required": True,
        "fee_mode": "flat_fee",
        "recipient_wallet": wallet,
        "principal": principal,
        "signature_seen": True,
        "writes_balance": False,
        "holds_sol": False,
    }
    if "balance" in accepted:
        raise PortalEntryFeeError("server_balance")
    return accepted
