"""The light client answers a fixed set of operations. This check does not."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_client_ops import ObservationError, check_plugin_client_op

_CAPABILITIES = (
    "host.get_context",
    "host.get_permissions",
    "signal.subscribe",
    "action.execute",
    "plugin.call",
    "event.ack",
)


def _context(session: str = "one_shot", **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "session": session,
        "op": "host.get_context",
        "adds_host_actions": True,
        "adds_action_schemas": True,
        "adds_activation_scope": True,
        "lifecycle": {
            "status": "enabled",
            "execution_mode": "subprocess_json_pipe",
            "sandbox_status": "available",
        },
    }
    payload.update(overrides)
    return payload


def test_context_adds_the_light_client_fields() -> None:
    observed = check_plugin_client_op(**_context())
    assert observed == {
        "kind": "plugin_client_op",
        "readable": True,
        "stored": False,
        "answered": True,
        "grants": False,
        "joins": False,
        "subscribes": False,
        "executes": False,
        "acks": False,
        "session": "one_shot",
        "op": "host.get_context",
        "in_table": True,
        "host_actions": True,
        "action_schemas": True,
        "activation_scope": True,
        "lifecycle": ("status", "execution_mode", "sandbox_status"),
        "status": "enabled",
        "execution_mode": "subprocess_json_pipe",
        "sandbox_status": "available",
        "capabilities": _CAPABILITIES,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_a_resident_context_uses_the_client_sandbox_word() -> None:
    observed = check_plugin_client_op(
        **_context(
            "resident",
            lifecycle={
                "status": "unknown",
                "execution_mode": "",
                "sandbox_status": "unavailable",
            },
            capabilities=list(_CAPABILITIES),
        )
    )
    assert observed["session"] == "resident"
    assert observed["status"] == "unknown"
    assert observed["execution_mode"] == ""
    assert observed["sandbox_status"] == "unavailable"
    assert observed["capabilities"] == _CAPABILITIES
    assert observed["grants"] is False


@pytest.mark.parametrize(
    "flag,code",
    (
        ("adds_host_actions", "host_actions_missing"),
        ("adds_action_schemas", "action_schemas_missing"),
        ("adds_activation_scope", "activation_scope_missing"),
    ),
)
def test_context_keeps_the_added_fields(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(**_context(**{flag: False}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "lifecycle,code",
    (
        (None, "lifecycle_field"),
        ({"status": "enabled"}, "lifecycle_field"),
        (
            {
                "status": "enabled",
                "execution_mode": "subprocess_json_pipe",
                "sandbox_status": "available",
                "room_id": "room-1",
            },
            "lifecycle_field",
        ),
        (
            {
                "status": "",
                "execution_mode": "subprocess_json_pipe",
                "sandbox_status": "available",
            },
            "bad_status",
        ),
        (
            {
                "status": "enabled",
                "execution_mode": 1,
                "sandbox_status": "available",
            },
            "bad_mode",
        ),
        (
            {
                "status": "enabled",
                "execution_mode": "subprocess_json_pipe",
                "sandbox_status": "operational",
            },
            "bad_sandbox",
        ),
        (
            {
                "status": "enabled",
                "execution_mode": "subprocess_json_pipe",
                "sandbox_status": True,
            },
            "bad_sandbox",
        ),
    ),
)
def test_lifecycle_is_three_fields(lifecycle: object, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(**_context(lifecycle=lifecycle))
    assert caught.value.code == code


def test_a_short_capability_list_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(**_context(capabilities=("host.get_context",)))
    assert caught.value.code == "capability_list"


def test_permissions_are_answered_on_both_sessions() -> None:
    for session in ("one_shot", "resident"):
        observed = check_plugin_client_op(session=session, op="host.get_permissions")
        assert observed["answered"] is True
        assert observed["in_table"] is True
        assert observed["grants"] is False
        assert observed["session"] == session


def test_a_permission_read_does_not_add_context_fields() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(
            session="one_shot",
            op="host.get_permissions",
            adds_host_actions=True,
        )
    assert caught.value.code == "not_context"


@pytest.mark.parametrize("session", ("one_shot", "resident"))
def test_a_join_request_subscription_is_answered(session: str) -> None:
    observed = check_plugin_client_op(
        session=session,
        op="signal.subscribe",
        signal="room.on_join_request",
    )
    assert observed["answered"] is True
    assert observed["signal"] == "room.on_join_request"
    assert observed["subscribes"] is False
    assert observed["in_table"] is True


def test_a_resident_accepts_the_wake() -> None:
    observed = check_plugin_client_op(
        session="resident",
        op="signal.subscribe",
        signal="resident.wake",
    )
    assert observed["signal"] == "resident.wake"
    assert observed["subscribes"] is False


def test_a_one_shot_does_not_accept_the_wake() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(
            session="one_shot",
            op="signal.subscribe",
            signal="resident.wake",
        )
    assert caught.value.code == "unsupported_signal"


def test_a_resident_rejects_the_other_catalog_names() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(
            session="resident",
            op="signal.subscribe",
            signal="room.on_join",
        )
    assert caught.value.code == "resident_signal_rejected"


def test_unsubscribe_is_resident_only() -> None:
    observed = check_plugin_client_op(
        session="resident",
        op="signal.unsubscribe",
        subscription_id="sub-1",
    )
    assert observed["subscription_id"] == "sub-1"
    assert observed["answered"] is True
    assert observed["in_table"] is True
    with pytest.raises(ObservationError) as one_shot:
        check_plugin_client_op(
            session="one_shot",
            op="signal.unsubscribe",
            subscription_id="sub-1",
        )
    assert one_shot.value.code == "unsupported_op"


@pytest.mark.parametrize("subscription_id", ("", None))
def test_an_unsubscribe_names_the_subscription(subscription_id: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(
            session="resident",
            op="signal.unsubscribe",
            subscription_id=subscription_id,
        )
    assert caught.value.code == "subscription_id_missing"


@pytest.mark.parametrize("session", ("one_shot", "resident"))
def test_action_execute_is_answered_and_does_not_run(session: str) -> None:
    observed = check_plugin_client_op(session=session, op="action.execute")
    assert observed["answered"] is True
    assert observed["executes"] is False
    assert observed["in_table"] is True
    assert observed["grants"] is False


def test_plugin_call_is_one_delegated_action() -> None:
    observed = check_plugin_client_op(
        session="one_shot",
        op="plugin.call",
        delegated=True,
    )
    assert observed == {
        "kind": "plugin_client_op",
        "readable": True,
        "stored": False,
        "answered": True,
        "grants": False,
        "joins": False,
        "subscribes": False,
        "executes": False,
        "acks": False,
        "session": "one_shot",
        "op": "plugin.call",
        "in_table": True,
        "delegated": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_a_resident_plugin_call_is_unsupported() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(session="resident", op="plugin.call", delegated=False)
    assert caught.value.code == "unsupported_op"


def test_a_call_that_is_not_one_action_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(session="one_shot", op="plugin.call", delegated=False)
    assert caught.value.code == "not_one_action"


def test_a_call_names_the_delegation() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(session="one_shot", op="plugin.call")
    assert caught.value.code == "delegated"


@pytest.mark.parametrize("session", ("one_shot", "resident"))
def test_an_ack_names_the_delivered_event(session: str) -> None:
    observed = check_plugin_client_op(
        session=session,
        op="event.ack",
        event_id="event-1",
        delivered_event_id="event-1",
    )
    assert observed["event_id"] == "event-1"
    assert observed["delivered"] is True
    assert observed["acks"] is False
    assert observed["session"] == session


def test_a_different_event_id_is_unknown() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(
            session="one_shot",
            op="event.ack",
            event_id="event-1",
            delivered_event_id="event-2",
        )
    assert caught.value.code == "unknown_event"


@pytest.mark.parametrize("event_id", ("", None))
def test_an_ack_names_an_event(event_id: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(
            session="resident",
            op="event.ack",
            event_id=event_id,
            delivered_event_id="event-1",
        )
    assert caught.value.code == "event_id_missing"


@pytest.mark.parametrize("session", ("one_shot", "resident"))
def test_inspect_is_not_implemented(session: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(session=session, op="inspect.get")
    assert caught.value.code == "unsupported_op"


def test_host_ready_is_resident_startup_and_not_a_row() -> None:
    observed = check_plugin_client_op(session="resident", op="host.ready")
    assert observed["answered"] is True
    assert observed["in_table"] is False
    assert observed["status"] == "ready"
    assert observed["executes"] is False
    named = check_plugin_client_op(session="resident", op="host.ready", status="ready")
    assert named["status"] == "ready"


def test_a_one_shot_ready_is_unsupported() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(session="one_shot", op="host.ready")
    assert caught.value.code == "unsupported_op"


@pytest.mark.parametrize("status", ("starting", "", True, 1))
def test_ready_accepts_only_that_status(status: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(session="resident", op="host.ready", status=status)
    assert caught.value.code == "request_rejected"


@pytest.mark.parametrize(
    "op",
    ("host.delegate", "plugin.dispatch", "plugin.delegate", ""),
)
def test_a_name_outside_the_table_stays_out(op: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(session="one_shot", op=op)
    assert caught.value.code == "not_in_table"


@pytest.mark.parametrize("session", ("", "both", None))
def test_the_session_is_one_shot_or_resident(session: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(session=session, op="host.get_permissions")
    assert caught.value.code == "bad_session"


@pytest.mark.parametrize(
    "flag,code",
    (
        ("grants", "does_not_grant"),
        ("answers", "does_not_answer"),
        ("subscribes", "does_not_subscribe"),
        ("executes", "does_not_execute"),
        ("acks", "does_not_ack"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_answer(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(
            session="one_shot",
            op="action.execute",
            **{flag: True},
        )
    assert caught.value.code == code


def test_a_signal_does_not_ride_on_context() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(**_context(signal="room.on_join_request"))
    assert caught.value.code == "not_subscribe"


def test_a_delegation_flag_does_not_ride_on_permissions() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_client_op(
            session="resident",
            op="host.get_permissions",
            delegated=True,
        )
    assert caught.value.code == "not_plugin_call"
