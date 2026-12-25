from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
IDENTITY_DIR = NODE_DIR.parent / "identity"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _node():
    return _load("sprawl_restricted_balance", NODE_DIR / "src" / "sprawl_restricted_balance.py")


def _identity():
    return _load("sprawl_wallet_allowlists", IDENTITY_DIR / "sprawl_wallet_allowlists.py")


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }


def _rows(conn: sqlite3.Connection, table: str) -> list[dict]:
    conn.row_factory = sqlite3.Row
    return [dict(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY 1")]


def _code(module, fn) -> str | None:
    try:
        fn()
    except module.AllowlistError as exc:
        return exc.code
    return None


def _issue(module, conn: sqlite3.Connection, **overrides):
    payload = {
        "balance_id": "bal-1",
        "issuer_identity_id": "issuer",
        "owner_identity_id": "holder",
        "allowlist_id": "al-1",
        "amount": "5",
        "payout_wallet": {"canonical_identity_id": "shop", "solana_address": "SoLshop"},
        "incoming": [{"canonical_identity_id": "payer", "solana_address": None}],
        "lifetime_seconds": 3600,
        "now": "2026-10-12T12:00:00+00:00",
    }
    payload.update(overrides)
    return module.issue_restricted_balance(conn, **payload)


def test_the_node_balance_module_does_not_load_the_identity_tree() -> None:
    source = (NODE_DIR / "src" / "sprawl_restricted_balance.py").read_text()
    runtime = (NODE_DIR / "src" / "sprawl_node_runtime.py").read_text()
    assert "sprawl_wallet_allowlists" not in source
    assert "identity/" not in source
    assert ' / "identity" / "sprawl_wallet_allowlists.py"' not in runtime
    assert "sprawl_restricted_balance.py" in runtime


def test_a_missing_balance_table_is_not_created() -> None:
    node = _node()
    conn = sqlite3.connect(":memory:")
    assert _code(
        node,
        lambda: node.spend_restricted_balance(
            conn,
            balance_id="bal-1",
            owner_identity_id="holder",
            destination="shop",
            amount="1",
            kind="transfer",
            client_request_id="missing",
        ),
    ) == "balance_not_found"
    assert "restricted_balances" not in _tables(conn)
    assert "wallet_allowlists" not in _tables(conn)
    assert "restricted_spends" not in _tables(conn)
    assert _code(
        node,
        lambda: node.receive_restricted_balance(
            conn,
            balance_id="bal-1",
            owner_identity_id="holder",
            source="payer",
            amount="1",
            client_request_id="missing-receipt",
        ),
    ) == "balance_not_found"
    assert "restricted_receipts" not in _tables(conn)


def test_an_issue_a_spend_and_a_receipt_match_the_identity_record(tmp_path: Path) -> None:
    node = _node()
    identity = _identity()
    left = sqlite3.connect(tmp_path / "node.sqlite")
    right = sqlite3.connect(tmp_path / "identity.sqlite")
    issued_node = _issue(node, left)
    issued_identity = _issue(identity, right)
    assert issued_node == issued_identity
    assert _rows(left, "wallet_allowlists") == _rows(right, "wallet_allowlists")
    assert _rows(left, "restricted_balances") == _rows(right, "restricted_balances")

    again_node = _issue(node, left, owner_identity_id="other", amount="9")
    again_identity = _issue(identity, right, owner_identity_id="other", amount="9")
    assert again_node == issued_node == again_identity

    def spend(module, conn, **overrides):
        payload = {
            "balance_id": "bal-1",
            "owner_identity_id": "holder",
            "destination": "shop",
            "amount": "2",
            "kind": "transfer",
            "client_request_id": "pay-shop",
            "now": "2026-10-12T12:30:00+00:00",
        }
        payload.update(overrides)
        return module.spend_restricted_balance(conn, **payload)

    assert _code(node, lambda: spend(node, left, destination="payer")) == _code(
        identity, lambda: spend(identity, right, destination="payer")
    ) == "destination_not_allowed"
    spent_node = spend(node, left)
    spent_identity = spend(identity, right)
    assert {key: spent_node[key] for key in spent_node if key != "spend_id"} == {
        key: spent_identity[key] for key in spent_identity if key != "spend_id"
    }
    replay_node = spend(node, left)
    assert replay_node == spent_node
    assert _rows(left, "restricted_balances") == _rows(right, "restricted_balances")

    def receive(module, conn):
        return module.receive_restricted_balance(
            conn,
            balance_id="bal-1",
            owner_identity_id="holder",
            source="payer",
            amount="1",
            client_request_id="from-payer",
            now="2026-10-12T12:40:00+00:00",
        )

    received_node = receive(node, left)
    received_identity = receive(identity, right)
    assert {key: received_node[key] for key in received_node if key != "receipt_id"} == {
        key: received_identity[key] for key in received_identity if key != "receipt_id"
    }
    assert _rows(left, "restricted_balances") == _rows(right, "restricted_balances")
    assert _code(
        node,
        lambda: node.spend_restricted_balance(
            left,
            balance_id="bal-1",
            owner_identity_id="holder",
            destination="shop",
            amount="1",
            kind="transfer",
            client_request_id="pay-late",
            now="2026-10-12T14:00:00+00:00",
        ),
    ) == "balance_expired"
