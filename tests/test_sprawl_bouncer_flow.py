"""The bouncer path is a claim. This check does not run it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_bouncer_flow import (
    ObservationError,
    check_bouncer_acceptance,
    check_bouncer_flow,
    check_bouncer_lifecycle,
)


_STEPS = (
    "sandbox",
    "host.get_context",
    "host.get_permissions",
    "state.sqlite",
    "room.on_join_request",
    "signal.event",
    "evaluate",
    "host_action",
    "admission_log",
    "event.ack",
)


def test_the_happy_path_does_not_run():
    seen = check_bouncer_flow(steps=_STEPS, action_id="room.allow_join")
    assert seen == {
        "kind": "bouncer_flow",
        "readable": True,
        "stored": False,
        "executed": False,
        "joins": False,
        "steps": _STEPS,
        "action_id": "room.allow_join",
        "confirmation": "",
        "confirmation_delivered": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_a_deny_is_the_same_path():
    seen = check_bouncer_flow(steps=_STEPS, action_id="room.deny_join")
    assert seen["action_id"] == "room.deny_join"
    assert seen["executed"] is False


def test_a_confirmation_tail_is_not_delivered():
    seen = check_bouncer_flow(
        steps=_STEPS + ("room.on_join",),
        action_id="room.allow_join",
        confirmation=True,
    )
    assert seen["confirmation"] == "room.on_join"
    assert seen["confirmation_delivered"] is False
    assert seen["steps"] == _STEPS


@pytest.mark.parametrize(
    "kwargs,code",
    (
        ({"steps": _STEPS, "action_id": "room.allow_join", "delivered": True}, "unsupported_signal"),
        ({"steps": _STEPS + ("inspect.get",), "action_id": "room.allow_join"}, "unsupported_op"),
        ({"steps": _STEPS[:-1], "action_id": "room.allow_join"}, "step_skipped"),
        ({"steps": _STEPS[1:] + _STEPS[:1], "action_id": "room.allow_join"}, "step_order"),
        ({"steps": _STEPS + ("hidden",), "action_id": "room.allow_join"}, "bad_step"),
        ({"steps": (), "action_id": "room.allow_join"}, "bad_steps"),
        ({"steps": _STEPS, "action_id": "network.fetch"}, "bad_action"),
        ({"steps": _STEPS + ("room.on_join",), "action_id": "room.allow_join"}, "confirmation_order"),
        ({"steps": ("room.on_join",) + _STEPS, "action_id": "room.allow_join", "confirmation": True}, "confirmation_order"),
        ({"steps": _STEPS, "action_id": "room.allow_join", "executes": True}, "does_not_run"),
        ({"steps": _STEPS, "action_id": "room.allow_join", "joins": True}, "does_not_join"),
        ({"steps": _STEPS, "action_id": "room.allow_join", "holds_sol": True}, "holds_sol"),
    ),
)
def test_the_path_stays_the_ten_steps(kwargs, code):
    with pytest.raises(ObservationError) as caught:
        check_bouncer_flow(**kwargs)
    assert caught.value.code == code


def test_a_revoked_permission_idles():
    seen = check_bouncer_lifecycle(event_kind="plugin.on_permission_revoked")
    assert seen["idle"] is True
    assert seen["acting"] is False
    assert seen["resubscribed"] is False
    assert seen["exited"] is False


def test_a_terminated_subscription_can_resubscribe_while_permitted():
    idle = check_bouncer_lifecycle(event_kind="plugin.on_subscription_terminated")
    assert idle["resubscribed"] is False
    again = check_bouncer_lifecycle(
        event_kind="plugin.on_subscription_terminated",
        resubscribes=True,
        permission_ready=True,
    )
    assert again["resubscribed"] is True
    assert again["idle"] is True


def test_disable_flushes_and_exits():
    seen = check_bouncer_lifecycle(
        event_kind="plugin.on_disable",
        flushes=True,
        closes_sqlite=True,
        exits_in_window=True,
    )
    assert seen["exited"] is True
    assert seen["flushed"] is True
    assert seen["sqlite_closed"] is True
    assert seen["idle"] is False
    assert seen["acting"] is False


def test_a_warning_reduces_and_finishes_the_current_request():
    seen = check_bouncer_lifecycle(
        event_kind="plugin.on_sandbox_warning",
        reduces=True,
        finishes_current=True,
    )
    assert seen["reduced"] is True
    assert seen["acting"] is False
    assert seen["idle"] is False


@pytest.mark.parametrize(
    "kwargs,code",
    (
        ({"event_kind": "plugin.on_permission_revoked", "keeps_acting": True}, "still_acting"),
        ({"event_kind": "plugin.on_permission_revoked", "resubscribes": True}, "resubscribe"),
        ({"event_kind": "plugin.on_permission_revoked", "flushes": True}, "not_this_event"),
        ({"event_kind": "plugin.on_subscription_terminated", "resubscribes": True}, "resubscribe"),
        ({"event_kind": "plugin.on_disable"}, "not_flushed"),
        ({"event_kind": "plugin.on_disable", "flushes": True}, "sqlite_open"),
        (
            {
                "event_kind": "plugin.on_disable",
                "flushes": True,
                "closes_sqlite": True,
            },
            "cleanup_window",
        ),
        (
            {
                "event_kind": "plugin.on_disable",
                "flushes": True,
                "closes_sqlite": True,
                "exits_in_window": True,
                "resubscribes": True,
            },
            "resubscribe",
        ),
        ({"event_kind": "plugin.on_sandbox_warning"}, "not_reduced"),
        (
            {"event_kind": "plugin.on_sandbox_warning", "reduces": True},
            "drop_current",
        ),
        (
            {
                "event_kind": "plugin.on_sandbox_warning",
                "reduces": True,
                "finishes_current": True,
                "expensive": True,
            },
            "reduce_work",
        ),
        ({"event_kind": "plugin.on_sandbox_warning", "runs_unsandboxed": True}, "unsandboxed"),
        ({"event_kind": "room.on_join"}, "bad_event"),
        ({"event_kind": "plugin.on_permission_revoked", "holds_sol": True}, "holds_sol"),
    ),
)
def test_lifecycle_reactions_stay_specific(kwargs, code):
    with pytest.raises(ObservationError) as caught:
        check_bouncer_lifecycle(**kwargs)
    assert caught.value.code == code


def test_the_acceptance_bar_is_not_built():
    seen = check_bouncer_acceptance()
    assert seen == {
        "kind": "bouncer_acceptance",
        "readable": True,
        "stored": False,
        "joins": False,
        "sufficient": True,
        "implemented": False,
        "built": False,
        "next": ("manifest", "skeleton", "host_tasks"),
        "hidden_call": False,
        "undocumented_signal": False,
        "core_database": False,
        "unsandboxed": False,
        "side_channel": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize(
    "flag,code",
    (
        ("hidden_call", "hidden_call"),
        ("undocumented_signal", "undocumented_signal"),
        ("core_database", "core_database"),
        ("unsandboxed", "unsandboxed"),
        ("side_channel", "side_channel"),
        ("implemented", "not_implemented"),
        ("builds", "does_not_build"),
        ("joins", "does_not_join"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_acceptance_refuses_the_extra_path(flag, code):
    with pytest.raises(ObservationError) as caught:
        check_bouncer_acceptance(**{flag: True})
    assert caught.value.code == code
