class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_benchmark_isolation(
    *,
    shard_hash,
    renders_shards,
    sandboxed=True,
    untrusted=True,
    shares_results=False,
    signed_share=False,
    measurement_required=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(shard_hash, str) or shard_hash == "":
        raise ObservationError("bad_hash")

    flags = (
        renders_shards,
        sandboxed,
        untrusted,
        shares_results,
        signed_share,
        measurement_required,
        holds_sol,
        writes_balance,
        routes_sol,
    )
    for flag in flags:
        if not isinstance(flag, bool):
            raise ObservationError("dishonest_claim")

    if sandboxed is False:
        raise ObservationError("unsandboxed")
    if untrusted is False:
        raise ObservationError("trusted_executable")
    if shares_results is True:
        raise ObservationError("shared_benchmark")
    if signed_share is True:
        raise ObservationError("signing_enabled")
    if renders_shards is True:
        if measurement_required is False:
            raise ObservationError("skipped_measurement")
    elif measurement_required is True:
        raise ObservationError("text_measures")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "benchmark_isolation",
        "readable": True,
        "stored": False,
        "sandboxed": True,
        "shared": False,
        "shard_hash": shard_hash,
    }
