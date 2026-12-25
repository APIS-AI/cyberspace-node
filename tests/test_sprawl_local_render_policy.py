import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_local_render_policy import ObservationError, check_local_render_policy


def _valid(**overrides):
    payload = {
        "client_id": "client-1",
        "max_shard_inference_ms": 7.5,
        "max_shard_vram_mb": 128,
        "max_concurrent_shards": 3,
        "max_total_vram_mb": 2048,
        "quantization_allowlist": ["fp16", "int8", "1-bit"],
        "trusted_creators": ["creator-a"],
        "user_editable": True,
        "protocol_numbers": False,
        "ghost_always": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_local_render_policy(**_valid(**overrides))
    assert caught.value.code == code


def test_empty_lists_and_non_example_thresholds():
    result = check_local_render_policy(
        **_valid(
            max_shard_inference_ms=7.5,
            max_shard_vram_mb=128,
            max_concurrent_shards=3,
            max_total_vram_mb=2048,
            quantization_allowlist=[],
            trusted_creators=[],
        )
    )
    assert result == {
        "kind": "local_render_policy",
        "readable": True,
        "stored": False,
        "protocol_enforced": False,
        "client_id": "client-1",
    }
    assert "balance" not in result
    assert result["stored"] is False


def test_integer_inference_threshold_other_than_example():
    result = check_local_render_policy(**_valid(max_shard_inference_ms=9))
    assert result["client_id"] == "client-1"
    assert result["protocol_enforced"] is False
    assert result["readable"] is True


def test_full_allowlist_and_creators():
    result = check_local_render_policy(
        **_valid(
            quantization_allowlist=[
                "fp32",
                "fp16",
                "bf16",
                "int8",
                "int4",
                "ternary",
                "1-bit",
                "mixed",
            ],
            trusted_creators=["alpha", "beta"],
            max_shard_vram_mb=256.5,
            max_total_vram_mb=1024.0,
        )
    )
    assert result["kind"] == "local_render_policy"
    assert result["stored"] is False


def test_bad_client_empty():
    _expect("bad_client", client_id="")


def test_bad_client_non_str():
    _expect("bad_client", client_id=None)
    _expect("bad_client", client_id=1)


def test_bad_threshold_inference():
    _expect("bad_threshold", max_shard_inference_ms=0)
    _expect("bad_threshold", max_shard_inference_ms=-1.5)
    _expect("bad_threshold", max_shard_inference_ms=True)
    _expect("bad_threshold", max_shard_inference_ms="7.5")


def test_bad_threshold_shard_vram():
    _expect("bad_threshold", max_shard_vram_mb=0)
    _expect("bad_threshold", max_shard_vram_mb=False)
    _expect("bad_threshold", max_shard_vram_mb="128")


def test_bad_threshold_total_vram():
    _expect("bad_threshold", max_total_vram_mb=-0.1)
    _expect("bad_threshold", max_total_vram_mb=True)
    _expect("bad_threshold", max_total_vram_mb=None)


def test_bad_threshold_concurrent():
    _expect("bad_threshold", max_concurrent_shards=0)
    _expect("bad_threshold", max_concurrent_shards=-3)
    _expect("bad_threshold", max_concurrent_shards=3.0)
    _expect("bad_threshold", max_concurrent_shards=True)
    _expect("bad_threshold", max_concurrent_shards="3")


def test_bad_allowlist():
    _expect("bad_allowlist", quantization_allowlist=("fp16",))
    _expect("bad_allowlist", quantization_allowlist=["FP16"])
    _expect("bad_allowlist", quantization_allowlist=["1bit"])
    _expect("bad_allowlist", quantization_allowlist=["fp16", "fp16"])
    _expect("bad_allowlist", quantization_allowlist=["fp32", "nope"])
    _expect("bad_allowlist", quantization_allowlist=None)


def test_bad_creator():
    _expect("bad_creator", trusted_creators="creator-a")
    _expect("bad_creator", trusted_creators=[""])
    _expect("bad_creator", trusted_creators=["a", "a"])
    _expect("bad_creator", trusted_creators=[None])
    _expect("bad_creator", trusted_creators=["ok", 1])


def test_dishonest_claim():
    _expect("dishonest_claim", user_editable=1)
    _expect("dishonest_claim", protocol_numbers="no")
    _expect("dishonest_claim", ghost_always=None)
    _expect("dishonest_claim", holds_sol=0)
    _expect("dishonest_claim", writes_balance="false")
    _expect("dishonest_claim", routes_sol=[])


def test_locked_policy():
    _expect("locked_policy", user_editable=False)


def test_no_floor():
    _expect("no_floor", ghost_always=False)


def test_protocol_numbers():
    _expect("protocol_numbers", protocol_numbers=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_local_render_policy(
            "client-1",
            7.5,
            128,
            3,
            2048,
            [],
            [],
        )
