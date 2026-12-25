import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_home_ref import (
    ObservationError,
    check_inventory_home_ref,
)


def _valid(**overrides):
    payload = {
        "subject_id": "subject-1",
        "ref": "home-ref-1",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_inventory_home_ref(**_valid(**overrides))
    assert caught.value.code == code


def _accepted(shape, **overrides):
    result = check_inventory_home_ref(**_valid(shape=shape, **overrides))
    assert result == {
        "kind": "inventory_home_ref",
        "readable": True,
        "stored": False,
        "identity_stable": True,
        "subject_id": "subject-1",
        "ref": "home-ref-1",
        "shape": shape,
    }


def test_accept_abstract():
    result = check_inventory_home_ref(**_valid())
    assert result == {
        "kind": "inventory_home_ref",
        "readable": True,
        "stored": False,
        "identity_stable": True,
        "subject_id": "subject-1",
        "ref": "home-ref-1",
        "shape": "abstract",
    }


def test_accept_uri():
    _accepted("uri")


def test_accept_provider():
    _accepted("provider")


def test_accept_vault_set():
    _accepted("vault_set")


def test_accept_alias():
    _accepted("alias")


def test_bad_subject():
    _expect("bad_subject", subject_id="")


def test_bad_ref():
    _expect("bad_ref", ref="")


def test_bad_shape():
    _expect("bad_shape", shape="payload")


def test_payload_bytes():
    _expect("payload_bytes", stores_payload_bytes=True)


def test_identity_rewrite():
    _expect("identity_rewrite", rewrites_identity=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", stores_payload_bytes=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_inventory_home_ref("subject-1", "home-ref-1")
