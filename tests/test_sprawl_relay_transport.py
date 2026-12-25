"""Relay transport observation: both hops, every refusal, and keyword-only calls."""

import sys
from pathlib import Path

import pytest

_NODE = Path(__file__).resolve().parents[1]
if str(_NODE / "src") not in sys.path:
    sys.path.insert(0, str(_NODE / "src"))

from sprawl_relay_transport import ObservationError, check_relay_transport


def _ready(**overrides: object) -> dict[str, object]:
    params: dict[str, object] = {
        "hop": "client_relay",
        "hop_secured": True,
        "inner_encrypted": True,
        "relay_can_forward": True,
        "relay_can_decrypt": False,
        "relay_can_interpret": False,
        "plaintext_on_relay": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    params.update(overrides)
    return params


def _expect(code: str, **overrides: object) -> None:
    with pytest.raises(ObservationError) as raised:
        check_relay_transport(**_ready(**overrides))
    assert raised.value.code == code


def test_client_relay_hop() -> None:
    observed = check_relay_transport(**_ready(hop="client_relay"))
    assert observed == {
        "kind": "relay_transport",
        "readable": True,
        "stored": False,
        "hop": "client_relay",
        "can_forward": True,
        "can_interpret": False,
    }


def test_relay_node_hop() -> None:
    observed = check_relay_transport(**_ready(hop="relay_node"))
    assert observed == {
        "kind": "relay_transport",
        "readable": True,
        "stored": False,
        "hop": "relay_node",
        "can_forward": True,
        "can_interpret": False,
    }


def test_relay_relay_is_deferred() -> None:
    _expect("deferred_hop", hop="relay_relay")


def test_other_hop_is_deferred() -> None:
    _expect("deferred_hop", hop="client_node")


def test_hop_open() -> None:
    _expect("hop_open", hop_secured=False)


def test_inner_open() -> None:
    _expect("inner_open", inner_encrypted=False)


def test_cannot_forward() -> None:
    _expect("cannot_forward", relay_can_forward=False)


def test_can_interpret_when_relay_can_decrypt() -> None:
    _expect("can_interpret", relay_can_decrypt=True)


def test_can_interpret_when_relay_can_interpret() -> None:
    _expect("can_interpret", relay_can_interpret=True)


def test_plaintext_on_relay() -> None:
    _expect("plaintext", plaintext_on_relay=True)


def test_holds_sol() -> None:
    _expect("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _expect("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _expect("routes_sol", routes_sol=True)


def test_positional_call_raises_type_error() -> None:
    with pytest.raises(TypeError):
        check_relay_transport(
            "client_relay",
            True,
            True,
            True,
            False,
            False,
            False,
            False,
            False,
            False,
        )
