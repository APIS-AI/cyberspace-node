"""The bouncer contract is a claim. This check does not install it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_bouncer_contract import ObservationError, check_bouncer_contract


_DESCRIPTION = (
    "Room admission plugin that allows or denies join requests using plugin-local rules."
)


def _call(**overrides):
    kwargs = {
        "plugin_id": "sprawl.executable_bouncer",
        "plugin_type": "node",
        "execution_mode": "subprocess_json_pipe",
        "display_name": "Executable Bouncer",
        "description": _DESCRIPTION,
        "session": "resident",
    }
    kwargs.update(overrides)
    return check_bouncer_contract(**kwargs)


def test_a_resident_contract_does_not_decide():
    assert _call() == {
        "kind": "bouncer_contract",
        "readable": True,
        "stored": False,
        "installed": False,
        "subscribed": False,
        "decides": False,
        "joins": False,
        "final": False,
        "plugin_id": "sprawl.executable_bouncer",
        "plugin_type": "node",
        "execution_mode": "subprocess_json_pipe",
        "display_name": "Executable Bouncer",
        "description": _DESCRIPTION,
        "session": "resident",
        "surfaces": (
            "host.get_context",
            "host.get_permissions",
            "signal.subscribe",
            "action.execute",
            "event.ack",
        ),
        "unsubscribe": "signal.unsubscribe",
        "inspect": "unsupported_op",
        "lifecycle": (
            "plugin.on_disable",
            "plugin.on_permission_revoked",
            "plugin.on_subscription_terminated",
            "plugin.on_sandbox_warning",
        ),
        "signal": "room.on_join_request",
        "signal_scope": "room_id",
        "confirmation_signal": "room.on_join",
        "confirmation_delivered": False,
        "permission": "room.join_request_inspect",
        "optional_permission": "room.membership_inspect",
        "actions": ("room.allow_join", "room.deny_join"),
        "action_id": "room.allow_join",
        "action_fields": ("room_id", "join_request_id", "reason"),
        "action_permission": "room.join_request_decide",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_a_one_shot_session_does_not_unsubscribe():
    seen = _call(session="one_shot", action_id="room.deny_join")
    assert seen["unsubscribe"] == "unsupported_op"
    assert seen["action_id"] == "room.deny_join"
    assert seen["confirmation_delivered"] is False


@pytest.mark.parametrize(
    "field,value,code",
    (
        ("plugin_id", "sprawl.other", "bad_plugin"),
        ("plugin_id", "", "bad_plugin"),
        ("plugin_type", "client", "bad_type"),
        ("execution_mode", "manifest_only", "bad_mode"),
        ("display_name", "Bouncer", "bad_display"),
        ("description", "admits people", "bad_description"),
        ("session", "browser", "bad_session"),
        ("session", "", "bad_session"),
    ),
)
def test_a_different_identity_is_not_the_bouncer(field, value, code):
    with pytest.raises(ObservationError) as caught:
        _call(**{field: value})
    assert caught.value.code == code


@pytest.mark.parametrize(
    "flag,code",
    (
        ("moderation_console", "not_a_console"),
        ("full_governance", "not_governance"),
        ("group_federation", "not_federation"),
        ("banlist_ui", "not_a_banlist_ui"),
        ("reputation", "not_reputation"),
        ("assumes_final", "not_final"),
        ("installs", "does_not_install"),
        ("subscribes", "does_not_subscribe"),
        ("decides", "does_not_decide"),
        ("joins", "does_not_join"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_contract_stays_narrow(flag, code):
    with pytest.raises(ObservationError) as caught:
        _call(**{flag: True})
    assert caught.value.code == code


@pytest.mark.parametrize(
    "permission,code",
    (
        ("room.membership_inspect", "not_required"),
        ("room.message_inspect", "broader_than_basic"),
        ("object.state_inspect", "broader_than_basic"),
        ("room.join_request_decide", "bad_permission"),
        ("", "bad_permission"),
    ),
)
def test_the_minimum_permission_is_join_inspect(permission, code):
    with pytest.raises(ObservationError) as caught:
        _call(minimum_permission=permission)
    assert caught.value.code == code


@pytest.mark.parametrize("action_id", ("network.fetch", "status.set", "", None))
def test_another_action_is_not_required(action_id):
    with pytest.raises(ObservationError) as caught:
        _call(action_id=action_id)
    assert caught.value.code == "not_required"


def test_inspect_and_a_one_shot_unsubscribe_are_unsupported():
    with pytest.raises(ObservationError) as inspect:
        _call(needs_inspect=True)
    assert inspect.value.code == "unsupported_op"
    with pytest.raises(ObservationError) as unsubscribe:
        _call(session="one_shot", needs_unsubscribe=True)
    assert unsubscribe.value.code == "unsupported_op"
    seen = _call(needs_unsubscribe=True)
    assert seen["unsubscribe"] == "signal.unsubscribe"


def test_the_light_client_does_not_deliver_room_on_join():
    with pytest.raises(ObservationError) as caught:
        _call(delivers_confirmation=True)
    assert caught.value.code == "unsupported_signal"


def test_a_bool_claim_has_to_be_a_bool():
    with pytest.raises(ObservationError) as caught:
        _call(needs_inspect=1)
    assert caught.value.code == "needs_inspect"
