def _load():
    path = __file__.rsplit("/", 1)[0].rsplit("/", 1)[0] + "/sprawl_skeleton_intent.py"
    ns = {}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


def _expected(shard_id="shard-1"):
    return {
        "kind": "skeleton_intent",
        "readable": True,
        "stored": False,
        "informational": True,
        "allocates": False,
        "shard_id": shard_id,
    }


def _refuse(code, **overrides):
    mod = _load()
    try:
        mod["check_skeleton_intent"](shard_id="shard-1", **overrides)
    except mod["ObservationError"] as exc:
        assert exc.code == code
        assert isinstance(exc, Exception)
        return
    raise AssertionError(code)


def test_empty_tier():
    mod = _load()
    got = mod["check_skeleton_intent"](shard_id="shard-1", intended_quality_tier="")
    assert got == _expected()
    got = mod["check_skeleton_intent"](shard_id="shard-1", creator_notes="")
    assert got == _expected()


def test_allowed_tiers():
    mod = _load()
    for tier in ("experimental", "production", "cinematic"):
        got = mod["check_skeleton_intent"](
            shard_id="shard-1",
            intended_quality_tier=tier,
            creator_notes="ui label only",
        )
        assert got == _expected()
        assert "creator_notes" not in got
        assert "balance" not in got


def test_bad_tier():
    _refuse("bad_tier", intended_quality_tier="draft")
    _refuse("bad_tier", intended_quality_tier=None)
    _refuse("bad_tier", intended_quality_tier=1)


def test_non_str_note():
    _refuse("bad_notes", creator_notes=None)
    _refuse("bad_notes", creator_notes=1)
    _refuse("bad_notes", creator_notes=["note"])


def test_refuse_parsed_for_budget():
    _refuse("parsed_for_budget", parsed_for_budget=True)


def test_refuse_allocates_resources():
    _refuse("allocates_resources", allocates_resources=True)


def test_refuse_holds_sol():
    _refuse("holds_sol", holds_sol=True)


def test_refuse_writes_balance():
    _refuse("writes_balance", writes_balance=True)


def test_refuse_routes_sol():
    _refuse("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _refuse("dishonest_claim", parsed_for_budget=None)
    _refuse("dishonest_claim", allocates_resources=0)
    _refuse("dishonest_claim", holds_sol=1)
    _refuse("dishonest_claim", writes_balance="yes")
    _refuse("dishonest_claim", routes_sol="no")


def test_positional_type_error():
    mod = _load()
    try:
        mod["check_skeleton_intent"]("shard-1")
    except TypeError:
        return
    raise AssertionError("TypeError")
