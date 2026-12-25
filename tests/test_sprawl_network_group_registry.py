import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_network_group_registry import (
    ObservationError,
    check_network_group_registry,
)


def _valid(**overrides):
    payload = {
        "group_id": "group-1",
        "group_key": "group-key-public",
        "display_name": "Local Group",
        "owner_identity_id": "owner-1",
        "visibility": "members",
        "metadata": {},
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_network_group_registry(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_network_group_registry(**_valid())
    assert result == {
        "kind": "network_group_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "governs_roles": False,
        "group_id": "group-1",
    }


def test_cross_node_membership_deferred():
    _expect("deferred", cross_node_membership=True)


def test_role_governance_deferred():
    _expect("deferred", role_governance=True)


def test_bad_group():
    _expect("bad_group", group_id="")


def test_bad_group_key():
    _expect("bad_group_key", group_key="")


def test_bad_name():
    _expect("bad_name", display_name="")


def test_bad_owner():
    _expect("bad_owner", owner_identity_id="")


def test_bad_visibility():
    _expect("bad_visibility", visibility="")


def test_bad_metadata():
    _expect("bad_metadata", metadata=[])


def test_private_key():
    _expect("private_key", includes_private_key=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_network_group_registry(
            "group-1",
            "group-key-public",
            "Local Group",
            "owner-1",
            "members",
            {},
        )
