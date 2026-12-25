"""A signal event names its subscription. This check does not deliver it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_signal_event import ObservationError, check_plugin_signal_event


def _row(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "bouncer",
        "subscription_id": "sub-1",
        "signal": "room.on_join_request",
        "scope": {"room_id": "room-1"},
        "payload": {},
        "subscribed": True,
        "permitted": True,
    }
    payload.update(overrides)
    return payload


def test_a_join_request_event_keeps_no_payload() -> None:
    observed = check_plugin_signal_event(**_row(payload={"join_request_id": "join-1"}))
    assert observed == {
        "kind": "plugin_signal_event",
        "readable": True,
        "stored": False,
        "joins": False,
        "delivers": False,
        "payload_kept": False,
        "plugin_id": "bouncer",
        "subscription_id": "sub-1",
        "signal": "room.on_join_request",
        "scope_key": "room_id",
        "subscribed": True,
        "permitted": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "join-1" not in observed.values()


@pytest.mark.parametrize(
    ("signal", "scope", "key"),
    (
        ("room.on_message", {"room_id": "room-1"}, "room_id"),
        ("object.on_state_change", {"object_id": "lamp"}, "object_id"),
        ("permission.on_revoked", {"node_id": "node-1"}, "node_id"),
        ("plugin.on_disable", {"plugin_id": "bouncer"}, "plugin_id"),
    ),
)
def test_a_catalog_signal_names_one_scope(
    signal: str, scope: dict[str, str], key: str
) -> None:
    observed = check_plugin_signal_event(**_row(signal=signal, scope=scope))
    assert observed["signal"] == signal
    assert observed["scope_key"] == key
    assert observed["delivers"] is False


@pytest.mark.parametrize("signal", ("", "resident.wake", "balance.changed", None))
def test_the_signal_is_in_the_catalog(signal: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_event(**_row(signal=signal))
    assert caught.value.code == "bad_signal"


@pytest.mark.parametrize(
    "scope",
    (None, {}, {"room_id": ""}, {"room_id": "room-1", "object_id": "lamp"}, {"fee": "1"}),
)
def test_the_scope_is_one_key(scope: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_event(**_row(scope=scope))
    assert caught.value.code == "bad_scope"


@pytest.mark.parametrize("payload", (None, "body", 1))
def test_the_payload_is_an_object(payload: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_event(**_row(payload=payload))
    assert caught.value.code == "bad_payload"


def test_the_signal_is_subscribed() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_event(**_row(subscribed=False))
    assert caught.value.code == "not_subscribed"


def test_the_event_is_permitted() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_event(**_row(permitted=False))
    assert caught.value.code == "not_permitted"


@pytest.mark.parametrize("blank", ("", None))
def test_the_subscription_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_event(**_row(subscription_id=blank))
    assert caught.value.code == "subscription_id_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("delivers", "does_not_deliver"),
        ("keeps_payload", "does_not_keep"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_event(**_row(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "subscribed",
        "permitted",
        "delivers",
        "keeps_payload",
        "joins",
        "stores",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_event(**_row(**{field: claim}))
    assert caught.value.code == field
