import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_benchmark_cache import ObservationError, check_benchmark_cache

_CACHE = {
    "kind": "benchmark_cache",
    "readable": True,
    "stored": False,
    "private": True,
    "shared": False,
    "shard_hash": "shard-1",
}


def test_no_change():
    result = check_benchmark_cache(
        shard_hash="shard-1",
        hardware_fingerprint="gpu-1",
    )
    assert result == _CACHE


def test_hash_change():
    result = check_benchmark_cache(
        shard_hash="shard-1",
        hardware_fingerprint="gpu-1",
        hash_changed=True,
        rebenchmark=True,
    )
    assert result == _CACHE


def test_hardware_change():
    result = check_benchmark_cache(
        shard_hash="shard-1",
        hardware_fingerprint="gpu-1",
        hardware_changed=True,
        rebenchmark=True,
    )
    assert result == _CACHE


def test_both_changes():
    result = check_benchmark_cache(
        shard_hash="shard-1",
        hardware_fingerprint="gpu-1",
        hash_changed=True,
        hardware_changed=True,
        rebenchmark=True,
    )
    assert result == _CACHE


def _raises(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_benchmark_cache(
            shard_hash="shard-1",
            hardware_fingerprint="gpu-1",
            **kwargs,
        )
    assert caught.value.code == code


def test_bad_hash():
    with pytest.raises(ObservationError) as caught:
        check_benchmark_cache(shard_hash="", hardware_fingerprint="gpu-1")
    assert caught.value.code == "bad_hash"
    with pytest.raises(ObservationError) as caught:
        check_benchmark_cache(shard_hash=None, hardware_fingerprint="gpu-1")
    assert caught.value.code == "bad_hash"


def test_bad_hardware():
    with pytest.raises(ObservationError) as caught:
        check_benchmark_cache(shard_hash="shard-1", hardware_fingerprint="")
    assert caught.value.code == "bad_hardware"
    with pytest.raises(ObservationError) as caught:
        check_benchmark_cache(shard_hash="shard-1", hardware_fingerprint=None)
    assert caught.value.code == "bad_hardware"


def test_shared_cache_when_not_private():
    _raises("shared_cache", private=False)


def test_shared_cache_when_shared():
    _raises("shared_cache", shared=True)


def test_stale_cache_hash():
    _raises("stale_cache", hash_changed=True, rebenchmark=False)


def test_stale_cache_hardware():
    _raises("stale_cache", hardware_changed=True)


def test_stale_cache_both():
    _raises(
        "stale_cache",
        hash_changed=True,
        hardware_changed=True,
        rebenchmark=False,
    )


def test_needless_benchmark():
    _raises("needless_benchmark", rebenchmark=True)


def test_holds_sol():
    _raises("holds_sol", holds_sol=True)


def test_writes_balance():
    _raises("writes_balance", writes_balance=True)


def test_routes_sol():
    _raises("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _raises("dishonest_claim", private="yes")


def test_positional_call_raises_typeerror():
    with pytest.raises(TypeError):
        check_benchmark_cache("shard-1", "gpu-1")
