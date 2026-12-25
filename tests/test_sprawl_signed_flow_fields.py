from pathlib import Path


def _load():
    path = str(Path(__file__).resolve().parent.parent / "src" / "sprawl_signed_flow_fields.py")
    namespace = {}
    with open(path, encoding="utf-8") as handle:
        source = handle.read()
    exec(compile(source, path, "exec"), namespace)
    return namespace


def _params(**overrides):
    params = {
        "identity_id": "id-1",
        "key_id": "key-1",
        "key_type": "ed25519",
        "proof_payload": "challenge",
        "nonce": "n1",
        "timestamp": 100,
        "deferred": None,
    }
    params.update(overrides)
    return params


def _refusal(code, **overrides):
    namespace = _load()
    try:
        namespace["check_signed_flow_fields"](**_params(**overrides))
    except namespace["ObservationError"] as err:
        assert err.code == code
        assert isinstance(err, Exception)
        return
    raise AssertionError(code)


def test_accept():
    result = _load()["check_signed_flow_fields"](**_params())
    assert result == {
        "kind": "signed_flow_fields",
        "readable": True,
        "stored": False,
        "signed": False,
    }


def test_missing_field_empty_identity_id():
    _refusal("missing_field", identity_id="")


def test_missing_field_bool_timestamp():
    _refusal("missing_field", timestamp=True)


def test_deferred_recovery():
    _refusal("deferred", deferred="recovery")


def test_deferred_biometric():
    _refusal("deferred", deferred="biometric")


def test_deferred_dm_e2e():
    _refusal("deferred", deferred="dm_e2e")


def test_deferred_plugin_trust_web():
    _refusal("deferred", deferred="plugin_trust_web")


def test_deferred_guardian():
    _refusal("deferred", deferred="guardian")


def test_holds_sol():
    _refusal("holds_sol", holds_sol=True)


def test_writes_balance():
    _refusal("writes_balance", writes_balance=True)


def test_routes_sol():
    _refusal("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _refusal("dishonest_claim", holds_sol=None)
    _refusal("dishonest_claim", writes_balance=0)
    _refusal("dishonest_claim", routes_sol="no")


def test_positional_call_raises_type_error():
    check = _load()["check_signed_flow_fields"]
    try:
        check("id-1", "key-1", "ed25519", "challenge", "n1", 100)
    except TypeError:
        return
    raise AssertionError("positional")
