"""Group membership states stay readable and store nothing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_group_membership import MembershipError, check_membership


def _accept(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "group_id": "group-1",
        "identity_id": "identity-1",
        "membership_state": "active",
    }
    fields.update(overrides)
    return check_membership(**fields)


def _refuses(code: str, **overrides: object) -> None:
    with pytest.raises(MembershipError) as caught:
        _accept(**overrides)
    assert caught.value.code == code


@pytest.mark.parametrize(
    ("membership_state", "is_active"),
    [
        ("invited", False),
        ("active", True),
        ("suspended", False),
        ("removed", False),
    ],
)
def test_membership_state(membership_state: str, is_active: bool) -> None:
    result = _accept(membership_state=membership_state)
    assert result == {
        "kind": "membership",
        "group_id": "group-1",
        "identity_id": "identity-1",
        "membership_state": membership_state,
        "active": is_active,
        "may_hold_role": is_active,
        "readable": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_removed_stays_readable() -> None:
    result = _accept(membership_state="removed")
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["active"] is False
    assert result["may_hold_role"] is False
    assert result["kind"] == "membership"


def test_suspended_stays_readable() -> None:
    result = _accept(membership_state="suspended")
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["active"] is False
    assert result["may_hold_role"] is False


@pytest.mark.parametrize("field", ["group_id", "identity_id"])
@pytest.mark.parametrize("missing", ["", None])
def test_id_missing(field: str, missing: object) -> None:
    _refuses("id_missing", **{field: missing})


def test_omitted_group_id() -> None:
    with pytest.raises(MembershipError) as caught:
        check_membership(identity_id="identity-1", membership_state="active")
    assert caught.value.code == "id_missing"


def test_omitted_identity_id() -> None:
    with pytest.raises(MembershipError) as caught:
        check_membership(group_id="group-1", membership_state="active")
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("membership_state", ["", None, "left", "ACTIVE", "deleted"])
def test_bad_state(membership_state: object) -> None:
    _refuses("bad_state", membership_state=membership_state)


def test_deleted() -> None:
    _refuses("deleted", deleted=True, membership_state="removed")


def test_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _refuses("routes_sol", routes_sol=True)


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_membership("group-1", "identity-1", "active")  # type: ignore[misc]
