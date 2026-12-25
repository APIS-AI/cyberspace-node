from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_unwrap as unwrap


OWNER = "owner-1"
BRIDGE = "bridge-1"


def _move(**overrides: object) -> dict[str, object]:
    payload = {
        "unwrap_id": "unwrap-1",
        "item_id": "item-1",
        "owner_subject_id": OWNER,
        "bridge_subject_id": BRIDGE,
        "wrap_status": "wrap_completed",
        "from_status": "",
        "to_status": "unwrap_requested",
        "custody_subject_id": BRIDGE,
        "lifecycle": "wrapped_external",
        "ordinary_transfer_blocked": True,
        "external_active": True,
        "native_active": False,
    }
    payload.update(overrides)
    return unwrap.check_unwrap_transition(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _move(**overrides)
    except unwrap.ItemUnwrapError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _expect(row: dict[str, object], event: str) -> dict[str, object]:
    got = _move(**row)
    assert got == {
        "kind": "unwrap_transition",
        "unwrap_id": "unwrap-1",
        "item_id": "item-1",
        "owner_subject_id": OWNER,
        "bridge_subject_id": BRIDGE,
        "from_status": row["from_status"],
        "status": row["to_status"],
        "custody_subject_id": row["custody_subject_id"],
        "lifecycle": row["lifecycle"],
        "ordinary_transfer_blocked": row["ordinary_transfer_blocked"],
        "external_active": row["external_active"],
        "native_active": row["native_active"],
        "event": event,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert got["owner_subject_id"] != got["bridge_subject_id"]
    assert "deposit" not in str(got["event"])
    assert "withdrawal" not in str(got["event"])
    return got


_REQUESTED = {
    "from_status": "",
    "to_status": "unwrap_requested",
    "custody_subject_id": BRIDGE,
    "lifecycle": "wrapped_external",
    "ordinary_transfer_blocked": True,
    "external_active": True,
    "native_active": False,
}
_PENDING = {
    "from_status": "unwrap_requested",
    "to_status": "unwrap_pending_chain",
    "custody_subject_id": BRIDGE,
    "lifecycle": "wrapped_external",
    "ordinary_transfer_blocked": True,
    "external_active": True,
    "native_active": False,
}
_RELEASED = {
    "from_status": "unwrap_pending_chain",
    "to_status": "unwrap_custody_released",
    "custody_subject_id": OWNER,
    "lifecycle": "wrapped_external",
    "ordinary_transfer_blocked": True,
    "external_active": False,
    "native_active": False,
}
_COMPLETED = {
    "from_status": "unwrap_custody_released",
    "to_status": "unwrap_completed",
    "custody_subject_id": OWNER,
    "lifecycle": "active",
    "ordinary_transfer_blocked": False,
    "external_active": False,
    "native_active": True,
}
_FAIL_REQUESTED = {
    "from_status": "unwrap_requested",
    "to_status": "unwrap_failed",
    "custody_subject_id": BRIDGE,
    "lifecycle": "wrapped_external",
    "ordinary_transfer_blocked": True,
    "external_active": True,
    "native_active": False,
}
_FAIL_PENDING = {
    "from_status": "unwrap_pending_chain",
    "to_status": "unwrap_failed",
    "custody_subject_id": BRIDGE,
    "lifecycle": "wrapped_external",
    "ordinary_transfer_blocked": True,
    "external_active": True,
    "native_active": False,
}


def test_request_keeps_bridge_custody_and_blocks_transfer() -> None:
    requested = _expect(_REQUESTED, "bridge.unwrap_requested")
    assert requested["custody_subject_id"] == BRIDGE
    assert requested["lifecycle"] == "wrapped_external"
    assert requested["ordinary_transfer_blocked"] is True
    assert requested["external_active"] is True
    assert requested["native_active"] is False
    _refuses("custody_mismatch", custody_subject_id=OWNER)
    _refuses("lifecycle_mismatch", lifecycle="active")
    _refuses("transfer_mismatch", ordinary_transfer_blocked=False)
    _refuses("external_mismatch", external_active=False)
    _refuses("two_active", native_active=True, external_active=True)
    _refuses("same_party", bridge_subject_id=OWNER, custody_subject_id=OWNER)


def test_pending_chain_keeps_the_external_representation() -> None:
    pending = _expect(_PENDING, "")
    assert pending["status"] == "unwrap_pending_chain"
    assert pending["event"] == ""
    assert pending["custody_subject_id"] == BRIDGE
    assert pending["lifecycle"] == "wrapped_external"
    assert pending["external_active"] is True
    assert pending["native_active"] is False
    assert pending["ordinary_transfer_blocked"] is True
    _refuses("custody_mismatch", **{**_PENDING, "custody_subject_id": OWNER})
    _refuses("external_mismatch", **{**_PENDING, "external_active": False})
    _refuses("two_active", **{**_PENDING, "native_active": True, "external_active": True})
    _refuses("transfer_mismatch", **{**_PENDING, "ordinary_transfer_blocked": False})


def test_custody_release_retires_external_and_leaves_native_inactive() -> None:
    released = _expect(_RELEASED, "")
    assert released["status"] == "unwrap_custody_released"
    assert released["event"] == ""
    assert released["custody_subject_id"] == OWNER
    assert released["owner_subject_id"] == OWNER
    assert released["lifecycle"] == "wrapped_external"
    assert released["external_active"] is False
    assert released["native_active"] is False
    assert released["ordinary_transfer_blocked"] is True
    _refuses("custody_mismatch", **{**_RELEASED, "custody_subject_id": BRIDGE})
    _refuses("lifecycle_mismatch", **{**_RELEASED, "lifecycle": "active"})
    _refuses("external_mismatch", **{**_RELEASED, "external_active": True, "native_active": False})
    _refuses("native_mismatch", **{**_RELEASED, "native_active": True})
    _refuses("transfer_mismatch", **{**_RELEASED, "ordinary_transfer_blocked": False})


def test_completed_returns_the_native_item() -> None:
    completed = _expect(_COMPLETED, "bridge.unwrap_completed")
    assert completed["status"] == "unwrap_completed"
    assert completed["custody_subject_id"] == OWNER
    assert completed["lifecycle"] == "active"
    assert completed["native_active"] is True
    assert completed["external_active"] is False
    assert completed["ordinary_transfer_blocked"] is False
    assert completed["item_deleted"] is False
    _refuses("custody_mismatch", **{**_COMPLETED, "custody_subject_id": BRIDGE})
    _refuses("lifecycle_mismatch", **{**_COMPLETED, "lifecycle": "wrapped_external"})
    _refuses("native_mismatch", **{**_COMPLETED, "native_active": False})
    _refuses("external_mismatch", **{**_COMPLETED, "external_active": True, "native_active": False})
    _refuses("transfer_mismatch", **{**_COMPLETED, "ordinary_transfer_blocked": True})


def test_failed_unwrap_does_not_activate_the_native_item() -> None:
    for row in (_FAIL_REQUESTED, _FAIL_PENDING):
        failed = _expect(row, "bridge.unwrap_failed")
        assert failed["event"] == "bridge.unwrap_failed"
        assert failed["external_active"] is True
        assert failed["native_active"] is False
        assert failed["lifecycle"] == "wrapped_external"
        assert failed["custody_subject_id"] == BRIDGE
        assert failed["ordinary_transfer_blocked"] is True
        assert failed["item_deleted"] is False
        assert failed["holds_sol"] is False
        assert failed["writes_balance"] is False
        _refuses("two_active", **{**row, "native_active": True, "external_active": True})
        _refuses("external_mismatch", **{**row, "external_active": False})
        _refuses("custody_mismatch", **{**row, "custody_subject_id": OWNER})
        _refuses("lifecycle_mismatch", **{**row, "lifecycle": "active"})
        _refuses("transfer_mismatch", **{**row, "ordinary_transfer_blocked": False})
        _refuses("item_deleted", **{**row, "item_deleted": True})


def test_wrap_not_complete_cannot_unwrap() -> None:
    for status in (
        "wrap_requested",
        "wrap_custody_opened",
        "wrap_pending_chain",
        "wrap_failed",
        "",
        "unwrap_requested",
    ):
        _refuses("wrap_not_complete", wrap_status=status)
    _refuses("wrap_not_complete", wrap_status=None)


def test_two_active_is_refused_on_every_step() -> None:
    for row in (_REQUESTED, _PENDING, _RELEASED, _COMPLETED, _FAIL_REQUESTED, _FAIL_PENDING):
        _refuses(
            "two_active",
            **{**row, "external_active": True, "native_active": True},
        )


def test_server_balance_holds_sol_and_deleted_item_are_refused() -> None:
    _refuses("server_balance", writes_balance=True)
    _refuses("server_balance", writes_balance=1)
    _refuses("holds_sol", holds_sol=True)
    _refuses("holds_sol", holds_sol=1)
    _refuses("item_deleted", item_deleted=True)
    _refuses("server_balance", **{**_COMPLETED, "writes_balance": True})
    _refuses("holds_sol", **{**_FAIL_REQUESTED, "holds_sol": True})


def test_bad_transition_and_missing_ids() -> None:
    for origin, dest in (
        ("", "unwrap_pending_chain"),
        ("", "unwrap_custody_released"),
        ("", "unwrap_completed"),
        ("", "unwrap_failed"),
        ("unwrap_requested", "unwrap_completed"),
        ("unwrap_requested", "unwrap_custody_released"),
        ("unwrap_pending_chain", "unwrap_completed"),
        ("unwrap_pending_chain", "unwrap_requested"),
        ("unwrap_custody_released", "unwrap_failed"),
        ("unwrap_custody_released", "unwrap_requested"),
        ("unwrap_completed", "unwrap_requested"),
        ("unwrap_completed", "unwrap_failed"),
        ("unwrap_failed", "unwrap_requested"),
        ("unwrap_failed", "unwrap_pending_chain"),
        ("unwrap_requested", "unwrap_requested"),
        ("unwrap_completed", "unwrap_completed"),
    ):
        _refuses(
            "bad_transition",
            from_status=origin,
            to_status=dest,
            custody_subject_id=BRIDGE,
            lifecycle="wrapped_external",
            ordinary_transfer_blocked=True,
            external_active=True,
            native_active=False,
        )
    _refuses("bad_transition", from_status=None, to_status="unwrap_requested")
    _refuses("bad_transition", from_status="", to_status=None)
    _refuses("id_missing", unwrap_id="")
    _refuses("id_missing", item_id="")
    _refuses("id_missing", owner_subject_id="")
    _refuses("id_missing", bridge_subject_id="")
    _refuses("id_missing", custody_subject_id="")
    _refuses("id_missing", unwrap_id=None)
    _refuses("id_missing", item_id=1)


def test_source_contains_no_sqlite_and_no_solana() -> None:
    source = (NODE / "src" / "sprawl_item_unwrap.py").read_text(encoding="utf-8").lower()
    assert "sqlite" not in source
    assert "solana" not in source
    assert "import sprawl_" not in source
    assert "from sprawl_" not in source
