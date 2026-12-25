"""Observe an ALH budget claim. This check does not grant a budget."""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _text(value):
    if not isinstance(value, str) or value == "":
        raise ObservationError("bad_budget")


def _positive_int(value):
    if type(value) is not int or value <= 0:
        raise ObservationError("bad_budget")


def _flag(value):
    if type(value) is not bool:
        raise ObservationError("dishonest_claim")


def check_alh_budget(
    *,
    bundle_id,
    backend,
    tick_rate,
    time_slice,
    memory_budget,
    concurrency,
    requested=True,
    granted_by_governor=True,
    claims_hardware=False,
    premium_required=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _text(bundle_id)
    _text(backend)
    _text(tick_rate)
    _positive_int(time_slice)
    _positive_int(memory_budget)
    _positive_int(concurrency)
    for value in (
        requested,
        granted_by_governor,
        claims_hardware,
        premium_required,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        _flag(value)
    if requested is False:
        raise ObservationError("not_requested")
    if granted_by_governor is False:
        raise ObservationError("bundle_grants")
    if claims_hardware is True:
        raise ObservationError("claims_hardware")
    if premium_required is True:
        raise ObservationError("premium_baseline")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "alh_budget",
        "readable": True,
        "stored": False,
        "governor_grants": True,
        "premium_baseline": False,
        "bundle_id": bundle_id,
    }
