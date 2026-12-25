"""Keyword-only ALH revocation observation. Does not revoke an artifact."""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_SCOPES = ("creator_key", "manifest", "portable_logic", "backend", "version_line")
_TIMINGS = ("hard_fail", "next_load", "next_refresh", "advisory")
_FLAGS = (
    "public_network",
    "continues_forever",
    "kills_family",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)


def check_alh_revocation(
    *,
    subject_id,
    scope,
    timing,
    public_network=True,
    continues_forever=False,
    kills_family=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(subject_id, str) or subject_id == "":
        raise ObservationError("bad_subject")
    if scope not in _SCOPES:
        raise ObservationError("bad_scope")
    if timing not in _TIMINGS:
        raise ObservationError("bad_timing")
    flags = (
        public_network,
        continues_forever,
        kills_family,
        holds_sol,
        writes_balance,
        routes_sol,
    )
    for flag in flags:
        if type(flag) is not bool:
            raise ObservationError("dishonest_claim")
    if public_network is True and timing == "advisory":
        raise ObservationError("advisory_public")
    if continues_forever is True:
        raise ObservationError("continues")
    if kills_family is True and scope == "backend":
        raise ObservationError("kills_family")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "alh_revocation",
        "readable": True,
        "stored": False,
        "explicit": True,
        "scope": scope,
        "timing": timing,
        "subject_id": subject_id,
    }
