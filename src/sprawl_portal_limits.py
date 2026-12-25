"""Observation-only portal limits.

The longer cooldown and the stricter capacity win. A fee is evaluated at
traversal, not at visibility. This check does not collect a fee. A portal
does not keep a balance. No imports. No file I/O. Stores nothing. Does not
call Solana.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


_CAPACITY_RANK = {"unlimited": 0, "single_file": 1, "bounded_count": 2}


def _cooldown(value):
    if type(value) is bool:
        raise ObservationError("dishonest_claim")
    if type(value) is not int or value < 0:
        raise ObservationError("bad_cooldown")
    return value


def _capacity(value):
    if type(value) is not str or value not in _CAPACITY_RANK:
        raise ObservationError("bad_capacity")
    return value


def _stricter_capacity(capacity_a, capacity_b):
    rank_a = _CAPACITY_RANK[capacity_a]
    rank_b = _CAPACITY_RANK[capacity_b]
    if rank_a > rank_b:
        return capacity_a
    if rank_b > rank_a:
        return capacity_b
    return capacity_a


def check_portal_limits(
    *,
    portal_id,
    cooldown_a,
    cooldown_b,
    capacity_a,
    capacity_b,
    effective_cooldown,
    effective_capacity,
    fee_on_sight=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(portal_id, "bad_portal")
    left = _cooldown(cooldown_a)
    right = _cooldown(cooldown_b)
    end_a = _capacity(capacity_a)
    end_b = _capacity(capacity_b)
    longer = left if left >= right else right
    if type(effective_cooldown) is not int or effective_cooldown != longer:
        raise ObservationError("shorter_cooldown")
    stricter = _stricter_capacity(end_a, end_b)
    if effective_capacity != stricter:
        raise ObservationError("looser_capacity")
    _refuse_flag(fee_on_sight, "fee_on_sight")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "portal_limits",
        "readable": True,
        "stored": False,
        "balance": False,
        "portal_id": portal_id,
        "effective_cooldown": effective_cooldown,
        "effective_capacity": effective_capacity,
    }
