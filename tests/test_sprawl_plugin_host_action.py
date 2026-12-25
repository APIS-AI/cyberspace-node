import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_host_action import (
    ObservationError,
    check_plugin_host_action,
)


_ACTIONS = (
    "room.allow_join",
    "room.deny_join",
)


def _valid(**overrides):
    payload = {
        "action_id": "room.allow_join",
        "target_room_id": "room-uuid",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_action(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "plugin_host_action",
        "readable": True,
        "stored": False,
        "executed": False,
        "final": False,
        "action_id": "room.allow_join",
        "target_room_id": "room-uuid",
    }
    result.update(overrides)
    return result


def test_allow_join():
    result = check_plugin_host_action(**_valid())
    assert result == _observation()


def test_deny_join():
    result = check_plugin_host_action(**_valid(action_id="room.deny_join"))
    assert result == _observation(action_id="room.deny_join")


def test_not_cataloged():
    _expect("not_cataloged", action_id="room.kick")
    _expect("not_cataloged", action_id="")
    _expect("not_cataloged", action_id=None)
    _expect("not_cataloged", action_id="room.allow_join ")
    _expect("not_cataloged", action_id="ROOM.ALLOW_JOIN")
    _expect("not_cataloged", action_id="room.allow_join\n")


def test_bad_target():
    _expect("bad_target", target_room_id="")
    _expect("bad_target", target_room_id=None)
    _expect("bad_target", target_room_id=1)
    for action_id in _ACTIONS:
        _expect("bad_target", action_id=action_id, target_room_id="")


def test_not_final():
    for action_id in _ACTIONS:
        _expect("not_final", action_id=action_id, assumes_final=True)


def test_hidden_call():
    for action_id in _ACTIONS:
        _expect("hidden_call", action_id=action_id, hidden_call=True)


def test_permission_bypass():
    for action_id in _ACTIONS:
        _expect(
            "permission_bypass",
            action_id=action_id,
            bypasses_permission=True,
        )


def test_holds_sol():
    for action_id in _ACTIONS:
        _expect("holds_sol", action_id=action_id, holds_sol=True)


def test_writes_balance():
    for action_id in _ACTIONS:
        _expect("writes_balance", action_id=action_id, writes_balance=True)


def test_routes_sol():
    for action_id in _ACTIONS:
        _expect("routes_sol", action_id=action_id, routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", assumes_final=1)
    _expect("dishonest_claim", hidden_call="yes")
    _expect("dishonest_claim", bypasses_permission=None)
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=0)
    _expect("dishonest_claim", routes_sol=None)
    _expect("dishonest_claim", assumes_final="true")
    _expect("dishonest_claim", hidden_call=0)
    _expect("dishonest_claim", bypasses_permission="no")


def test_explicit_false_flags():
    result = check_plugin_host_action(
        **_valid(
            assumes_final=False,
            hidden_call=False,
            bypasses_permission=False,
            holds_sol=False,
            writes_balance=False,
            routes_sol=False,
        )
    )
    assert result == _observation()


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_plugin_host_action("room.allow_join", "room-uuid")
