import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_render_decision import ObservationError, check_render_decision


def _valid(**overrides):
    payload = {
        "shard_id": "shard-1",
        "fits_policy": True,
        "user_override": False,
        "live": True,
        "ghost": False,
        "ghost_available": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_render_decision(**_valid(**overrides))
    assert caught.value.code == code


def _decision(**overrides):
    result = {
        "kind": "render_decision",
        "readable": True,
        "stored": False,
        "ghost_floor": True,
        "live": True,
        "shard_id": "shard-1",
    }
    result.update(overrides)
    return result


def test_fits_live():
    result = check_render_decision(**_valid())
    assert result == _decision()
    assert result["live"] is True
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "ghost" not in result


def test_over_budget_ghost():
    result = check_render_decision(
        **_valid(
            fits_policy=False,
            user_override=False,
            live=False,
            ghost=True,
        )
    )
    assert result == _decision(live=False)
    assert result["stored"] is False
    assert result["ghost_floor"] is True
    assert result["readable"] is True


def test_user_override_live():
    result = check_render_decision(
        **_valid(
            fits_policy=False,
            user_override=True,
            live=True,
            ghost=False,
        )
    )
    assert result == _decision(live=True)
    assert result["shard_id"] == "shard-1"


def test_fits_with_override_still_live():
    result = check_render_decision(
        **_valid(fits_policy=True, user_override=True, live=True, ghost=False)
    )
    assert result == _decision(live=True)


def test_bad_shard():
    _expect("bad_shard", shard_id="")
    _expect("bad_shard", shard_id=None)
    _expect("bad_shard", shard_id=1)
    _expect("bad_shard", shard_id=True)


def test_no_floor():
    _expect("no_floor", ghost_available=False)
    _expect(
        "no_floor",
        fits_policy=False,
        user_override=False,
        live=False,
        ghost=True,
        ghost_available=False,
    )


def test_both_modes():
    _expect("both_modes", live=True, ghost=True)
    _expect(
        "both_modes",
        fits_policy=False,
        user_override=False,
        live=True,
        ghost=True,
    )
    _expect(
        "both_modes",
        fits_policy=False,
        user_override=True,
        live=True,
        ghost=True,
    )


def test_no_mode():
    _expect("no_mode", live=False, ghost=False)
    _expect(
        "no_mode",
        fits_policy=False,
        user_override=False,
        live=False,
        ghost=False,
    )
    _expect(
        "no_mode",
        fits_policy=False,
        user_override=True,
        live=False,
        ghost=False,
    )


def test_must_render():
    _expect("must_render", fits_policy=True, live=False, ghost=True)


def test_over_budget():
    _expect(
        "over_budget",
        fits_policy=False,
        user_override=False,
        live=True,
        ghost=False,
    )


def test_render_anyway():
    _expect(
        "render_anyway",
        fits_policy=False,
        user_override=True,
        live=False,
        ghost=True,
    )


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)
    _expect(
        "holds_sol",
        fits_policy=False,
        user_override=False,
        live=False,
        ghost=True,
        holds_sol=True,
    )


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", fits_policy=1)
    _expect("dishonest_claim", user_override="yes")
    _expect("dishonest_claim", live=1)
    _expect("dishonest_claim", ghost=0)
    _expect("dishonest_claim", ghost_available=None)
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=0)
    _expect("dishonest_claim", routes_sol=None)
    _expect("dishonest_claim", fits_policy="true")
    _expect("dishonest_claim", live=None, ghost=False)


def test_explicit_false_money_flags():
    result = check_render_decision(
        **_valid(holds_sol=False, writes_balance=False, routes_sol=False)
    )
    assert result == _decision()


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_render_decision("shard-1", True)
