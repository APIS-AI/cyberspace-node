import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_live_benchmark import ObservationError, check_live_benchmark

_OK = {
    "kind": "live_benchmark",
    "readable": True,
    "stored": False,
    "shared": False,
    "shard_hash": "shard-a",
}


def _valid(**overrides):
    payload = {
        "shard_hash": "shard-a",
        "hardware_fingerprint": "gpu-a",
        "sample_count": 3,
        "median_ms": 4,
        "p95_ms": 5,
        "peak_vram_mb": 128,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_live_benchmark(**_valid(**overrides))
    assert caught.value.code == code


def test_sample_count_other_than_eight():
    result = check_live_benchmark(**_valid(sample_count=3))
    assert result == _OK


def test_p95_equal_to_median():
    result = check_live_benchmark(**_valid(sample_count=1, median_ms=0, p95_ms=0, peak_vram_mb=0.0))
    assert result == _OK


def test_bad_hash():
    _expect("bad_hash", shard_hash="")
    _expect("bad_hash", shard_hash=None)


def test_bad_hardware():
    _expect("bad_hardware", hardware_fingerprint="")
    _expect("bad_hardware", hardware_fingerprint=12)


def test_bad_samples():
    _expect("bad_samples", sample_count=0)
    _expect("bad_samples", sample_count=True)
    _expect("bad_samples", sample_count=1.5)


def test_bad_median():
    _expect("bad_median", median_ms=-1)
    _expect("bad_median", median_ms=True)


def test_bad_vram():
    _expect("bad_vram", peak_vram_mb=-0.1)
    _expect("bad_vram", peak_vram_mb=False)


def test_bad_p95():
    _expect("bad_p95", p95_ms=3)
    _expect("bad_p95", p95_ms=True)


def test_shared():
    _expect("shared", shared=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", shared=1)
    _expect("dishonest_claim", holds_sol=0)
    _expect("dishonest_claim", writes_balance="no")
    _expect("dishonest_claim", routes_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_live_benchmark("shard-a", "gpu-a", 3, 4, 5, 128)
