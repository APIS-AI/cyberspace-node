import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_chat_binding import (
    ObservationError,
    check_chat_binding,
)


def _valid(**overrides):
    payload = {
        "participant_id": "participant-1",
        "room_id": "room-1",
        "mode": "room_private",
        "target": "room",
        "presence_confirmed": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_chat_binding(**_valid(**overrides))
    assert caught.value.code == code


def test_room_private():
    result = check_chat_binding(**_valid())
    assert result == {
        "kind": "chat_binding",
        "readable": True,
        "stored": False,
        "direct": False,
        "mode": "room_private",
        "target": "room",
        "participant_id": "participant-1",
        "room_id": "room-1",
    }


def test_node_main():
    result = check_chat_binding(
        **_valid(mode="node_main", target="node_main", room_id="node-room")
    )
    assert result == {
        "kind": "chat_binding",
        "readable": True,
        "stored": False,
        "direct": False,
        "mode": "node_main",
        "target": "node_main",
        "participant_id": "participant-1",
        "room_id": "node-room",
    }


def test_visible_moderator_may_see_location():
    result = check_chat_binding(
        **_valid(
            moderator=True,
            in_node_presence=True,
            location_shared=True,
        )
    )
    assert result["kind"] == "chat_binding"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["direct"] is False
    assert result["participant_id"] == "participant-1"


def test_ordinary_participant_does_not_share_location():
    result = check_chat_binding(
        **_valid(moderator=False, location_shared=False, in_node_presence=False)
    )
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["direct"] is False


def test_bad_participant():
    _expect("bad_participant", participant_id="")
    _expect("bad_participant", participant_id=None)


def test_bad_room():
    _expect("bad_room", room_id="")
    _expect("bad_room", room_id=None)


def test_bad_mode():
    _expect("bad_mode", mode="dm")
    _expect("bad_mode", mode="")


def test_bad_target():
    _expect("bad_target", mode="room_private", target="node_main")
    _expect("bad_target", mode="room_private", target="dm")
    _expect("bad_target", mode="node_main", target="room")


def test_dm_as_room():
    _expect("dm_as_room", dm_as_room=True)


def test_no_presence():
    _expect("no_presence", presence_confirmed=False)


def test_pending_delivery():
    _expect("pending_delivery", pending_join=True)


def test_session_only():
    _expect("session_only", session_only=True)


def test_location_leak():
    _expect("location_leak", location_shared=True, moderator=False)


def test_hidden_mod():
    _expect("hidden_mod", moderator=True, in_node_presence=False)
    _expect(
        "hidden_mod",
        moderator=True,
        in_node_presence=False,
        location_shared=True,
    )


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance="yes")
    _expect("dishonest_claim", routes_sol=None)
    _expect("dishonest_claim", presence_confirmed=1)
    _expect("dishonest_claim", pending_join=1)
    _expect("dishonest_claim", session_only=1)
    _expect("dishonest_claim", moderator="yes")
    _expect("dishonest_claim", in_node_presence=1)
    _expect("dishonest_claim", location_shared=1)
    _expect("dishonest_claim", dm_as_room=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_chat_binding("participant-1", "room-1", "room_private", "room")
