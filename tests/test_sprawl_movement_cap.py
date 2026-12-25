import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_movement_cap import ObservationError, check_movement_cap


def _valid(**overrides):
    payload = {
        "actor_id": "actor-1",
        "subject": "human",
        "cap_mps": 4,
        "override": False,
        "explicit_rule": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_movement_cap(**_valid(**overrides))
    assert caught.value.code == code


def test_human_subject():
    result = check_movement_cap(**_valid(subject="human"))
    assert result == {
        "kind": "movement_cap",
        "readable": True,
        "stored": False,
        "capped": True,
        "subject": "human",
        "actor_id": "actor-1",
        "cap_mps": 4,
    }
    assert "balance" not in result


def test_agent_subject():
    result = check_movement_cap(**_valid(subject="agent"))
    assert result["subject"] == "agent"
    assert result["capped"] is True
    assert result["stored"] is False
    assert result["readable"] is True


def test_positive_float_cap():
    result = check_movement_cap(**_valid(cap_mps=1.5))
    assert result["cap_mps"] == 1.5
    assert isinstance(result["cap_mps"], float)
    assert result["capped"] is True


def test_explicit_override():
    result = check_movement_cap(**_valid(override=True, explicit_rule=True))
    assert result["kind"] == "movement_cap"
    assert result["capped"] is True
    assert result["cap_mps"] == 4


def test_override_false():
    result = check_movement_cap(**_valid(override=False, explicit_rule=False))
    assert result["stored"] is False
    assert result["readable"] is True
    assert result["capped"] is True


def test_bad_actor():
    _expect("bad_actor", actor_id="")


def test_bad_actor_missing_text():
    _expect("bad_actor", actor_id=None)


def test_bad_subject():
    _expect("bad_subject", subject="room")


def test_cap_zero():
    _expect("uncapped", cap_mps=0)


def test_cap_negative():
    _expect("uncapped", cap_mps=-2.5)


def test_cap_not_a_number():
    _expect("uncapped", cap_mps="fast")


def test_bool_cap():
    _expect("dishonest_claim", cap_mps=True)


def test_bool_cap_false():
    _expect("dishonest_claim", cap_mps=False)


def test_non_bool_flag():
    _expect("dishonest_claim", override=1)


def test_silent_override():
    _expect("silent_override", override=True, explicit_rule=False)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_movement_cap("actor-1", "human", 4)
