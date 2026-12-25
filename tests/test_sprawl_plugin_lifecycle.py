import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_lifecycle import (
    ObservationError,
    check_plugin_lifecycle,
)


_EVENTS = (
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
)


def _valid(**overrides):
    payload = {
        "event_kind": "plugin.on_disable",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_lifecycle(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "plugin_lifecycle",
        "readable": True,
        "stored": False,
        "event_kind": "plugin.on_disable",
        "acting": False,
        "stopped": True,
        "reduced": False,
    }
    result.update(overrides)
    return result


def test_on_disable():
    result = check_plugin_lifecycle(**_valid())
    assert result == _observation()


def test_on_permission_revoked():
    result = check_plugin_lifecycle(
        **_valid(event_kind="plugin.on_permission_revoked")
    )
    assert result == _observation(event_kind="plugin.on_permission_revoked")


def test_on_subscription_terminated():
    result = check_plugin_lifecycle(
        **_valid(event_kind="plugin.on_subscription_terminated")
    )
    assert result == _observation(event_kind="plugin.on_subscription_terminated")


def test_on_sandbox_warning():
    result = check_plugin_lifecycle(
        **_valid(event_kind="plugin.on_sandbox_warning")
    )
    assert result == _observation(
        event_kind="plugin.on_sandbox_warning",
        stopped=False,
        reduced=True,
    )


def test_bad_event():
    _expect("bad_event", event_kind="signal.event")
    _expect("bad_event", event_kind="")
    _expect("bad_event", event_kind=None)
    _expect("bad_event", event_kind="plugin.on_disable ")


def test_still_acting():
    for event_kind in _EVENTS:
        _expect("still_acting", event_kind=event_kind, keeps_acting=True)


def test_resubscribe():
    for event_kind in _EVENTS:
        _expect(
            "resubscribe",
            event_kind=event_kind,
            resubscribes_without_permission=True,
        )


def test_unsandboxed():
    for event_kind in _EVENTS:
        _expect("unsandboxed", event_kind=event_kind, runs_unsandboxed=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", keeps_acting=1)
    _expect("dishonest_claim", resubscribes_without_permission="yes")
    _expect("dishonest_claim", runs_unsandboxed=None)
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=0)
    _expect("dishonest_claim", routes_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_plugin_lifecycle("plugin.on_disable")
