"""A catalog row is a claim. This check does not subscribe."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_signal_catalog import ObservationError, check_plugin_signal_catalog


def _join(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "signal": "room.on_join_request",
        "scope": {"room_id": "room-1"},
        "privacy": "identity_visible",
        "permission": "room.join_request_inspect",
        "fidelity": "recover",
        "payload": {
            "join_request_id": "join-1",
            "room_id": "room-1",
            "identity_id": "mina",
            "display_name": "Mina",
            "timestamp": "2026-11-01T00:00:00Z",
        },
    }
    payload.update(overrides)
    return payload


_CASES = {
    "room.on_join_request": _join(),
    "room.on_message": {
        "signal": "room.on_message",
        "scope": {"room_id": "room-1"},
        "privacy": "high_privilege",
        "permission": "room.message_inspect",
        "fidelity": "recover",
        "payload": {
            "message_id": "msg-1",
            "room_id": "room-1",
            "sender_identity_id": "mina",
            "sender_display_name": "Mina",
            "message_kind": "chat",
            "timestamp": "2026-11-01T00:00:00Z",
            "body": "hello",
        },
    },
    "room.on_policy_change": {
        "signal": "room.on_policy_change",
        "scope": {"room_id": "room-1"},
        "privacy": "structural",
        "permission": "room.policy_inspect",
        "fidelity": "recover",
        "payload": {
            "room_id": "room-1",
            "policy_action": "set",
            "target_kind": "role",
            "target_id": "role-1",
            "permission_id": "room.say",
            "new_mode": "allow",
            "timestamp": "2026-11-01T00:00:00Z",
        },
    },
    "room.on_join": {
        "signal": "room.on_join",
        "scope": {"room_id": "room-1"},
        "privacy": "identity_visible",
        "permission": "room.membership_inspect",
        "fidelity": "recover",
        "payload": {
            "room_id": "room-1",
            "identity_id": "mina",
            "display_name": "Mina",
            "participant_id": "part-1",
            "membership_state": "active",
            "timestamp": "2026-11-01T00:00:00Z",
        },
    },
    "object.on_state_change": {
        "signal": "object.on_state_change",
        "scope": {"object_id": "lamp-1"},
        "privacy": "structural",
        "permission": "object.state_inspect",
        "fidelity": "recover",
        "payload": {
            "object_id": "lamp-1",
            "room_id": "room-1",
            "object_kind": "lamp",
            "channel": "power",
            "sequence": 1,
            "value": "on",
            "timestamp": "2026-11-01T00:00:00Z",
        },
    },
    "object.on_position_change": {
        "signal": "object.on_position_change",
        "scope": {"object_id": "lamp-1"},
        "privacy": "structural",
        "permission": "object.position_inspect",
        "fidelity": "latest",
        "payload": {
            "object_id": "lamp-1",
            "room_id": "room-1",
            "x": 1,
            "y": 2.5,
            "z": 0,
            "vx": 0,
            "vy": 0,
            "vz": 0.0,
            "timestamp": "2026-11-01T00:00:00Z",
        },
    },
    "permission.on_revoked": {
        "signal": "permission.on_revoked",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "permission.inspect",
        "fidelity": "recover",
        "payload": {
            "permission_id": "room.join_request_decide",
            "previous_state": "granted",
            "new_state": "revoked",
            "timestamp": "2026-11-01T00:00:00Z",
            "reason": "owner",
        },
    },
    "plugin.on_disable": {
        "signal": "plugin.on_disable",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "",
        "fidelity": "recover",
        "payload": {"reason": "stop", "deadline_ms": 1000},
    },
    "plugin.on_permission_revoked": {
        "signal": "plugin.on_permission_revoked",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "",
        "fidelity": "recover",
        "payload": {"permission_id": "room.join_request_decide"},
    },
    "plugin.on_subscription_terminated": {
        "signal": "plugin.on_subscription_terminated",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "",
        "fidelity": "recover",
        "payload": {
            "subscription_id": "sub-1",
            "signal": "room.on_join_request",
            "reason": "disabled",
        },
    },
    "plugin.on_sandbox_warning": {
        "signal": "plugin.on_sandbox_warning",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "",
        "fidelity": "recover",
        "payload": {"warning_kind": "cpu", "details": "near the cap"},
    },
}


@pytest.mark.parametrize("signal", tuple(_CASES))
def test_each_catalog_name_keeps_its_baseline(signal: str) -> None:
    observed = check_plugin_signal_catalog(**_CASES[signal])
    assert observed["signal"] == signal
    assert observed["subscribed"] is False
    assert observed["stored"] is False
    assert observed["holds_sol"] is False
    assert observed["privacy"] == _CASES[signal]["privacy"]
    assert observed["permission"] == _CASES[signal]["permission"]
    assert observed["fidelity"] == _CASES[signal]["fidelity"]
    assert observed["gated"] is (observed["permission"] != "")
    assert "payload" not in observed
    assert observed["scope_id"]


def test_a_message_may_carry_a_summary_instead_of_the_body() -> None:
    case = dict(_CASES["room.on_message"])
    payload = dict(case["payload"])
    del payload["body"]
    payload["body_summary"] = "hello"
    case["payload"] = payload
    observed = check_plugin_signal_catalog(**case)
    assert observed["fields"][-1] == "body_summary"


def test_a_message_does_not_carry_the_body_and_the_summary() -> None:
    case = dict(_CASES["room.on_message"])
    payload = dict(case["payload"])
    payload["body_summary"] = "hello"
    case["payload"] = payload
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**case)
    assert caught.value.code == "private_dump"


def test_a_room_scoped_object_needs_the_stronger_policy() -> None:
    case = dict(_CASES["object.on_position_change"])
    case["scope"] = {"room_id": "room-1"}
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**case)
    assert caught.value.code == "room_scope_unconstrained"
    observed = check_plugin_signal_catalog(**case, constrained=True)
    assert observed["scope"] == "room_id"
    assert observed["fidelity"] == "latest"


def test_velocity_is_not_a_predicted_position() -> None:
    case = dict(_CASES["object.on_position_change"])
    payload = dict(case["payload"])
    payload["predicted"] = 4
    case["payload"] = payload
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**case)
    assert caught.value.code == "predicted_position"


def test_an_occupancy_count_is_not_room_on_join() -> None:
    case = dict(_CASES["room.on_join"])
    payload = dict(case["payload"])
    payload["occupancy"] = 3
    case["payload"] = payload
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**case)
    assert caught.value.code == "not_occupancy"


def test_the_two_permission_signals_stay_distinct() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**_CASES["permission.on_revoked"], collapsed=True)
    assert caught.value.code == "not_the_same_signal"
    with pytest.raises(ObservationError) as lifecycle:
        check_plugin_signal_catalog(**_CASES["plugin.on_permission_revoked"], collapsed=True)
    assert lifecycle.value.code == "not_the_same_signal"


def test_a_lifecycle_event_is_not_a_subscription() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**_CASES["plugin.on_disable"], claims_gated=True)
    assert caught.value.code == "not_subscription_gated"
    case = dict(_CASES["plugin.on_disable"])
    case["permission"] = "permission.inspect"
    with pytest.raises(ObservationError) as permitted:
        check_plugin_signal_catalog(**case)
    assert permitted.value.code == "not_subscription_gated"


def test_a_gated_signal_stays_gated() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**_join(), claims_gated=False)
    assert caught.value.code == "subscription_required"


@pytest.mark.parametrize(
    "signal",
    (
        "commerce",
        "commerce.on_paid",
        "artifacts",
        "relay.on_forward",
        "federation.on_join",
        "collision.on_hit",
        "ghost",
        "ghost.on_reconcile",
        "marketplace.on_list",
        "room.on_kick",
    ),
)
def test_a_name_outside_the_catalog_is_not_added(signal: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**_join(signal=signal))
    assert caught.value.code == "not_cataloged"


def test_resident_wake_is_not_a_design_catalog_name() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**_join(signal="resident.wake"))
    assert caught.value.code == "light_client_only"


@pytest.mark.parametrize("signal", ("", None, 1, "room.on_join_request "))
def test_a_signal_name_is_exact(signal: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**_join(signal=signal))
    assert caught.value.code in {"bad_signal", "not_cataloged"}


def test_a_lower_fidelity_is_refused() -> None:
    with pytest.raises(ObservationError) as lowered:
        check_plugin_signal_catalog(**_join(), lowers_fidelity=True)
    assert lowered.value.code == "fidelity_lowered"
    with pytest.raises(ObservationError) as ghost:
        check_plugin_signal_catalog(**_join(fidelity="ghost"))
    assert ghost.value.code == "ghost_not_fidelity"
    with pytest.raises(ObservationError) as mismatch:
        check_plugin_signal_catalog(**_join(fidelity="latest"))
    assert mismatch.value.code == "fidelity_mismatch"


def test_a_weaker_permission_is_below_the_baseline() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**_join(permission="room.say"))
    assert caught.value.code == "below_baseline"


def test_the_privacy_tier_is_the_named_one() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**_join(privacy="structural"))
    assert caught.value.code == "privacy_mismatch"


def test_an_extra_field_is_a_private_dump() -> None:
    case = dict(_CASES["room.on_join_request"])
    payload = dict(case["payload"])
    payload["secret"] = "no"
    case["payload"] = payload
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**case)
    assert caught.value.code == "private_dump"


def test_a_missing_field_is_refused() -> None:
    case = dict(_CASES["room.on_join_request"])
    payload = dict(case["payload"])
    del payload["identity_id"]
    case["payload"] = payload
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**case)
    assert caught.value.code == "field_missing"


def test_a_bool_is_not_a_coordinate() -> None:
    case = dict(_CASES["object.on_position_change"])
    payload = dict(case["payload"])
    payload["x"] = True
    case["payload"] = payload
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**case)
    assert caught.value.code == "field_missing"


@pytest.mark.parametrize(
    "flag,code",
    (
        ("subscribes", "does_not_subscribe"),
        ("stores", "does_not_store"),
        ("joins", "does_not_join"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_row_does_not_subscribe_or_keep_a_balance(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_catalog(**_join(), **{flag: True})
    assert caught.value.code == code
