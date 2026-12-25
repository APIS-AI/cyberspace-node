import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_presence_heartbeat import (
    ObservationError,
    check_presence_heartbeat,
)


def _valid(**overrides):
    payload = {
        "liveness_owner": "agent",
        "participant_controls": "visibility",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_presence_heartbeat(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    for owner in ("agent", "cli", "human"):
        result = check_presence_heartbeat(**_valid(liveness_owner=owner))
        assert result == {
            "kind": "presence_heartbeat",
            "readable": True,
            "stored": False,
            "universal": False,
            "owner": owner,
        }


def test_bad_owner():
    _expect("bad_owner", liveness_owner="")
    _expect("bad_owner", liveness_owner="web")
    _expect("bad_owner", liveness_owner=None)


def test_universal_heartbeat():
    _expect("universal_heartbeat", universal_heartbeat=True)


def test_raw_timing():
    _expect("raw_timing", raw_timing=True)
    _expect("raw_timing", participant_controls="timing")
    _expect("raw_timing", participant_controls="")
    _expect("raw_timing", participant_controls=None)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=1)
    _expect("dishonest_claim", routes_sol="yes")
    _expect("dishonest_claim", universal_heartbeat=1)
    _expect("dishonest_claim", raw_timing=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_presence_heartbeat("agent", "visibility")
