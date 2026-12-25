"""A relay lease is bounded. It stores nothing and assigns no relay."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_relay_lease import ObservationError, check_relay_lease


# Fixed clock. These tests never read the system clock.
STARTED = 1_700_000_000
NOW = 1_700_001_000
EXPIRES = 1_700_003_600


def _check(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "relay_session_id": "session-1",
        "relay_id": "relay-a",
        "action": "open",
        "lease_started_at": STARTED,
        "lease_expires_at": EXPIRES,
        "now_at": NOW,
    }
    payload.update(overrides)
    return check_relay_lease(**payload)


def test_open_lease_is_bounded_and_unstored() -> None:
    result = _check()
    assert result == {
        "kind": "relay_lease",
        "readable": True,
        "stored": False,
        "action": "open",
        "bounded": True,
        "relay_session_id": "session-1",
        "relay_id": "relay-a",
    }


@pytest.mark.parametrize("action", ["open", "renew", "replace", "close"])
def test_each_action_stays_readable(action: str) -> None:
    result = _check(
        action=action,
        relay_session_id="session-9",
        relay_id="relay-z",
        now_at=STARTED,
    )
    assert result["kind"] == "relay_lease"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["action"] == action
    assert result["bounded"] is True
    assert result["relay_session_id"] == "session-9"
    assert result["relay_id"] == "relay-z"


@pytest.mark.parametrize("field", ["relay_session_id", "relay_id"])
@pytest.mark.parametrize("value", [None, "", 0, False, 1])
def test_missing_identity_is_refused(field: str, value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{field: value})
    assert caught.value.code == "field_missing"


@pytest.mark.parametrize(
    "field,value",
    [
        ("lease_started_at", None),
        ("lease_started_at", "1700000000"),
        ("lease_started_at", 1.5),
        ("lease_started_at", True),
        ("lease_started_at", False),
        ("now_at", None),
        ("now_at", "1700001000"),
        ("now_at", 1.5),
        ("now_at", True),
        ("lease_expires_at", "1700003600"),
        ("lease_expires_at", 1.5),
        ("lease_expires_at", True),
        ("lease_expires_at", False),
    ],
)
def test_non_int_times_are_refused(field: str, value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{field: value})
    assert caught.value.code == "field_missing"


@pytest.mark.parametrize("now_at", [EXPIRES, EXPIRES + 1])
def test_expired_lease_is_refused(now_at: int) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(now_at=now_at)
    assert caught.value.code == "lease_expired"


def test_last_instant_before_expiry_is_readable() -> None:
    result = _check(now_at=EXPIRES - 1)
    assert result["readable"] is True
    assert result["bounded"] is True
    assert result["stored"] is False


def test_missing_expiry_is_unbounded() -> None:
    with pytest.raises(ObservationError) as caught:
        check_relay_lease(
            relay_session_id="session-1",
            relay_id="relay-a",
            action="open",
            lease_started_at=STARTED,
            now_at=NOW,
        )
    assert caught.value.code == "lease_unbounded"


@pytest.mark.parametrize("expires", [STARTED, STARTED - 1])
def test_expiry_not_after_start_is_unbounded(expires: int) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(lease_expires_at=expires)
    assert caught.value.code == "lease_unbounded"


def test_clock_before_start_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _check(now_at=STARTED - 1)
    assert caught.value.code == "lease_not_started"


@pytest.mark.parametrize("action", [None, "", "spin", "OPEN", "open ", 1, True])
def test_bad_action_is_refused(action: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(action=action)
    assert caught.value.code == "bad_action"


@pytest.mark.parametrize("flag", ["per_packet", "constant_rotation"])
def test_rotation_is_deferred(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{flag: True})
    assert caught.value.code == "rotation_deferred"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_sol_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{flag: True})
    assert caught.value.code == flag


def test_false_flags_stay_readable() -> None:
    result = _check(
        per_packet=False,
        constant_rotation=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["bounded"] is True
    assert result["action"] == "open"


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_relay_lease("session-1", "relay-a")  # type: ignore[misc]
