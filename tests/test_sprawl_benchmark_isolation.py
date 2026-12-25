import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_benchmark_isolation import ObservationError, check_benchmark_isolation

_RENDER = {
    "kind": "benchmark_isolation",
    "readable": True,
    "stored": False,
    "sandboxed": True,
    "shared": False,
    "shard_hash": "shard-1",
}


def test_rendering_client():
    result = check_benchmark_isolation(shard_hash="shard-1", renders_shards=True)
    assert result == _RENDER


def test_text_client():
    result = check_benchmark_isolation(
        shard_hash="shard-1",
        renders_shards=False,
        measurement_required=False,
    )
    assert result == _RENDER


def _raises(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_benchmark_isolation(shard_hash="shard-1", renders_shards=True, **kwargs)
    assert caught.value.code == code


def test_bad_hash():
    with pytest.raises(ObservationError) as caught:
        check_benchmark_isolation(shard_hash="", renders_shards=True)
    assert caught.value.code == "bad_hash"


def test_unsandboxed():
    _raises("unsandboxed", sandboxed=False)


def test_trusted_executable():
    _raises("trusted_executable", untrusted=False)


def test_shared_benchmark():
    _raises("shared_benchmark", shares_results=True)


def test_signing_enabled():
    _raises("signing_enabled", signed_share=True)


def test_skipped_measurement():
    _raises("skipped_measurement", measurement_required=False)


def test_text_measures():
    with pytest.raises(ObservationError) as caught:
        check_benchmark_isolation(shard_hash="shard-1", renders_shards=False)
    assert caught.value.code == "text_measures"


def test_holds_sol():
    _raises("holds_sol", holds_sol=True)


def test_writes_balance():
    _raises("writes_balance", writes_balance=True)


def test_routes_sol():
    _raises("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _raises("dishonest_claim", sandboxed="yes")


def test_positional_call_raises_typeerror():
    with pytest.raises(TypeError):
        check_benchmark_isolation("shard-1", True)
