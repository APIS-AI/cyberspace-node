from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_possession as possession


OWNER = "owner-1"
OTHER = "actor-2"


def _change(**overrides: object) -> dict[str, object]:
    payload = {
        "possession_id": "poss-1",
        "asset_ref": "item:item-1",
        "owner_subject_id": OWNER,
        "possessor_subject_id": OWNER,
        "possessor_subject_type": "canonical_identity",
        "location_type": "inventory",
        "location_ref": "inv-owner-1",
        "record_state": "present",
        "effective_from": 1_700_000_000,
        "owner_changed": False,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    payload.update(overrides)
    return possession.check_possession_change(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _change(**overrides)
    except possession.PossessionError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_container_move_keeps_the_owner() -> None:
    moved = _change(location_type="container", location_ref="bag-1")
    assert moved == {
        "kind": "possession_change",
        "event": "possession_changed",
        "possession_id": "poss-1",
        "asset_ref": "item:item-1",
        "owner_subject_id": OWNER,
        "possessor_subject_id": OWNER,
        "possessor_subject_type": "canonical_identity",
        "location_type": "container",
        "location_ref": "bag-1",
        "record_state": "present",
        "effective_from": 1_700_000_000,
        "owner_changed": False,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_a_different_possessor_is_still_possession() -> None:
    handed = _change(
        possessor_subject_id=OTHER,
        possessor_subject_type="local_actor",
        location_type="room",
        location_ref="room-9",
    )
    assert handed["owner_subject_id"] == OWNER
    assert handed["possessor_subject_id"] == OTHER
    assert handed["possessor_subject_type"] == "local_actor"
    assert handed["location_type"] == "room"
    assert handed["kind"] == "possession_change"
    assert handed["event"] == "possession_changed"
    assert handed["holds_sol"] is False
    assert handed["writes_balance"] is False
    assert handed["item_deleted"] is False
    booth = _change(
        possessor_subject_id="booth-operator",
        possessor_subject_type="service_principal",
        location_type="booth",
        location_ref="booth-3",
    )
    assert booth["owner_subject_id"] == OWNER
    assert booth["possessor_subject_id"] == "booth-operator"
    assert booth["location_type"] == "booth"
    vault = _change(
        possessor_subject_id="vault-operator",
        possessor_subject_type="service_principal",
        location_type="vault",
        location_ref="vault-7",
    )
    assert vault["owner_subject_id"] == OWNER
    assert vault["location_type"] == "vault"
    assert vault["location_ref"] == "vault-7"
    assert vault["event"] == "possession_changed"
    assert vault["holds_sol"] is False
    assert vault["writes_balance"] is False


def test_each_allowed_state_stays_visible() -> None:
    for state in ("present", "reserved", "in_transit", "lost", "quarantined"):
        seen = _change(record_state=state)
        assert seen["record_state"] == state
        assert seen["item_deleted"] is False
        assert seen["owner_subject_id"] == OWNER
        assert seen["event"] == "possession_changed"
        assert seen["kind"] == "possession_change"
        assert seen["holds_sol"] is False
        assert seen["writes_balance"] is False


def test_each_refusal() -> None:
    _refuses("bad_state", record_state="gone")
    _refuses("bad_state", record_state="")
    _refuses("bad_state", record_state=None)
    _refuses("bad_subject_type", possessor_subject_type="avatar")
    _refuses("bad_subject_type", possessor_subject_type="")
    _refuses("bad_subject_type", possessor_subject_type=None)
    _refuses("bad_location", location_type="pocket")
    _refuses("bad_location", location_type="")
    _refuses("bad_location", location_type=None)
    _refuses("id_missing", possession_id="")
    _refuses("id_missing", asset_ref="")
    _refuses("id_missing", owner_subject_id="")
    _refuses("id_missing", possessor_subject_id="")
    _refuses("id_missing", location_ref="")
    _refuses("id_missing", possession_id=None)
    _refuses("id_missing", asset_ref=1)
    _refuses("bad_time", effective_from=True)
    _refuses("bad_time", effective_from="1700000000")
    _refuses("bad_time", effective_from=None)
    _refuses("bad_time", effective_from=1.5)
    _refuses("owner_unchanged", owner_changed=True)
    _refuses("owner_unchanged", owner_changed=1)
    _refuses("item_deleted", item_deleted=True)
    _refuses("item_deleted", item_deleted=1)
    _refuses("holds_sol", holds_sol=True)
    _refuses("holds_sol", holds_sol=1)
    _refuses("server_balance", writes_balance=True)
    _refuses("server_balance", writes_balance=1)


def test_module_does_not_name_a_writer() -> None:
    source = (NODE / "src" / "sprawl_possession.py").read_text(encoding="utf-8")
    assert "open(" not in source
    assert "sqlite" not in source
    assert "INSERT" not in source
