class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_TIERS = ("", "experimental", "production", "cinematic")


def check_skeleton_intent(
    *,
    shard_id,
    intended_quality_tier="",
    creator_notes="",
    parsed_for_budget=False,
    allocates_resources=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(shard_id, str) or shard_id == "":
        raise ObservationError("bad_shard")
    if (
        not isinstance(intended_quality_tier, str)
        or intended_quality_tier not in _TIERS
    ):
        raise ObservationError("bad_tier")
    if not isinstance(creator_notes, str):
        raise ObservationError("bad_notes")
    flags = (
        ("parsed_for_budget", parsed_for_budget),
        ("allocates_resources", allocates_resources),
        ("holds_sol", holds_sol),
        ("writes_balance", writes_balance),
        ("routes_sol", routes_sol),
    )
    for _name, value in flags:
        if value is not True and value is not False:
            raise ObservationError("dishonest_claim")
    for name, value in flags:
        if value is True:
            raise ObservationError(name)
    return {
        "kind": "skeleton_intent",
        "readable": True,
        "stored": False,
        "informational": True,
        "allocates": False,
        "shard_id": shard_id,
    }
