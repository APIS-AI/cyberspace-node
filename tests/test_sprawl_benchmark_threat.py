import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_benchmark_threat import ObservationError, check_benchmark_threat

_HASH = "shard-hash-1"


def _check(**overrides):
    payload = {"shard_hash": _HASH, "attack": "timeout"}
    payload.update(overrides)
    return check_benchmark_threat(**payload)


def _record(attack):
    return {
        "kind": "benchmark_threat",
        "readable": True,
        "stored": False,
        "within_policy": True,
        "attack": attack,
        "shard_hash": _HASH,
    }


def _raises(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _check(**overrides)
    assert caught.value.code == code


@pytest.mark.parametrize(
    ("attack", "overrides"),
    [
        ("timeout", {}),
        ("crash", {"blacklist": True}),
        ("vram_ceiling", {}),
        ("swap", {"remeasure": True}),
        ("swarm", {}),
        ("measured", {"ghost": False}),
    ],
)
def test_each_attack_with_required_flags(attack, overrides):
    assert _check(attack=attack, **overrides) == _record(attack)


def test_explicit_false_money_flags_still_accept():
    result = _check(
        ghost=True,
        blacklist=False,
        remeasure=False,
        within_policy=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert result == _record("timeout")
    assert "balance" not in result


@pytest.mark.parametrize("shard_hash", ["", None, 1, b"shard-hash-1", True])
def test_bad_hash(shard_hash):
    with pytest.raises(ObservationError) as caught:
        check_benchmark_threat(shard_hash=shard_hash, attack="timeout")
    assert caught.value.code == "bad_hash"


@pytest.mark.parametrize(
    "attack",
    ["", None, "Timeout", "CRASH", "sybil", "dos", 1, True],
)
def test_bad_attack(attack):
    with pytest.raises(ObservationError) as caught:
        check_benchmark_threat(shard_hash=_HASH, attack=attack)
    assert caught.value.code == "bad_attack"


@pytest.mark.parametrize(
    "flag",
    [
        "ghost",
        "blacklist",
        "remeasure",
        "within_policy",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ],
)
@pytest.mark.parametrize("value", [None, 0, 1, "true", "false"])
def test_dishonest_claim(flag, value):
    _raises("dishonest_claim", **{flag: value})


def test_forced_over_policy():
    _raises("forced_over_policy", within_policy=False)


@pytest.mark.parametrize("attack", ["timeout", "vram_ceiling", "swarm"])
def test_no_ghost(attack):
    _raises("no_ghost", attack=attack, ghost=False)


def test_crash_without_ghost():
    _raises("no_ghost", attack="crash", ghost=False, blacklist=True)


def test_crash_not_blacklisted():
    _raises("not_blacklisted", attack="crash", ghost=True, blacklist=False)


@pytest.mark.parametrize("attack", ["timeout", "vram_ceiling", "swarm"])
def test_bad_blacklist(attack):
    _raises("bad_blacklist", attack=attack, ghost=True, blacklist=True)


def test_measured_bad_blacklist():
    _raises(
        "bad_blacklist",
        attack="measured",
        ghost=False,
        remeasure=False,
        blacklist=True,
    )


def test_swap_same_hash():
    _raises("same_hash", attack="swap", remeasure=False)


def test_measured_same_hash():
    _raises("same_hash", attack="measured", ghost=False, remeasure=True)


def test_measured_still_ghost():
    _raises(
        "still_ghost",
        attack="measured",
        ghost=True,
        blacklist=False,
        remeasure=False,
    )


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag):
    _raises(flag, **{flag: True})


def test_positional_arguments_are_rejected():
    with pytest.raises(TypeError):
        check_benchmark_threat(_HASH, "timeout")
