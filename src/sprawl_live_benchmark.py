class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_str(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _nonneg_number(value, code):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not value >= 0:
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_live_benchmark(
    *,
    shard_hash,
    hardware_fingerprint,
    sample_count,
    median_ms,
    p95_ms,
    peak_vram_mb,
    shared=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_str(shard_hash, "bad_hash")
    _nonempty_str(hardware_fingerprint, "bad_hardware")
    if isinstance(sample_count, bool) or not isinstance(sample_count, int) or sample_count < 1:
        raise ObservationError("bad_samples")
    _nonneg_number(median_ms, "bad_median")
    _nonneg_number(peak_vram_mb, "bad_vram")
    if (
        isinstance(p95_ms, bool)
        or not isinstance(p95_ms, (int, float))
        or not p95_ms >= median_ms
    ):
        raise ObservationError("bad_p95")
    _refuse_flag(shared, "shared")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "live_benchmark",
        "readable": True,
        "stored": False,
        "shared": False,
        "shard_hash": shard_hash,
    }
