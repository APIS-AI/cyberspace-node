from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_owner_recall as recall


OWNER = "owner-1"
POSSESSOR = "custodian-1"
ASSET = "asset-1"
LOCATION = "owner-loc-1"


def _recall(**overrides: object) -> dict[str, object]:
    payload = {
        "asset_ref": ASSET,
        "owner_subject_id": OWNER,
        "possessor_subject_id": POSSESSOR,
        "owner_location_ref": LOCATION,
        "blocker_kind": "",
        "blocker_id": "",
        "block_ends_at": None,
        "owner_changed": False,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    payload.update(overrides)
    return recall.check_owner_recall(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _recall(**overrides)
    except recall.OwnerRecallError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_open_recall_returns_possession_without_changing_owner() -> None:
    observed = _recall()
    assert observed == {
        "kind": "owner_recall",
        "owner_subject_id": OWNER,
        "possessor_subject_id": OWNER,
        "location_ref": LOCATION,
        "recall_blocked": False,
        "blocker_kind": "",
        "blocker_id": "",
        "block_ends_at": None,
        "event": "owner_recall",
        "holds_sol": False,
        "writes_balance": False,
        "item_deleted": False,
    }


def test_wrap_block_names_the_wrap_id() -> None:
    observed = _recall(
        blocker_kind="wrap",
        blocker_id="wrap-9",
        block_ends_at="2026-12-01T00:00:00Z",
    )
    assert observed["recall_blocked"] is True
    assert observed["blocker_kind"] == "wrap"
    assert observed["blocker_id"] == "wrap-9"
    assert observed["block_ends_at"] == "2026-12-01T00:00:00Z"
    assert observed["possessor_subject_id"] == POSSESSOR
    assert observed["owner_subject_id"] == OWNER
    assert observed["event"] == ""
    assert observed["location_ref"] == ""
    assert observed["holds_sol"] is False
    assert observed["writes_balance"] is False
    assert observed["item_deleted"] is False
    assert observed["kind"] == "owner_recall"


def test_custody_block_keeps_possession() -> None:
    observed = _recall(
        blocker_kind="custody",
        blocker_id="custody-4",
        block_ends_at=None,
    )
    assert observed["recall_blocked"] is True
    assert observed["blocker_kind"] == "custody"
    assert observed["blocker_id"] == "custody-4"
    assert observed["block_ends_at"] is None
    assert observed["possessor_subject_id"] == POSSESSOR
    assert observed["owner_subject_id"] == OWNER
    assert observed["event"] == ""


def test_missing_blocker_id_is_unnamed() -> None:
    _refuses("blocker_unnamed", blocker_kind="wrap", blocker_id="")
    _refuses("blocker_unnamed", blocker_kind="custody", blocker_id="")


def test_ownership_change_is_refused() -> None:
    _refuses("owner_unchanged", owner_changed=True)


def test_sol_hold_is_refused() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_other_named_blocks_and_refusals() -> None:
    for kind, record in (
        ("escrow", "escrow-2"),
        ("lease", "lease-3"),
        ("quarantine", "quarantine-5"),
    ):
        observed = _recall(blocker_kind=kind, blocker_id=record)
        assert observed["recall_blocked"] is True
        assert observed["blocker_kind"] == kind
        assert observed["blocker_id"] == record
        assert observed["possessor_subject_id"] == POSSESSOR
        assert observed["owner_subject_id"] == OWNER
    _refuses("bad_blocker", blocker_kind="royalty")
    _refuses("id_missing", asset_ref="")
    _refuses("id_missing", owner_subject_id="")
    _refuses("id_missing", owner_location_ref="")
    _refuses("server_balance", writes_balance=True)
    _refuses("item_deleted", item_deleted=True)


def test_module_writes_nothing() -> None:
    source = (NODE / "src" / "sprawl_owner_recall.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "open(" not in source
    assert "sqlite" not in lowered
    assert "insert" not in lowered
    assert "import sprawl_" not in source
