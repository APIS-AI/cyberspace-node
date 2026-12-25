"""Envelope message kind is an observation. It stores nothing and holds no balance."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_envelope_kind import ObservationError, check_message_kind


def _check(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {"message_kind": "chat"}
    payload.update(overrides)
    return check_message_kind(**payload)


def test_v1_kind_is_delivered() -> None:
    result = _check(message_kind="chat")
    assert result == {
        "kind": "message_kind",
        "readable": True,
        "stored": False,
        "message_kind": "chat",
        "v1": True,
        "future": False,
        "ignorable": False,
        "cross_node_required": False,
        "delivered": True,
        "throttled": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_future_kind_does_not_require_federation() -> None:
    result = _check(message_kind="movement")
    assert result["v1"] is False
    assert result["future"] is True
    assert result["ignorable"] is True
    assert result["cross_node_required"] is False
    assert result["delivered"] is True
    assert result["stored"] is False


def test_transaction_without_a_balance() -> None:
    result = _check(message_kind="transaction", server_balance=False)
    assert result["message_kind"] == "transaction"
    assert result["v1"] is False
    assert result["future"] is True
    assert result["ignorable"] is True
    assert result["delivered"] is True
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False


def test_unknown_kind_is_ignorable_and_not_delivered() -> None:
    result = _check(message_kind="not_a_kind")
    assert result["ignorable"] is True
    assert result["delivered"] is False
    assert result["v1"] is False
    assert result["future"] is False
    assert result["readable"] is True
    assert result["stored"] is False


def test_not_subscribed() -> None:
    with pytest.raises(ObservationError) as caught:
        _check(deliver=True, subscribed=False)
    assert caught.value.code == "not_subscribed"


def test_deliver_false_allows_unsubscribed() -> None:
    result = _check(deliver=False, subscribed=False)
    assert result["delivered"] is False
    assert result["message_kind"] == "chat"


def test_infinite_backlog() -> None:
    with pytest.raises(ObservationError) as caught:
        _check(infinite_backlog=True)
    assert caught.value.code == "infinite_backlog"


def test_throttled_is_echoed_and_not_a_refusal() -> None:
    result = _check(throttled=True)
    assert result["throttled"] is True
    assert result["delivered"] is True


def test_server_balance() -> None:
    with pytest.raises(ObservationError) as caught:
        _check(message_kind="transaction", server_balance=True)
    assert caught.value.code == "server_balance"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_sol_flag(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{flag: True})
    assert caught.value.code == flag


def test_positional_call_raises_type_error() -> None:
    with pytest.raises(TypeError):
        check_message_kind("chat")  # type: ignore[misc]


@pytest.mark.parametrize("message_kind", ["", None, 1])
def test_missing_kind(message_kind: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(message_kind=message_kind)
    assert caught.value.code == "field_missing"
