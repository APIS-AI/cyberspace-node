from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_commerce_registry as registry


def _refuses(code: str, **overrides: object) -> None:
    try:
        registry.check_commerce_registry(**overrides)
    except registry.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_accepted_call_is_readable_and_not_stored() -> None:
    observed = registry.check_commerce_registry(
        records_accounts=False,
        records_balances=False,
        records_transfers=False,
        records_escrow=False,
        payment_path=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert observed == {
        "kind": "commerce_registry",
        "readable": True,
        "stored": False,
        "payment_path": False,
        "commerce_is_balance": False,
    }


def test_records_accounts_is_retired_ledger() -> None:
    _refuses("retired_ledger", records_accounts=True)


def test_records_balances_is_retired_ledger() -> None:
    _refuses("retired_ledger", records_balances=True)


def test_records_transfers_is_retired_ledger() -> None:
    _refuses("retired_ledger", records_transfers=True)


def test_records_escrow_is_retired_ledger() -> None:
    _refuses("retired_ledger", records_escrow=True)


def test_payment_path_is_retired_ledger() -> None:
    _refuses("retired_ledger", payment_path=True)


def test_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _refuses("routes_sol", routes_sol=True)


def test_non_bool_flag_is_dishonest_claim() -> None:
    _refuses("dishonest_claim", records_accounts=1)


def test_positional_call_raises_type_error() -> None:
    try:
        registry.check_commerce_registry(False)  # type: ignore[misc]
    except TypeError:
        return
    raise AssertionError("positional")
