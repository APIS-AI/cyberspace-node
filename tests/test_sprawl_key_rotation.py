from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_key_rotation import ObservationError, check_key_rotation


def _args(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "identity_id": "id-1",
        "new_identity_id": "id-1",
        "prior_key_id": "key-1",
        "new_key_id": "key-2",
        "prior_status": "revoked",
        "current_key_id": "key-2",
    }
    payload.update(overrides)
    return payload


def _accepted(**overrides: object) -> dict[str, object]:
    args = _args(**overrides)
    return {
        "kind": "key_rotation",
        "readable": True,
        "stored": False,
        "identity_replaced": False,
        "ceremony_required": False,
        "identity_id": args["identity_id"],
        "current_key_id": args["current_key_id"],
    }


def _refuses(code: str, **overrides: object) -> None:
    try:
        check_key_rotation(**_args(**overrides))
    except ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_accept_revoked() -> None:
    assert check_key_rotation(**_args()) == _accepted()


def test_accept_replaced() -> None:
    overrides = {"prior_status": "replaced"}
    assert check_key_rotation(**_args(**overrides)) == _accepted(**overrides)


def test_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _refuses("routes_sol", routes_sol=True)


def test_dishonest_claim() -> None:
    _refuses("dishonest_claim", holds_sol=None)
    _refuses("dishonest_claim", writes_balance=1)
    _refuses("dishonest_claim", routes_sol="yes")


def test_missing_field() -> None:
    for key in (
        "identity_id",
        "new_identity_id",
        "prior_key_id",
        "new_key_id",
        "current_key_id",
    ):
        _refuses("missing_field", **{key: ""})
        _refuses("missing_field", **{key: None})


def test_identity_replaced() -> None:
    _refuses("identity_replaced", new_identity_id="id-2")


def test_same_key() -> None:
    _refuses("same_key", new_key_id="key-1")


def test_prior_still_current() -> None:
    _refuses("prior_still_current", prior_status="active")
    _refuses("prior_still_current", prior_status="")
    _refuses("prior_still_current", prior_status=None)


def test_missing_current() -> None:
    _refuses("missing_current", current_key_id="key-9")


def test_private_uploaded() -> None:
    _refuses("private_uploaded", private_uploaded=True)


def test_positional_type_error() -> None:
    try:
        check_key_rotation("id-1", "id-1", "key-1", "key-2", "revoked", "key-2")
    except TypeError:
        return
    raise AssertionError("TypeError")
