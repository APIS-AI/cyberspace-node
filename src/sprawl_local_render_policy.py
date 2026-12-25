class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_QUANTIZATION = (
    "fp32",
    "fp16",
    "bf16",
    "int8",
    "int4",
    "ternary",
    "1-bit",
    "mixed",
)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _positive_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not value > 0:
        raise ObservationError("bad_threshold")


def _positive_int(value):
    if isinstance(value, bool) or not isinstance(value, int) or not value > 0:
        raise ObservationError("bad_threshold")


def _unique_allowlist(value):
    if not isinstance(value, list):
        raise ObservationError("bad_allowlist")
    seen = []
    for item in value:
        if item not in _QUANTIZATION or item in seen:
            raise ObservationError("bad_allowlist")
        seen.append(item)


def _unique_creators(value):
    if not isinstance(value, list):
        raise ObservationError("bad_creator")
    seen = []
    for item in value:
        if not isinstance(item, str) or item == "" or item in seen:
            raise ObservationError("bad_creator")
        seen.append(item)


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def check_local_render_policy(
    *,
    client_id,
    max_shard_inference_ms,
    max_shard_vram_mb,
    max_concurrent_shards,
    max_total_vram_mb,
    quantization_allowlist,
    trusted_creators,
    user_editable=True,
    protocol_numbers=False,
    ghost_always=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(client_id, "bad_client")
    _positive_number(max_shard_inference_ms)
    _positive_number(max_shard_vram_mb)
    _positive_number(max_total_vram_mb)
    _positive_int(max_concurrent_shards)
    _unique_allowlist(quantization_allowlist)
    _unique_creators(trusted_creators)
    _require_bool(user_editable)
    _require_bool(protocol_numbers)
    _require_bool(ghost_always)
    _require_bool(holds_sol)
    _require_bool(writes_balance)
    _require_bool(routes_sol)
    if user_editable is not True:
        raise ObservationError("locked_policy")
    if ghost_always is not True:
        raise ObservationError("no_floor")
    if protocol_numbers is not False:
        raise ObservationError("protocol_numbers")
    if holds_sol is not False:
        raise ObservationError("holds_sol")
    if writes_balance is not False:
        raise ObservationError("writes_balance")
    if routes_sol is not False:
        raise ObservationError("routes_sol")
    return {
        "kind": "local_render_policy",
        "readable": True,
        "stored": False,
        "protocol_enforced": False,
        "client_id": client_id,
    }
