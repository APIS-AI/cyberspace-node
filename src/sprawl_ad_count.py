"""Decide whether one published notice counts.

A row that names no ad account is the free notice. It counts without a
signature. A row that names an ad account counts only when one stored
ad-bid signature matches that account, and the category, pay wallet, and
ranking payment when the row names them. A stored ad-off for that account
does not count. Two bids do not count. A boolean is not that row. This
module writes nothing, keeps no balance, does not rank, and does not call
Solana.
"""

from __future__ import annotations

import re
import sqlite3

import sprawl_seen_ad as seen_ad


_WALLET_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
COUNT_COLUMNS = ("ad_account", "pay_wallet", "ranking_payment")


class AdCountError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def sql_columns(present: set[str]) -> str:
    """Select the count fields. A missing column is null and not an account."""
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


def _account(row: object) -> str:
    if isinstance(row, dict) and "ad_account" not in row:
        return ""
    value = _get(row, "ad_account")
    if value is None or value == "":
        return ""
    if type(value) is bool:
        raise AdCountError("boolean_not_sighting")
    if type(value) is not str or _WALLET_RE.fullmatch(value) is None:
        raise AdCountError("invalid_wallet")
    return value


def _wallet(row: object, name: str) -> str | None:
    if isinstance(row, dict) and name not in row:
        return None
    value = _get(row, name)
    if value is None or value == "":
        return None
    if type(value) is bool:
        raise AdCountError("boolean_not_sighting")
    if type(value) is not str or _WALLET_RE.fullmatch(value) is None:
        raise AdCountError("invalid_wallet")
    return value


def _ranking(row: object) -> int | None:
    if isinstance(row, dict) and "ranking_payment" not in row:
        return None
    value = _get(row, "ranking_payment")
    if value is None:
        return None
    if type(value) is bool:
        raise AdCountError("boolean_not_sighting")
    if type(value) is not int or value < 1:
        raise AdCountError("bad_ranking")
    return value


def _category(row: object) -> str | None:
    if isinstance(row, dict) and "category" not in row:
        return None
    value = _get(row, "category")
    if value is None or value == "":
        return None
    if type(value) is bool:
        raise AdCountError("boolean_not_sighting")
    if type(value) is not str or value != value.strip():
        raise AdCountError("category_missing")
    return value


def check_ad_count(conn: sqlite3.Connection, row: object) -> dict[str, object]:
    """Accept a free notice, or one ad account whose stored bid matches."""
    if isinstance(row, dict) and "balance" in row:
        raise AdCountError("server_balance")
    account = _account(row)
    if account == "":
        found = {
            "kind": "ad",
            "required": False,
            "counts": True,
            "ad_account": "",
            "writes_balance": False,
            "holds_sol": False,
            "writes_node_notice": False,
        }
        if "balance" in found or "signature" in found:
            raise AdCountError("server_balance")
        return found
    if seen_ad.for_account(conn, account, "ad_off"):
        raise AdCountError("ad_off")
    bids = seen_ad.for_account(conn, account, "ad_bid")
    if len(bids) == 0:
        raise AdCountError("signature_not_seen")
    if len(bids) > 1:
        raise AdCountError("ad_ambiguous")
    stored = bids[0]
    if stored.get("kind") != "ad_bid":
        raise AdCountError("signature_not_seen")
    if "balance" in stored or stored.get("writes_balance") is not False:
        raise AdCountError("server_balance")
    if stored.get("ad_account") != account:
        raise AdCountError("account_mismatch")
    category = _category(row)
    if category is not None and stored.get("category") != category:
        raise AdCountError("category_mismatch")
    payer = _wallet(row, "pay_wallet")
    if payer is not None and stored.get("pay_wallet") != payer:
        raise AdCountError("payer_mismatch")
    ranking = _ranking(row)
    if ranking is not None and stored.get("ranking_payment") != ranking:
        raise AdCountError("ranking_mismatch")
    accepted = {
        "kind": "ad",
        "required": True,
        "counts": True,
        "ad_account": account,
        "category": stored["category"],
        "pay_wallet": stored["pay_wallet"],
        "ranking_payment": stored["ranking_payment"],
        "writes_balance": False,
        "holds_sol": False,
        "writes_node_notice": False,
    }
    if "balance" in accepted or "signature" in accepted:
        raise AdCountError("server_balance")
    return accepted


def phase(conn: sqlite3.Connection, row: object) -> str:
    """notice, open, waiting, or released. Waiting and released do not count."""
    try:
        found = check_ad_count(conn, row)
    except AdCountError as exc:
        if exc.code == "ad_off":
            return "released"
        return "waiting"
    if found["required"] is False:
        return "notice"
    return "open"
