import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_shard_economy import (
    ObservationError,
    check_shard_economy,
)


def _valid(**overrides):
    payload = {
        "shard_id": "shard-a",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_shard_economy(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    expected = {
        "kind": "shard_economy",
        "readable": True,
        "stored": False,
        "emergent": True,
        "pays": False,
        "shard_id": "shard-a",
    }
    assert check_shard_economy(**_valid()) == expected
    assert check_shard_economy(
        shard_id="shard-a",
        enforced=False,
        pays_efficiency=False,
        locks_out=False,
        same_game_state=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    ) == expected


def test_bad_shard():
    for shard_id in ("", None, 1, b"shard-a"):
        _expect("bad_shard", shard_id=shard_id)


def test_protocol_enforced():
    _expect("protocol_enforced", enforced=True)


def test_pays_creator():
    _expect("pays_creator", pays_efficiency=True)


def test_locked_out():
    _expect("locked_out", locks_out=True)


def test_state_changed():
    _expect("state_changed", same_game_state=False)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    flags = (
        "enforced",
        "pays_efficiency",
        "locks_out",
        "same_game_state",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for flag in flags:
        _expect("dishonest_claim", **{flag: 1})


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_shard_economy("shard-a")
