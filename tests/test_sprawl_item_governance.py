from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_governance as gov


ITEM = "item-1"


def _suspend(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": ITEM,
        "actor_role": "owner",
        "action": "inspect",
    }
    payload.update(overrides)
    return gov.check_item_suspend(**payload)


def _quarantine(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": ITEM,
        "actor_role": "node_operator",
        "reason": "contraband",
        "authority_ref": "auth-1",
    }
    payload.update(overrides)
    return gov.check_item_quarantine(**payload)


def _clear(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": ITEM,
        "from_lifecycle": "suspended",
        "to_lifecycle": "active",
        "imposer_role": "owner",
        "actor_role": "owner",
        "dispute_resolved": False,
    }
    payload.update(overrides)
    return gov.check_item_clear(**payload)


def _destroy(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": ITEM,
        "actor_role": "owner",
        "reason": "owner_request",
        "lifecycle": "active",
    }
    payload.update(overrides)
    return gov.check_item_destroy(**payload)


def _refuses(fn, code: str, **overrides: object) -> None:
    try:
        fn(**overrides)
    except gov.ItemGovernanceError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_suspend_inspect_is_allowed() -> None:
    seen = _suspend()
    assert seen == {
        "kind": "item_suspend",
        "item_id": ITEM,
        "actor_role": "owner",
        "action": "inspect",
        "allowed": True,
        "exercised": False,
        "event": "",
        "lifecycle": "suspended",
        "holds_sol": False,
        "writes_balance": False,
    }
    placed = _suspend(action="place")
    assert placed["allowed"] is True
    assert placed["action"] == "place"
    assert placed["lifecycle"] == "suspended"
    assert placed["holds_sol"] is False
    assert placed["writes_balance"] is False


def test_suspend_refusals() -> None:
    _refuses(_suspend, "suspend_denied", actor_role="guest")
    _refuses(_suspend, "suspend_denied", actor_role="")
    _refuses(_suspend, "suspend_denied", actor_role=None)
    _refuses(_suspend, "transfer_blocked", action="transfer")
    _refuses(_suspend, "transfer_blocked", actor_role="node_operator", action="transfer")
    _refuses(_suspend, "transfer_blocked", actor_role="registry", action="transfer")
    _refuses(_suspend, "place_blocked", actor_role="node_operator", action="place")
    _refuses(_suspend, "place_blocked", actor_role="registry", action="place")
    _refuses(_suspend, "exercise_blocked", action="exercise")
    _refuses(_suspend, "exercise_blocked", actor_role="node_operator", action="exercise")
    _refuses(_suspend, "exercise_blocked", actor_role="registry", action="exercise")
    _refuses(_suspend, "bad_action", action="drop")
    _refuses(_suspend, "bad_action", action="")
    _refuses(_suspend, "bad_action", action=None)
    _refuses(_suspend, "id_missing", item_id="")


def test_quarantine_by_node_operator() -> None:
    seen = _quarantine()
    assert seen == {
        "kind": "item_quarantine",
        "item_id": ITEM,
        "actor_role": "node_operator",
        "reason": "contraband",
        "authority_ref": "auth-1",
        "lifecycle": "quarantined",
        "transfer_blocked": True,
        "exercise_blocked": True,
        "event": "item.status_changed",
        "holds_sol": False,
        "writes_balance": False,
    }
    registry = _quarantine(actor_role="registry", authority_ref="reg-9")
    assert registry["actor_role"] == "registry"
    assert registry["transfer_blocked"] is True
    assert registry["exercise_blocked"] is True
    assert registry["holds_sol"] is False
    assert registry["writes_balance"] is False


def test_quarantine_refusals() -> None:
    _refuses(_quarantine, "quarantine_denied", actor_role="owner")
    _refuses(_quarantine, "quarantine_denied", actor_role="guest")
    _refuses(_quarantine, "quarantine_denied", actor_role="")
    _refuses(_quarantine, "quarantine_denied", actor_role=None)
    _refuses(_quarantine, "reason_missing", reason="")
    _refuses(_quarantine, "reason_missing", reason=None)
    _refuses(_quarantine, "authority_missing", authority_ref="")
    _refuses(_quarantine, "authority_missing", authority_ref=None)
    _refuses(_quarantine, "id_missing", item_id="")


def test_clear_suspension_to_active() -> None:
    seen = _clear()
    assert seen == {
        "kind": "item_clear",
        "item_id": ITEM,
        "from_lifecycle": "suspended",
        "to_lifecycle": "active",
        "imposer_role": "owner",
        "actor_role": "owner",
        "dispute_resolved": False,
        "record_kept": True,
        "deleted": False,
        "event": "item.status_changed",
        "lifecycle": "active",
        "holds_sol": False,
        "writes_balance": False,
    }
    higher = _clear(imposer_role="owner", actor_role="registry")
    assert higher["event"] == "item.status_changed"
    assert higher["holds_sol"] is False
    voided = _clear(
        from_lifecycle="quarantined",
        to_lifecycle="destroyed",
        imposer_role="node_operator",
        actor_role="registry",
    )
    assert voided["record_kept"] is True
    assert voided["deleted"] is False
    assert voided["event"] == "item.destroyed"
    assert voided["lifecycle"] == "destroyed"
    assert voided["holds_sol"] is False
    assert voided["writes_balance"] is False
    disputed = _clear(
        from_lifecycle="quarantined",
        to_lifecycle="suspended",
        imposer_role="registry",
        actor_role="owner",
        dispute_resolved=True,
    )
    assert disputed["dispute_resolved"] is True
    assert disputed["to_lifecycle"] == "suspended"
    assert disputed["event"] == "item.status_changed"


def test_clear_refusals() -> None:
    _refuses(_clear, "bad_state", from_lifecycle="active")
    _refuses(_clear, "bad_state", from_lifecycle="destroyed")
    _refuses(_clear, "bad_state", from_lifecycle="")
    _refuses(_clear, "bad_state", from_lifecycle=None)
    _refuses(_clear, "bad_transition", to_lifecycle="destroyed")
    _refuses(_clear, "bad_transition", to_lifecycle="suspended")
    _refuses(_clear, "bad_transition", to_lifecycle="quarantined")
    _refuses(_clear, "bad_transition", to_lifecycle="")
    _refuses(
        _clear,
        "bad_transition",
        from_lifecycle="quarantined",
        to_lifecycle="wrapped_external",
    )
    _refuses(
        _clear,
        "bad_transition",
        from_lifecycle="quarantined",
        to_lifecycle=None,
    )
    _refuses(_clear, "authority_low", imposer_role="node_operator", actor_role="owner")
    _refuses(_clear, "authority_low", imposer_role="registry", actor_role="node_operator")
    _refuses(_clear, "authority_low", imposer_role="registry", actor_role="owner")
    _refuses(_clear, "authority_low", imposer_role="owner", actor_role="guest")
    _refuses(_clear, "authority_low", imposer_role="guest", actor_role="registry")
    _refuses(_clear, "id_missing", item_id="")


def test_destroy_by_owner_keeps_the_record() -> None:
    seen = _destroy()
    assert seen == {
        "kind": "item_destroy",
        "item_id": ITEM,
        "actor_role": "owner",
        "reason": "owner_request",
        "lifecycle": "active",
        "record_kept": True,
        "deleted": False,
        "event": "item.destroyed",
        "holds_sol": False,
        "writes_balance": False,
    }
    crafted = _destroy(actor_role="node_operator", reason="crafting", lifecycle="active")
    assert crafted["record_kept"] is True
    assert crafted["deleted"] is False
    assert crafted["event"] == "item.destroyed"
    burned = _destroy(actor_role="registry", reason="bridge_burn", lifecycle="wrapped_external")
    assert burned["reason"] == "bridge_burn"
    assert burned["deleted"] is False
    assert burned["holds_sol"] is False
    voided = _destroy(
        actor_role="node_operator",
        reason="quarantine_void",
        lifecycle="quarantined",
    )
    assert voided["lifecycle"] == "quarantined"
    assert voided["record_kept"] is True
    assert voided["event"] == "item.destroyed"
    assert voided["writes_balance"] is False


def test_destroy_refusals() -> None:
    _refuses(_destroy, "destroy_denied", actor_role="node_operator")
    _refuses(_destroy, "destroy_denied", actor_role="registry")
    _refuses(_destroy, "destroy_denied", actor_role="guest", reason="crafting")
    _refuses(_destroy, "destroy_denied", actor_role="", reason="bridge_burn")
    _refuses(_destroy, "destroy_denied", actor_role=None, reason="crafting")
    _refuses(
        _destroy,
        "destroy_denied",
        actor_role="owner",
        reason="quarantine_void",
        lifecycle="quarantined",
    )
    _refuses(
        _destroy,
        "destroy_denied",
        actor_role="node_operator",
        reason="quarantine_void",
        lifecycle="suspended",
    )
    _refuses(
        _destroy,
        "destroy_denied",
        actor_role="registry",
        reason="quarantine_void",
        lifecycle="active",
    )
    _refuses(_destroy, "bad_reason", reason="timeout")
    _refuses(_destroy, "bad_reason", reason="")
    _refuses(_destroy, "bad_reason", reason=None)
    _refuses(_destroy, "id_missing", item_id="")


def test_calls_are_keyword_only() -> None:
    try:
        gov.check_item_suspend(ITEM, "owner", "inspect")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("suspend")
    try:
        gov.check_item_quarantine(ITEM, "node_operator", "contraband", "auth-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("quarantine")
    try:
        gov.check_item_clear(ITEM, "suspended", "active", "owner", "owner", False)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("clear")
    try:
        gov.check_item_destroy(ITEM, "owner", "owner_request", "active")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("destroy")


def test_module_writes_nothing() -> None:
    source = (NODE / "src" / "sprawl_item_governance.py").read_text(encoding="utf-8")
    assert "open(" not in source
    assert "sqlite" not in source
    assert "INSERT" not in source
    assert "import sprawl_" not in source
