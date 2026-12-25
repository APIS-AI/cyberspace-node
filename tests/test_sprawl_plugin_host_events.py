"""Three host lifecycle events are claims. This check does not emit them."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_host_events import (
    ObservationError,
    check_plugin_on_disable,
    check_plugin_on_permission_revoked,
    check_plugin_on_subscription_terminated,
)


def _disable(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "reason": "host_disable",
        "deadline_ms": 1000,
    }
    payload.update(overrides)
    return payload


def _revoked(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {"permission_id": "room.join_request_inspect"}
    payload.update(overrides)
    return payload


def _ended(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "subscription_id": "sub-1",
        "reason": "permission_removed",
    }
    payload.update(overrides)
    return payload


def test_disable_stops_new_work_and_flushes() -> None:
    observed = check_plugin_on_disable(**_disable())
    assert observed == {
        "kind": "plugin_host_event",
        "readable": True,
        "stored": False,
        "emitted": False,
        "joins": False,
        "event_kind": "plugin.on_disable",
        "reason": "host_disable",
        "deadline_ms": 1000,
        "stops_new_work": True,
        "local_state_closed": True,
        "may_terminate_after_window": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_disable_may_close_without_a_flush() -> None:
    observed = check_plugin_on_disable(**_disable(flushes=False, closes=True))
    assert observed["local_state_closed"] is True
    assert observed["emitted"] is False


def test_a_zero_deadline_is_a_window_that_has_closed() -> None:
    observed = check_plugin_on_disable(**_disable(deadline_ms=0))
    assert observed["deadline_ms"] == 0
    assert observed["may_terminate_after_window"] is True


@pytest.mark.parametrize("blank", ("", "   ", None))
def test_disable_reason_is_set(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_disable(**_disable(reason=blank))
    assert caught.value.code == "bad_reason"


@pytest.mark.parametrize("deadline", (True, False, 1.5, -1, "1000", None))
def test_deadline_ms_is_a_non_negative_integer(deadline: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_disable(**_disable(deadline_ms=deadline))
    assert caught.value.code == "bad_deadline"


def test_disable_keeps_working_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_disable(**_disable(stops_new_work=False))
    assert caught.value.code == "still_working"


def test_disable_leaves_local_state_open_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_disable(**_disable(flushes=False, closes=False))
    assert caught.value.code == "not_closed"


def test_terminating_inside_the_window_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_disable(**_disable(terminates_before_window=True))
    assert caught.value.code == "early_terminate"


def test_requiring_termination_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_disable(**_disable(requires_termination=True))
    assert caught.value.code == "must_terminate"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("emits", "does_not_emit"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_disable_does_not_emit_or_keep_a_balance(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_disable(**_disable(**{field: True}))
    assert caught.value.code == code


def test_disable_refuses_a_positional_argument() -> None:
    with pytest.raises(TypeError):
        check_plugin_on_disable("host_disable", 1000)  # type: ignore[misc]


def test_a_revocation_stops_the_surface_without_a_reason() -> None:
    observed = check_plugin_on_permission_revoked(**_revoked())
    assert observed == {
        "kind": "plugin_host_event",
        "readable": True,
        "stored": False,
        "emitted": False,
        "joins": False,
        "event_kind": "plugin.on_permission_revoked",
        "permission_id": "room.join_request_inspect",
        "reason_if_any": "",
        "reason_optional": True,
        "stops_surface": True,
        "ends_subscription": False,
        "denies_request": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_a_revocation_may_name_a_reason() -> None:
    observed = check_plugin_on_permission_revoked(**_revoked(reason_if_any="owner"))
    assert observed["reason_if_any"] == "owner"
    assert observed["reason_optional"] is True


def test_a_dependent_subscription_and_a_later_request_may_end() -> None:
    observed = check_plugin_on_permission_revoked(
        **_revoked(ends_subscription=True, denies_request=True, depends=True)
    )
    assert observed["ends_subscription"] is True
    assert observed["denies_request"] is True
    assert observed["stops_surface"] is True


@pytest.mark.parametrize("blank", ("", "   ", None))
def test_the_revoked_permission_is_set(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_permission_revoked(**_revoked(permission_id=blank))
    assert caught.value.code == "bad_permission"


def test_a_revocation_reason_that_is_not_text_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_permission_revoked(**_revoked(reason_if_any=None))
    assert caught.value.code == "bad_reason"


def test_requiring_a_revocation_reason_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_permission_revoked(
            **_revoked(reason_if_any="owner", reason_required=True)
        )
    assert caught.value.code == "reason_optional"


def test_keeping_the_revoked_surface_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_permission_revoked(**_revoked(stops_surface=False))
    assert caught.value.code == "still_using"


@pytest.mark.parametrize(
    "overrides",
    (
        {"ends_subscription": True, "depends": False},
        {"denies_request": True, "depends": False},
    ),
)
def test_an_unrelated_follow_up_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_permission_revoked(**_revoked(**overrides))
    assert caught.value.code == "unrelated"


def test_skipping_the_optional_follow_up_changes_nothing_else() -> None:
    observed = check_plugin_on_permission_revoked(**_revoked(depends=False))
    assert observed["ends_subscription"] is False
    assert observed["denies_request"] is False


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("emits", "does_not_emit"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_a_revocation_does_not_emit_or_keep_a_balance(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_permission_revoked(**_revoked(**{field: True}))
    assert caught.value.code == code


def test_revocation_refuses_a_positional_argument() -> None:
    with pytest.raises(TypeError):
        check_plugin_on_permission_revoked("room.join_request_inspect")  # type: ignore[misc]


@pytest.mark.parametrize(
    "reason",
    (
        "permission_removed",
        "signal_unavailable",
        "target_inaccessible",
        "policy_change",
    ),
)
def test_a_listed_termination_reason_stays_open(reason: str) -> None:
    observed = check_plugin_on_subscription_terminated(**_ended(reason=reason))
    assert observed["reason"] == reason
    assert observed["reason_listed"] is True
    assert observed["reasons_open"] is True
    assert observed["valid"] is False
    assert observed["signal_required"] is False
    assert observed["emitted"] is False


def test_a_termination_outside_the_list_is_still_a_reason() -> None:
    observed = check_plugin_on_subscription_terminated(**_ended(reason="room_archived"))
    assert observed == {
        "kind": "plugin_host_event",
        "readable": True,
        "stored": False,
        "emitted": False,
        "joins": False,
        "event_kind": "plugin.on_subscription_terminated",
        "subscription_id": "sub-1",
        "reason": "room_archived",
        "reason_listed": False,
        "reasons_open": True,
        "signal_required": False,
        "valid": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize("blank", ("", "   ", None))
def test_the_terminated_subscription_is_set(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_subscription_terminated(**_ended(subscription_id=blank))
    assert caught.value.code == "bad_subscription"


@pytest.mark.parametrize("blank", ("", "   ", None))
def test_the_termination_reason_is_set(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_subscription_terminated(**_ended(reason=blank))
    assert caught.value.code == "bad_reason"


def test_closing_the_reason_list_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_subscription_terminated(**_ended(closed=True))
    assert caught.value.code == "reasons_closed"


def test_requiring_signal_on_this_event_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_subscription_terminated(**_ended(signal_required=True))
    assert caught.value.code == "signal_not_required"


def test_a_subscription_that_stays_valid_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_subscription_terminated(**_ended(stays_valid=True))
    assert caught.value.code == "still_valid"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("emits", "does_not_emit"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_a_termination_does_not_emit_or_keep_a_balance(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_on_subscription_terminated(**_ended(**{field: True}))
    assert caught.value.code == code


def test_termination_refuses_a_positional_argument() -> None:
    with pytest.raises(TypeError):
        check_plugin_on_subscription_terminated("sub-1", "permission_removed")  # type: ignore[misc]
