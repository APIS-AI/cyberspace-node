from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_wrap as wrap


OWNER = "owner-1"
BRIDGE = "bridge-1"


def _step(**overrides: object) -> dict[str, object]:
    payload = {
        "wrap_id": "wrap-1",
        "item_id": "item-1",
        "owner_subject_id": OWNER,
        "bridge_subject_id": BRIDGE,
        "from_phase": "",
        "to_phase": "wrap_requested",
        "custody_subject_id": OWNER,
        "lifecycle": "active",
        "ordinary_transfer_blocked": False,
        "external_active": False,
        "item_deleted": False,
        "already_wrapped": False,
        "writes_balance": False,
        "holds_sol": False,
    }
    payload.update(overrides)
    return wrap.check_wrap_transition(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _step(**overrides)
    except wrap.ItemWrapError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_each_allowed_step() -> None:
    requested = _step()
    assert requested == {
        "kind": "wrap_transition",
        "wrap_id": "wrap-1",
        "item_id": "item-1",
        "owner_subject_id": OWNER,
        "bridge_subject_id": BRIDGE,
        "from_phase": "",
        "to_phase": "wrap_requested",
        "custody_subject_id": OWNER,
        "lifecycle": "active",
        "ordinary_transfer_blocked": False,
        "external_active": False,
        "event": "bridge.wrap_requested",
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    opened = _step(
        from_phase="wrap_requested",
        to_phase="wrap_custody_opened",
        custody_subject_id=BRIDGE,
        lifecycle="wrapped_external",
        ordinary_transfer_blocked=True,
    )
    assert opened["to_phase"] == "wrap_custody_opened"
    assert opened["event"] == ""
    assert opened["custody_subject_id"] == BRIDGE
    assert opened["owner_subject_id"] == OWNER
    assert opened["lifecycle"] == "wrapped_external"
    assert opened["ordinary_transfer_blocked"] is True
    assert opened["external_active"] is False
    assert opened["item_deleted"] is False
    pending = _step(
        from_phase="wrap_custody_opened",
        to_phase="wrap_pending_chain",
        custody_subject_id=BRIDGE,
        lifecycle="wrapped_external",
        ordinary_transfer_blocked=True,
    )
    assert pending["to_phase"] == "wrap_pending_chain"
    assert pending["event"] == ""
    assert pending["custody_subject_id"] == BRIDGE
    assert pending["owner_subject_id"] == OWNER
    assert pending["lifecycle"] == "wrapped_external"
    assert pending["ordinary_transfer_blocked"] is True
    assert pending["external_active"] is False
    completed = _step(
        from_phase="wrap_pending_chain",
        to_phase="wrap_completed",
        custody_subject_id=BRIDGE,
        lifecycle="wrapped_external",
        ordinary_transfer_blocked=True,
        external_active=True,
    )
    assert completed["kind"] == "wrap_transition"
    assert completed["to_phase"] == "wrap_completed"
    assert completed["event"] == "bridge.wrap_completed"
    assert completed["owner_subject_id"] == OWNER
    assert completed["custody_subject_id"] == BRIDGE
    assert completed["lifecycle"] == "wrapped_external"
    assert completed["ordinary_transfer_blocked"] is True
    assert completed["external_active"] is True
    assert completed["item_deleted"] is False
    assert completed["holds_sol"] is False
    assert completed["writes_balance"] is False
    assert "bridge.deposit_credited" not in completed.values()
    for name in completed.values():
        assert "withdrawal" not in str(name)


def test_failure_does_not_delete_the_item() -> None:
    failed = _step(
        from_phase="wrap_requested",
        to_phase="wrap_failed",
    )
    assert failed["event"] == "bridge.wrap_failed"
    assert failed["item_deleted"] is False
    assert failed["lifecycle"] == "active"
    assert failed["custody_subject_id"] == OWNER
    assert failed["owner_subject_id"] == OWNER
    assert failed["ordinary_transfer_blocked"] is False
    assert failed["external_active"] is False
    held = _step(
        from_phase="wrap_custody_opened",
        to_phase="wrap_failed",
        custody_subject_id=BRIDGE,
        lifecycle="wrapped_external",
        ordinary_transfer_blocked=True,
    )
    assert held["event"] == "bridge.wrap_failed"
    assert held["item_deleted"] is False
    assert held["custody_subject_id"] == BRIDGE
    assert held["owner_subject_id"] == OWNER
    assert held["lifecycle"] == "wrapped_external"
    assert held["ordinary_transfer_blocked"] is True
    assert held["external_active"] is False
    pending_fail = _step(
        from_phase="wrap_pending_chain",
        to_phase="wrap_failed",
        custody_subject_id=BRIDGE,
        lifecycle="wrapped_external",
        ordinary_transfer_blocked=True,
    )
    assert pending_fail["event"] == "bridge.wrap_failed"
    assert pending_fail["item_deleted"] is False
    assert pending_fail["custody_subject_id"] == BRIDGE
    assert pending_fail["lifecycle"] == "wrapped_external"
    assert pending_fail["to_phase"] == "wrap_failed"
    _refuses(
        "item_deleted",
        from_phase="wrap_custody_opened",
        to_phase="wrap_failed",
        custody_subject_id=BRIDGE,
        lifecycle="wrapped_external",
        ordinary_transfer_blocked=True,
        item_deleted=True,
    )


def test_two_wraps_server_balance_and_holds_sol() -> None:
    _refuses("two_wraps", already_wrapped=True)
    _refuses("server_balance", writes_balance=True)
    _refuses("holds_sol", holds_sol=True)
    _refuses("two_wraps", already_wrapped=1)
    _refuses("server_balance", writes_balance=1)
    _refuses("holds_sol", holds_sol=1)


def test_a_bad_step_is_refused() -> None:
    for origin, dest in (
        ("wrap_completed", "wrap_failed"),
        ("wrap_failed", "wrap_requested"),
        ("wrap_completed", ""),
        ("", "wrap_completed"),
        ("", "wrap_custody_opened"),
        ("wrap_requested", "wrap_pending_chain"),
        ("wrap_requested", "wrap_completed"),
        ("wrap_custody_opened", "wrap_completed"),
        ("wrap_pending_chain", "wrap_requested"),
        ("wrap_completed", "wrap_completed"),
        ("wrap_failed", "wrap_failed"),
        ("wrap_custody_opened", "wrap_requested"),
    ):
        _refuses("bad_transition", from_phase=origin, to_phase=dest)
    _refuses("bad_transition", from_phase=None, to_phase="wrap_requested")
    _refuses("id_missing", wrap_id="")
    _refuses("id_missing", item_id="")
    _refuses("id_missing", owner_subject_id="")
    _refuses("id_missing", bridge_subject_id="")
    _refuses("id_missing", custody_subject_id="")
    _refuses("same_party", bridge_subject_id=OWNER, custody_subject_id=OWNER)
    _refuses("custody_mismatch", custody_subject_id=BRIDGE)
    _refuses("lifecycle_mismatch", lifecycle="wrapped_external")
    _refuses("transfer_mismatch", ordinary_transfer_blocked=True)
    _refuses("external_mismatch", external_active=True)
    opened = {
        "from_phase": "wrap_requested",
        "to_phase": "wrap_custody_opened",
        "custody_subject_id": BRIDGE,
        "lifecycle": "wrapped_external",
        "ordinary_transfer_blocked": True,
        "external_active": False,
    }
    _refuses("custody_mismatch", **{**opened, "custody_subject_id": OWNER})
    _refuses("lifecycle_mismatch", **{**opened, "lifecycle": "active"})
    _refuses("transfer_mismatch", **{**opened, "ordinary_transfer_blocked": False})
    _refuses("external_mismatch", **{**opened, "external_active": True})
    _refuses("transfer_mismatch", **{**opened, "ordinary_transfer_blocked": 1})
    _refuses("external_mismatch", **{**opened, "external_active": 1})


def test_the_module_source_contains_no_sqlite_and_no_solana() -> None:
    source = (NODE / "src" / "sprawl_item_wrap.py").read_text(encoding="utf-8").lower()
    assert "sqlite" not in source
    assert "import solana" not in source
    assert "from solana" not in source
    assert "solana" not in source
    assert "import sprawl_" not in source
    assert "from sprawl_" not in source
