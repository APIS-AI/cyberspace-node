"""Observe that skeleton.json must not carry a render budget."""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_EXACT_FIELDS = frozenset(
    (
        "param_count",
        "vram_estimate",
        "inference_ms_estimate",
        "render_cost_tier",
    )
)

_FORBIDDEN_MARKERS = ("cost", "budget", "weight", "performance")


def _nonempty_str(value, code):
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _require_bool(value):
    if type(value) is not bool:
        raise ObservationError("dishonest_claim")


def _is_forbidden_field(field):
    folded = field.casefold()
    if folded in _EXACT_FIELDS:
        return True
    for marker in _FORBIDDEN_MARKERS:
        if marker in folded:
            return True
    return False


def check_skeleton_forbidden(
    *,
    shard_id,
    field,
    present=True,
    ignored=True,
    used_for_budget=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    shard_id = _nonempty_str(shard_id, "bad_shard")
    field = _nonempty_str(field, "bad_field")
    if not _is_forbidden_field(field):
        raise ObservationError("not_a_cost_field")
    _require_bool(present)
    _require_bool(ignored)
    _require_bool(used_for_budget)
    _require_bool(holds_sol)
    _require_bool(writes_balance)
    _require_bool(routes_sol)
    if ignored is not True:
        raise ObservationError("trusted_cost")
    if used_for_budget is not False:
        raise ObservationError("used_for_budget")
    if holds_sol is not False:
        raise ObservationError("holds_sol")
    if writes_balance is not False:
        raise ObservationError("writes_balance")
    if routes_sol is not False:
        raise ObservationError("routes_sol")
    return {
        "kind": "skeleton_forbidden",
        "readable": True,
        "stored": False,
        "ignored": True,
        "authoritative": False,
        "field": field,
        "shard_id": shard_id,
    }
