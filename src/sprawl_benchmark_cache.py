class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_benchmark_cache(
    *,
    shard_hash,
    hardware_fingerprint,
    private=True,
    shared=False,
    hash_changed=False,
    hardware_changed=False,
    rebenchmark=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(shard_hash, str) or shard_hash == "":
        raise ObservationError("bad_hash")
    if not isinstance(hardware_fingerprint, str) or hardware_fingerprint == "":
        raise ObservationError("bad_hardware")

    flags = (
        private,
        shared,
        hash_changed,
        hardware_changed,
        rebenchmark,
        holds_sol,
        writes_balance,
        routes_sol,
    )
    for flag in flags:
        if not isinstance(flag, bool):
            raise ObservationError("dishonest_claim")

    if private is False or shared is True:
        raise ObservationError("shared_cache")
    if hash_changed is True or hardware_changed is True:
        if rebenchmark is False:
            raise ObservationError("stale_cache")
    elif rebenchmark is True:
        raise ObservationError("needless_benchmark")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "benchmark_cache",
        "readable": True,
        "stored": False,
        "private": True,
        "shared": False,
        "shard_hash": shard_hash,
    }
