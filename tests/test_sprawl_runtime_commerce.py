"""Tests for runtime commerce observation.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Commerce
Primitives and section 4. ensure_commerce_account, credit_account,
transfer_between_accounts, create_escrow, release_escrow, list_accounts,
list_transfers, and list_escrows are the retired server ledger. They are
not current. A listed SOL price does not wait in create_escrow. The runtime
does not record a balance that stands in for SOL. There is no internal
economy. This function does not delete code, does not store
anything, opens no file, socket, database, or clock, calls no Solana, and
returns no balance.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_commerce import ObservationError, check_runtime_commerce


def test_none_accepted_current_false() -> None:
    result = check_runtime_commerce(method="none")
    assert result == {"accepted": True, "current": False}


def test_ensure_commerce_account_retired_ledger() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="ensure_commerce_account")
    assert raised.value.code == "retired_ledger"


def test_credit_account_retired_ledger() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="credit_account")
    assert raised.value.code == "retired_ledger"


def test_transfer_between_accounts_retired_ledger() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="transfer_between_accounts")
    assert raised.value.code == "retired_ledger"


def test_create_escrow_retired_ledger() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="create_escrow")
    assert raised.value.code == "retired_ledger"


def test_release_escrow_retired_ledger() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="release_escrow")
    assert raised.value.code == "retired_ledger"


def test_list_accounts_retired_ledger() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="list_accounts")
    assert raised.value.code == "retired_ledger"


def test_list_transfers_retired_ledger() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="list_transfers")
    assert raised.value.code == "retired_ledger"


def test_list_escrows_retired_ledger() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="list_escrows")
    assert raised.value.code == "retired_ledger"


def test_create_room_method_unknown() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="create_room")
    assert raised.value.code == "method_unknown"


def test_post_room_message_method_unknown() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="post_room_message")
    assert raised.value.code == "method_unknown"


def test_empty_method_missing() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method="")
    assert raised.value.code == "method_missing"


def test_none_value_method_missing() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_commerce(method=None)  # type: ignore[arg-type]
    assert raised.value.code == "method_missing"


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        check_runtime_commerce("none")  # type: ignore[misc]
