def _load():
    path = __file__.rsplit("/", 1)[0].rsplit("/", 1)[0] + "/sprawl_key_record.py"
    ns = {}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


def _kwargs(**overrides):
    values = {
        "key_id": "key-1",
        "identity_id": "id-1",
        "key_type": "ed25519",
        "public_key": "pub",
        "status": "active",
        "issued_at": "2026-10-07T00:00:00Z",
    }
    values.update(overrides)
    return values


def _expected(key_id="key-1", status="active"):
    return {
        "kind": "key_record",
        "readable": True,
        "stored": False,
        "has_private": False,
        "identity_is_key": False,
        "key_id": key_id,
        "status": status,
    }


def test_accept_active_metadata_none():
    mod = _load()
    got = mod["check_key_record"](**_kwargs())
    assert got == _expected()
    got = mod["check_key_record"](
        **_kwargs(metadata=None, revoked_at=None, replaced_by_key_id=None)
    )
    assert got == _expected()


def test_accept_active_metadata_empty_dict():
    mod = _load()
    got = mod["check_key_record"](**_kwargs(metadata={}))
    assert got == _expected()


def test_accept_revoked():
    mod = _load()
    got = mod["check_key_record"](**_kwargs(status="revoked"))
    assert got == _expected(status="revoked")


def test_accept_replaced():
    mod = _load()
    got = mod["check_key_record"](**_kwargs(status="replaced"))
    assert got == _expected(status="replaced")


def _refuse(code, **overrides):
    mod = _load()
    try:
        mod["check_key_record"](**_kwargs(**overrides))
    except mod["ObservationError"] as exc:
        assert exc.code == code
        assert isinstance(exc, Exception)
        return
    raise AssertionError(code)


def test_refuse_holds_sol():
    _refuse("holds_sol", holds_sol=True)


def test_refuse_writes_balance():
    _refuse("writes_balance", writes_balance=True)


def test_refuse_routes_sol():
    _refuse("routes_sol", routes_sol=True)


def test_refuse_dishonest_claim():
    _refuse("dishonest_claim", holds_sol=None)
    _refuse("dishonest_claim", writes_balance=0)
    _refuse("dishonest_claim", routes_sol="yes")


def test_refuse_private_key():
    _refuse("private_key", private_key="secret")
    _refuse("private_key", private_key="")


def test_refuse_missing_field():
    _refuse("missing_field", key_id="")
    _refuse("missing_field", key_id=None)
    _refuse("missing_field", identity_id="")
    _refuse("missing_field", identity_id=None)
    _refuse("missing_field", key_type="")
    _refuse("missing_field", key_type=1)
    _refuse("missing_field", public_key="")
    _refuse("missing_field", public_key=None)
    _refuse("missing_field", issued_at="")
    _refuse("missing_field", issued_at=None)


def test_refuse_bad_status():
    _refuse("bad_status", status="expired")
    _refuse("bad_status", status="")
    _refuse("bad_status", status=None)


def test_refuse_identity_is_key():
    _refuse("identity_is_key", key_id="same", identity_id="same")


def test_refuse_bad_metadata():
    _refuse("bad_metadata", metadata=[])
    _refuse("bad_metadata", metadata="note")
    _refuse("bad_metadata", metadata=0)


def test_check_order():
    _refuse("holds_sol", holds_sol=True, private_key="secret", key_id="")
    _refuse("writes_balance", writes_balance=True, routes_sol=True)
    _refuse("routes_sol", routes_sol=True, private_key="secret")
    _refuse("dishonest_claim", holds_sol=1, private_key="secret")
    _refuse("private_key", private_key="secret", key_id="")
    _refuse("missing_field", key_id="", status="nope", identity_id="key-1")
    _refuse("bad_status", status="nope", key_id="same", identity_id="same")
    _refuse("identity_is_key", key_id="same", identity_id="same", metadata=[])


def test_positional_type_error():
    mod = _load()
    try:
        mod["check_key_record"](
            "key-1",
            "id-1",
            "ed25519",
            "pub",
            "active",
            "2026-10-07T00:00:00Z",
        )
    except TypeError:
        return
    raise AssertionError("TypeError")
