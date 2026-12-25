"""A subscribe success names delivery. This check does not subscribe."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_subscribe_result import (
    ObservationError,
    check_plugin_subscribe_result,
)


_RECOVER = (
    "room.on_join_request",
    "room.on_message",
    "room.on_policy_change",
    "room.on_join",
    "object.on_state_change",
    "permission.on_revoked",
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
)


def _join(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "signal": "room.on_join_request",
        "scope": {"room_id": "room-1"},
        "subscription_id": "sub-1",
    }
    payload.update(overrides)
    return payload


def _expect(code: str, **payload: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_subscribe_result(**payload)
    assert caught.value.code == code


def test_a_join_result_is_buffered_and_at_least_once() -> None:
    observed = check_plugin_subscribe_result(**_join())
    assert observed == {
        "kind": "plugin_subscribe_result",
        "readable": True,
        "stored": False,
        "joins": False,
        "subscribed": False,
        "issued": False,
        "filters_present": False,
        "filters_applied": False,
        "filters_read": False,
        "signal": "room.on_join_request",
        "scope": "room_id",
        "rewritten": False,
        "buffered": True,
        "at_least_once": True,
        "fidelity": "recover",
        "correlated_by": "event_id",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "sub-1" not in observed.values()
    assert "room-1" not in observed.values()


def test_an_explicit_recover_claim_matches() -> None:
    observed = check_plugin_subscribe_result(**_join(at_least_once=True))
    assert observed["at_least_once"] is True
    assert observed["issued"] is False


def test_optional_filters_are_not_applied_or_kept() -> None:
    observed = check_plugin_subscribe_result(
        **_join(filters={"identity_id": "hidden-person"})
    )
    assert observed["filters_present"] is True
    assert observed["filters_applied"] is False
    assert observed["filters_read"] is False
    assert "hidden-person" not in observed.values()
    assert "identity_id" not in observed.values()


def test_an_empty_filter_object_is_present() -> None:
    observed = check_plugin_subscribe_result(**_join(filters={}))
    assert observed["filters_present"] is True
    assert observed["filters_applied"] is False


def test_a_position_signal_stays_latest() -> None:
    observed = check_plugin_subscribe_result(
        signal="object.on_position_change",
        scope={"object_id": "obj-1"},
        subscription_id="sub-9",
        at_least_once=False,
    )
    assert observed["fidelity"] == "latest"
    assert observed["at_least_once"] is False
    assert observed["buffered"] is True
    assert observed["correlated_by"] == "event_id"
    assert observed["scope"] == "object_id"
    assert "obj-1" not in observed.values()
    assert "sub-9" not in observed.values()


@pytest.mark.parametrize("signal", _RECOVER)
def test_the_other_catalog_names_recover(signal: str) -> None:
    scope = {"plugin_id": "bouncer"} if signal.startswith("plugin.") or signal.startswith("permission.") else {"room_id": "room-1"}
    if signal.startswith("object."):
        scope = {"object_id": "obj-1"}
    observed = check_plugin_subscribe_result(
        signal=signal,
        scope=scope,
        subscription_id="sub-1",
    )
    assert observed["fidelity"] == "recover"
    assert observed["at_least_once"] is True
    assert observed["subscribed"] is False


@pytest.mark.parametrize(
    "signal",
    ("", None, "resident.wake", "room.on_join_request "),
)
def test_the_signal_is_a_catalog_name(signal: object) -> None:
    _expect("bad_signal", **_join(signal=signal))


@pytest.mark.parametrize(
    "scope",
    (
        {},
        {"room_id": ""},
        {"room_id": 1},
        {"zone_id": "z"},
        {"room_id": "room-1", "node_id": "node-1"},
        None,
        ["room_id"],
    ),
)
def test_the_scope_is_one_named_id(scope: object) -> None:
    _expect("bad_scope", **_join(scope=scope))


@pytest.mark.parametrize("blank", ("", None))
def test_the_subscription_id_is_present(blank: object) -> None:
    _expect("subscription_id_missing", **_join(subscription_id=blank))


@pytest.mark.parametrize("filters", (None, [], "room", 1, True))
def test_a_filter_that_is_not_an_object_is_malformed(filters: object) -> None:
    _expect("malformed_filters", **_join(filters=filters))


def test_delivery_is_buffered() -> None:
    _expect("not_buffered", **_join(buffered=False))
    _expect("buffered", **_join(buffered=1))


def test_correlation_is_the_event_id() -> None:
    _expect("event_id", **_join(correlates_by_event_id=False))
    _expect("correlates_by_event_id", **_join(correlates_by_event_id="event_id"))


def test_a_recover_signal_is_at_least_once() -> None:
    _expect("not_at_least_once", **_join(at_least_once=False))
    _expect("at_least_once", **_join(at_least_once=1))


def test_a_latest_signal_is_not_at_least_once() -> None:
    _expect(
        "folded",
        signal="object.on_position_change",
        scope={"object_id": "obj-1"},
        subscription_id="sub-9",
        at_least_once=True,
    )


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("applies_filters", "filters_not_applied"),
        ("read_by_client", "filters_not_read"),
        ("subscribes", "does_not_subscribe"),
        ("issues", "does_not_issue"),
        ("rewrites", "not_rewritten"),
        ("joins", "does_not_join"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_result_does_not_open_the_subscription(field: str, code: str) -> None:
    _expect(code, **_join(**{field: True}))


@pytest.mark.parametrize(
    "field",
    (
        "applies_filters",
        "read_by_client",
        "subscribes",
        "issues",
        "rewrites",
        "joins",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
def test_a_flag_is_a_bool(field: str) -> None:
    _expect(field, **_join(**{field: "yes"}))


def test_positional_arguments_are_refused() -> None:
    with pytest.raises(TypeError):
        check_plugin_subscribe_result("room.on_join_request", {"room_id": "room-1"}, "sub-1")
