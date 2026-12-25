"""License observation: a rights contract, not ownership or an attachment."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_license import LicenseError, check_license


def _call(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "license_id": "lic-1",
        "attached_good_id": "good-1",
        "licensor_subject_id": "licensor-1",
        "licensee_subject_id": "licensee-1",
        "scopes": ["execute"],
        "transfer_behavior": "bound_to_owner",
        "license_state": "active",
        "is_attachment": False,
        "is_control_grant": False,
        "is_ownership": False,
        "attached": True,
        "holds_sol": False,
        "writes_balance": False,
    }
    fields.update(overrides)
    return check_license(**fields)  # type: ignore[arg-type]


def _refuse(code: str, **overrides: object) -> None:
    with pytest.raises(LicenseError) as caught:
        _call(**overrides)
    assert caught.value.code == code


def test_license_not_attached() -> None:
    record = _call(attached=False, scopes=["display", "execute"])
    assert record["kind"] == "license"
    assert record["event"] == "license.recorded"
    assert record["attached"] is False
    assert record["scopes"] == ["display", "execute"]
    assert record["detach_allowed"] is False
    assert record["readable"] is True
    assert record["stored"] is False
    assert record["holds_sol"] is False
    assert record["writes_balance"] is False
    assert record["routes_sol"] is False
    assert record["item_deleted"] is False
    assert record["license_id"] == "lic-1"
    assert record["attached_good_id"] == "good-1"
    assert record["licensor_subject_id"] == "licensor-1"
    assert record["licensee_subject_id"] == "licensee-1"


def test_execute_only_does_not_allow_detach() -> None:
    record = _call(scopes=["execute"])
    assert record["scopes"] == ["execute"]
    assert record["detach_allowed"] is False


def test_detach_scope_allows_detach() -> None:
    record = _call(scopes=["execute", "detach", "transfer"])
    assert record["scopes"] == ["execute", "detach", "transfer"]
    assert record["detach_allowed"] is True


@pytest.mark.parametrize("license_state", ["expired", "revoked", "suspended", "active"])
def test_inactive_license_stays_readable(license_state: str) -> None:
    record = _call(license_state=license_state)
    assert record["license_state"] == license_state
    assert record["readable"] is True
    assert record["item_deleted"] is False
    assert record["stored"] is False
    assert record["event"] == "license.recorded"


@pytest.mark.parametrize(
    "transfer_behavior",
    ["bound_to_owner", "bound_to_item", "non_transferable", "requires_relicense"],
)
def test_transfer_behavior_is_recorded(transfer_behavior: str) -> None:
    record = _call(transfer_behavior=transfer_behavior)
    assert record["transfer_behavior"] == transfer_behavior


@pytest.mark.parametrize(
    "field",
    [
        "license_id",
        "attached_good_id",
        "licensor_subject_id",
        "licensee_subject_id",
    ],
)
@pytest.mark.parametrize("value", ["", None, 1, "lic-1".encode()])
def test_id_missing(field: str, value: object) -> None:
    _refuse("id_missing", **{field: value})


@pytest.mark.parametrize(
    "scopes",
    [
        [],
        "execute",
        ("execute",),
        None,
        ["nope"],
        ["execute", "execute"],
        ["execute", 1],
        ["execute", ""],
        ["Execute"],
        ["display", "display"],
    ],
)
def test_bad_scope(scopes: object) -> None:
    _refuse("bad_scope", scopes=scopes)


def test_bad_transfer() -> None:
    _refuse("bad_transfer", transfer_behavior="free")
    _refuse("bad_transfer", transfer_behavior="")
    _refuse("bad_transfer", transfer_behavior=None)


def test_bad_state() -> None:
    _refuse("bad_state", license_state="deleted")
    _refuse("bad_state", license_state="")
    _refuse("bad_state", license_state=None)


@pytest.mark.parametrize("value", [True, None, 1, "yes"])
def test_not_an_attachment(value: object) -> None:
    _refuse("not_an_attachment", is_attachment=value)


@pytest.mark.parametrize("value", [True, None, 1, "yes"])
def test_not_a_control_grant(value: object) -> None:
    _refuse("not_a_control_grant", is_control_grant=value)


@pytest.mark.parametrize("value", [True, None, 1, "yes"])
def test_not_ownership(value: object) -> None:
    _refuse("not_ownership", is_ownership=value)


@pytest.mark.parametrize("value", [None, 1, "false", "true"])
def test_bad_attached(value: object) -> None:
    _refuse("bad_attached", attached=value)


@pytest.mark.parametrize("value", [True, None, 1, "yes"])
def test_holds_sol(value: object) -> None:
    _refuse("holds_sol", holds_sol=value)


@pytest.mark.parametrize("value", [True, None, 1, "yes"])
def test_server_balance(value: object) -> None:
    _refuse("server_balance", writes_balance=value)


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_license("lic-1")  # type: ignore[misc]
