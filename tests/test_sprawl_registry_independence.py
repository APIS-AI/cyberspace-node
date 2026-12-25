from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_registry_independence as observation


def _params(**overrides):
    params = {
        "node_standalone": True,
        "registry_standalone": True,
        "klaw_required": False,
        "deferred": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    params.update(overrides)
    return params


def _refuses(code: str, **overrides: object) -> None:
    try:
        observation.check_registry_independence(**_params(**overrides))
    except observation.ObservationError as exc:
        assert exc.code == code
        assert isinstance(exc, Exception)
    else:
        raise AssertionError(code)


def test_accepted_call_is_readable_and_not_stored() -> None:
    observed = observation.check_registry_independence(**_params())
    assert observed == {
        "kind": "registry_independence",
        "readable": True,
        "stored": False,
        "node_standalone": True,
        "registry_standalone": True,
        "klaw_required": False,
    }


def test_deferred_key_recovery() -> None:
    _refuses("deferred", deferred="key_recovery")


def test_deferred_wallet_verification() -> None:
    _refuses("deferred", deferred="wallet_verification")


def test_deferred_federated_registry() -> None:
    _refuses("deferred", deferred="federated_registry")


def test_deferred_object_blob_policy() -> None:
    _refuses("deferred", deferred="object_blob_policy")


def test_deferred_banlist_storage() -> None:
    _refuses("deferred", deferred="banlist_storage")


def test_commerce_ledger_is_retired_ledger() -> None:
    _refuses("retired_ledger", deferred="commerce_ledger")


def test_bad_deferred() -> None:
    _refuses("bad_deferred", deferred="not_a_feature")


def test_node_standalone_false_is_not_standalone() -> None:
    _refuses("not_standalone", node_standalone=False)


def test_registry_standalone_false_is_not_standalone() -> None:
    _refuses("not_standalone", registry_standalone=False)


def test_klaw_required() -> None:
    _refuses("klaw_required", klaw_required=True)


def test_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _refuses("routes_sol", routes_sol=True)


def test_non_bool_flag_is_dishonest_claim() -> None:
    _refuses("dishonest_claim", node_standalone=1)


def test_positional_call_raises_type_error() -> None:
    try:
        observation.check_registry_independence(True, True, False)  # type: ignore[misc]
    except TypeError:
        return
    raise AssertionError("positional")
