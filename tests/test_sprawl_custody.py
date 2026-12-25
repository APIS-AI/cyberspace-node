from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_custody as custody


OWNER = "owner-1"
CUSTODIAN = "custodian-1"
BENEFICIARY = "beneficiary-1"


def _observe(**overrides: object) -> dict[str, object]:
    payload = {
        "custody_id": "custody-1",
        "asset_ref": "asset-1",
        "owner_subject_id": OWNER,
        "custodian_subject_id": CUSTODIAN,
        "custodian_subject_type": "service_principal",
        "beneficiary_subject_id": BENEFICIARY,
        "release_condition_type": "",
        "release_reason": "",
        "record_state": "offered",
        "accepted": False,
        "accepted_at": None,
        "two_active": False,
        "owner_changed": False,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    payload.update(overrides)
    return custody.check_custody_transition(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _observe(**overrides)
    except custody.CustodyError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_offered_stays_offered() -> None:
    offered = _observe()
    assert offered == {
        "kind": "custody_transition",
        "custody_id": "custody-1",
        "asset_ref": "asset-1",
        "owner_subject_id": OWNER,
        "custodian_subject_id": CUSTODIAN,
        "custodian_subject_type": "service_principal",
        "beneficiary_subject_id": BENEFICIARY,
        "release_condition_type": "",
        "release_reason": "",
        "record_state": "offered",
        "accepted": False,
        "accepted_at": None,
        "event": "",
        "holds_sol": False,
        "writes_balance": False,
        "item_deleted": False,
    }


def test_offered_accepted_is_not_yet_active() -> None:
    _refuses("not_yet_active", accepted=True)
    _refuses("not_yet_active", accepted_at=1)


def test_accept() -> None:
    accepted = _observe(
        record_state="active",
        accepted=True,
        accepted_at=1_700_000_000,
        release_condition_type="settlement",
    )
    assert accepted["kind"] == "custody_transition"
    assert accepted["record_state"] == "active"
    assert accepted["event"] == "custody_accepted"
    assert accepted["accepted"] is True
    assert accepted["accepted_at"] == 1_700_000_000
    assert accepted["release_condition_type"] == "settlement"
    assert accepted["release_reason"] == ""
    assert accepted["owner_subject_id"] == OWNER
    assert accepted["custodian_subject_id"] == CUSTODIAN
    assert accepted["holds_sol"] is False
    assert accepted["writes_balance"] is False
    assert accepted["item_deleted"] is False


def test_release_bridge_unwrap_keeps_owner() -> None:
    released = _observe(
        record_state="released",
        accepted=True,
        accepted_at=1_700_000_000,
        release_condition_type="bridge_unwrap",
        release_reason="bridge_unwrap",
    )
    assert released["record_state"] == "released"
    assert released["event"] == "custody_released"
    assert released["release_reason"] == "bridge_unwrap"
    assert released["release_condition_type"] == "bridge_unwrap"
    assert released["owner_subject_id"] == OWNER
    assert released["holds_sol"] is False
    assert released["writes_balance"] is False
    assert released["item_deleted"] is False
    _refuses(
        "owner_unchanged",
        record_state="released",
        release_condition_type="bridge_unwrap",
        release_reason="bridge_unwrap",
        owner_changed=True,
    )


def test_second_active_contract() -> None:
    _refuses(
        "two_custody",
        record_state="active",
        accepted=True,
        accepted_at=1_700_000_000,
        release_condition_type="timeout",
        two_active=True,
    )


def test_custodian_is_owner() -> None:
    _refuses("custodian_is_owner", custodian_subject_id=OWNER)


def test_sol_hold_is_refused() -> None:
    _refuses("holds_sol", holds_sol=True)
    _refuses("server_balance", writes_balance=True)


def test_deleted_item_is_refused() -> None:
    _refuses("item_deleted", item_deleted=True, record_state="expired")
    _refuses("item_deleted", item_deleted=True, record_state="disputed")


def test_expired_defaulted_and_disputed_stay_visible() -> None:
    expired = _observe(record_state="expired")
    assert expired["record_state"] == "expired"
    assert expired["event"] == "custody_expired"
    assert expired["item_deleted"] is False
    defaulted = _observe(record_state="defaulted")
    assert defaulted["record_state"] == "defaulted"
    assert defaulted["event"] == "custody_defaulted"
    assert defaulted["item_deleted"] is False
    disputed = _observe(
        record_state="disputed",
        release_reason="dispute",
        release_condition_type="dispute",
    )
    assert disputed["record_state"] == "disputed"
    assert disputed["event"] == "custody_disputed"
    assert disputed["release_reason"] == "dispute"
    assert disputed["item_deleted"] is False
    assert disputed["owner_subject_id"] == OWNER


def test_other_refusals() -> None:
    _refuses("id_missing", custody_id="")
    _refuses("id_missing", asset_ref="")
    _refuses("bad_state", record_state="pending")
    _refuses("bad_subject_type", custodian_subject_type="wallet")
    _refuses("same_party", beneficiary_subject_id=CUSTODIAN)
    _refuses(
        "bad_release",
        record_state="active",
        accepted=True,
        accepted_at=1,
        release_condition_type="sale",
    )
    _refuses(
        "bad_release",
        record_state="released",
        release_condition_type="bridge_wrap",
        release_reason="bridge_unwrap",
    )


def test_module_writes_nothing() -> None:
    source = Path(custody.__file__).read_text(encoding="utf-8")
    assert "sqlite" not in source.lower()
    assert "open(" not in source
    assert "INSERT" not in source
