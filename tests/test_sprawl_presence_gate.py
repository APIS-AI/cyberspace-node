import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_presence_gate import (
    ObservationError,
    check_presence_gate,
)


def _valid(**overrides):
    payload = {
        "presence_confirmed": True,
        "visibility_confirmed": True,
        "join_state": "confirmed",
        "event_kind": "room_message",
        "confirmation_state": "live",
        "participant_room": "room-a",
        "event_room": "room-a",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_presence_gate(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_presence_gate(**_valid())
    assert result == {
        "kind": "presence_gate",
        "readable": True,
        "stored": False,
        "delivers": True,
    }


def test_event_kinds():
    for event_kind in (
        "room_message",
        "room_presence",
        "room_object",
        "room_movement",
    ):
        result = check_presence_gate(**_valid(event_kind=event_kind))
        assert result == {
            "kind": "presence_gate",
            "readable": True,
            "stored": False,
            "delivers": True,
        }


def test_broader_visibility_other_room():
    result = check_presence_gate(
        **_valid(event_room="room-b", broader_visibility=True)
    )
    assert result["kind"] == "presence_gate"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["delivers"] is True


def test_moderation_authority_other_room():
    result = check_presence_gate(
        **_valid(event_room="room-b", moderation_authority=True)
    )
    assert result["delivers"] is True
    assert result["stored"] is False


def test_presence_unconfirmed():
    _expect("presence_unconfirmed", presence_confirmed=False)


def test_visibility_unconfirmed():
    _expect("visibility_unconfirmed", visibility_confirmed=False)


def test_pending_join():
    _expect("pending_join", join_state="pending")


def test_confirmation_expired():
    _expect("confirmation_stopped", confirmation_state="expired")


def test_confirmation_revoked():
    _expect("confirmation_stopped", confirmation_state="revoked")


def test_other_room():
    _expect("other_room", event_room="room-b")


def test_anonymous_moderation():
    _expect("anonymous_moderation", anonymous_observation=True)


def test_anonymous_with_moderation_authority():
    _expect(
        "anonymous_moderation",
        anonymous_observation=True,
        moderation_authority=True,
        broader_visibility=True,
        event_room="room-b",
    )


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_dishonest_presence_flag():
    _expect("dishonest_claim", presence_confirmed=1)


def test_bad_join():
    _expect("bad_join", join_state="")


def test_bad_confirmation():
    _expect("bad_confirmation", confirmation_state="")


def test_bad_event():
    _expect("bad_event", event_kind="login")


def test_login_alone_is_not_enough():
    _expect(
        "presence_unconfirmed",
        presence_confirmed=False,
        join_state="confirmed",
        confirmation_state="live",
    )


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_presence_gate(
            True,
            True,
            "confirmed",
            "room_message",
            "live",
            "room-a",
            "room-a",
        )
