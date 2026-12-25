"""Decide whether one published rental counts.

A row that names no contract is the publication. It counts without a
signature. A row that names a contract counts only when one stored
rent-open signature matches that contract, and the principal and wallets
when the row names them. A stored release for that contract does not count.
Two opens do not count. A boolean is not that row. This module writes
nothing, keeps no balance, and does not call Solana.
"""

from __future__ import annotations

import re
import sqlite3

import sprawl_seen_rent as seen_rent


_WALLET_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
COUNT_COLUMNS = ("contract_id", "principal", "renter_wallet", "landlord_wallet")


class RentalCountError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def sql_columns(present: set[str]) -> str:
    """Select the count fields. A missing column is null and not a contract."""
    parts: list[str] = []
    for name in COUNT_COLUMNS:
        if name in present:
            parts.append(name)
        else:
            parts.append(f"NULL AS {name}")
    return ", ".join(parts)


def _get(row: object, name: str) -> object:
    if isinstance(row, dict):
        return row.get(name)
    try:
        return row[name]  # type: ignore[index]
    except (IndexError, KeyError, TypeError):
        return None


def _contract(row: object) -> str:
    value = _get(row, "contract_id")
    if value is None or value == "":
        return ""
    if type(value) is bool:
        raise RentalCountError("boolean_not_sighting")
    if type(value) is not str or value != value.strip():
        raise RentalCountError("contract_missing")
    return value


def _principal(row: object) -> int | None:
    if isinstance(row, dict) and "principal" not in row:
        return None
    value = _get(row, "principal")
    if value is None:
        return None
    if type(value) is bool:
        raise RentalCountError("boolean_not_sighting")
    if type(value) is not int or value < 1:
        raise RentalCountError("bad_principal")
    return value


def _wallet(row: object, name: str) -> str | None:
    if isinstance(row, dict) and name not in row:
        return None
    value = _get(row, name)
    if value is None or value == "":
        return None
    if type(value) is bool:
        raise RentalCountError("boolean_not_sighting")
    if type(value) is not str or _WALLET_RE.fullmatch(value) is None:
        raise RentalCountError("invalid_wallet")
    return value


def check_rental_count(conn: sqlite3.Connection, row: object) -> dict[str, object]:
    """Accept a publication, or one contract whose stored open matches."""
    if isinstance(row, dict) and "balance" in row:
        raise RentalCountError("server_balance")
    contract = _contract(row)
    if contract == "":
        found = {
            "kind": "rental",
            "required": False,
            "counts": True,
            "contract_id": "",
            "writes_balance": False,
            "holds_sol": False,
        }
        if "balance" in found:
            raise RentalCountError("server_balance")
        return found
    if seen_rent.for_contract(conn, contract, "rent_release"):
        raise RentalCountError("rental_released")
    opens = seen_rent.for_contract(conn, contract, "rent_open")
    if len(opens) == 0:
        raise RentalCountError("signature_not_seen")
    if len(opens) > 1:
        raise RentalCountError("rental_ambiguous")
    stored = opens[0]
    if stored.get("kind") != "rent_open":
        raise RentalCountError("signature_not_seen")
    if "balance" in stored or stored.get("writes_balance") is not False:
        raise RentalCountError("server_balance")
    if stored.get("contract_id") != contract:
        raise RentalCountError("contract_mismatch")
    principal = _principal(row)
    if principal is not None and stored.get("principal") != principal:
        raise RentalCountError("principal_mismatch")
    renter = _wallet(row, "renter_wallet")
    if renter is not None and stored.get("renter_wallet") != renter:
        raise RentalCountError("renter_mismatch")
    landlord = _wallet(row, "landlord_wallet")
    if landlord is not None and stored.get("landlord_wallet") != landlord:
        raise RentalCountError("landlord_mismatch")
    accepted = {
        "kind": "rental",
        "required": True,
        "counts": True,
        "contract_id": contract,
        "renter_wallet": stored["renter_wallet"],
        "landlord_wallet": stored["landlord_wallet"],
        "principal": stored["principal"],
        "writes_balance": False,
        "holds_sol": False,
    }
    if "balance" in accepted or "signature" in accepted:
        raise RentalCountError("server_balance")
    return accepted


def phase(conn: sqlite3.Connection, row: object) -> str:
    """legacy, open, waiting, or released. Waiting and released do not count."""
    try:
        found = check_rental_count(conn, row)
    except RentalCountError as exc:
        if exc.code == "rental_released":
            return "released"
        return "waiting"
    if found["required"] is False:
        return "legacy"
    return "open"
