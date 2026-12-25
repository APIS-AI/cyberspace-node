"""The light client delivers two names. This check does not subscribe."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_signal_delivery import (
    ObservationError,
    check_plugin_signal_delivery,
)


def _join(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "session": "one_shot",
        "signal": "room.on_join_request",
        "scope": {"room_id": "room-1"},
        "room_id": "room-1",
        "permitted": True,
    }
    payload.update(overrides)
    return payload


def test_a_one_shot_accepts_the_activation_room() -> None:
    observed = check_plugin_signal_delivery(**_join())
    assert observed == {
        "kind": "plugin_signal_delivery",
        "readable": True,
        "stored": False,
        "subscribed": False,
        "joins": False,
        "delivers": False,
        "freezes_catalog": False,
        "session": "one_shot",
        "signal": "room.on_join_request",
        "scope": "room_id",
        "room_id": "room-1",
        "permission": "room.join_request_inspect",
        "fidelity": "recover",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_a_one_shot_room_id_matches_as_sent() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_delivery(
            **_join(scope={"room_id": " room-1 "}, room_id="room-1")
        )
    assert caught.value.code == "scope_mismatch"


def test_a_resident_room_id_is_stripped_before_the_compare() -> None:
    observed = check_plugin_signal_delivery(
        **_join(
            session="resident",
            scope={"room_id": " room-1 "},
            room_id="room-1",
        )
    )
    assert observed["session"] == "resident"
    assert observed["room_id"] == "room-1"
    assert observed["subscribed"] is False


def test_a_resident_wake_has_an_empty_scope() -> None:
    observed = check_plugin_signal_delivery(
        session="resident",
        signal="resident.wake",
        scope={},
        room_id="room-1",
    )
    assert observed["signal"] == "resident.wake"
    assert observed["scope"] == ""
    assert observed["room_id"] == ""
    assert observed["permission"] == ""
    assert observed["fidelity"] == "latest"
    assert observed["delivers"] is False


def test_a_one_shot_does_not_accept_the_wake() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_delivery(
            session="one_shot",
            signal="resident.wake",
            scope={},
        )
    assert caught.value.code == "unsupported_signal"


@pytest.mark.parametrize(
    "signal",
    (
        "room.on_message",
        "room.on_policy_change",
        "room.on_join",
        "object.on_state_change",
        "object.on_position_change",
        "permission.on_revoked",
        "plugin.on_disable",
        "plugin.on_permission_revoked",
        "plugin.on_subscription_terminated",
        "plugin.on_sandbox_warning",
    ),
)
def test_the_other_catalog_names_are_not_client_subscriptions(signal: str) -> None:
    with pytest.raises(ObservationError) as one_shot:
        check_plugin_signal_delivery(**_join(signal=signal))
    assert one_shot.value.code == "unsupported_signal"
    with pytest.raises(ObservationError) as resident:
        check_plugin_signal_delivery(**_join(session="resident", signal=signal))
    assert resident.value.code == "resident_signal_rejected"


def test_a_wake_scope_is_rejected() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_delivery(
            session="resident",
            signal="resident.wake",
            scope={"room_id": "room-1"},
        )
    assert caught.value.code == "resident_scope_rejected"


def test_a_wake_is_not_a_room_event_and_is_not_replayed() -> None:
    with pytest.raises(ObservationError) as room:
        check_plugin_signal_delivery(
            session="resident",
            signal="resident.wake",
            scope={},
            names_room=True,
        )
    assert room.value.code == "not_a_room_event"
    with pytest.raises(ObservationError) as replay:
        check_plugin_signal_delivery(
            session="resident",
            signal="resident.wake",
            scope={},
            replays=True,
        )
    assert replay.value.code == "wakes_not_replayed"


def test_a_join_request_without_permission_is_denied() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_delivery(**_join(permitted=False))
    assert caught.value.code == "permission_denied"


def test_a_resident_join_for_another_room_is_rejected() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_delivery(
            **_join(session="resident", scope={"room_id": "room-2"})
        )
    assert caught.value.code == "resident_scope_rejected"


def test_an_empty_one_shot_room_is_a_scope_mismatch() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_delivery(**_join(room_id="", scope={"room_id": ""}))
    assert caught.value.code == "scope_mismatch"


def test_a_recover_join_may_name_a_replay_without_subscribing() -> None:
    observed = check_plugin_signal_delivery(**_join(), replays=True)
    assert observed["fidelity"] == "recover"
    assert observed["subscribed"] is False


@pytest.mark.parametrize("session", ("", "browser", None))
def test_the_session_is_one_shot_or_resident(session: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_delivery(**_join(session=session))
    assert caught.value.code == "bad_session"


@pytest.mark.parametrize(
    "flag,code",
    (
        ("subscribes", "does_not_subscribe"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("freezes", "does_not_freeze"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_delivery_does_not_subscribe_or_freeze_the_catalog(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_delivery(**_join(), **{flag: True})
    assert caught.value.code == code
