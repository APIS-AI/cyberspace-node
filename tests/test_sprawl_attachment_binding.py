from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_attachment_binding as binding


def _observe(**overrides: object) -> dict[str, object]:
    payload = {
        "attachment_id": "attachment-1",
        "binding_class": "owner_detachable",
        "transfer_behavior": "bound_to_item",
        "lock_authority": "owner_imposed",
        "terms_accepted": True,
        "custody_active": False,
        "action": "observe",
        "execute_before": True,
        "holds_sol": False,
        "writes_balance": False,
    }
    payload.update(overrides)
    return binding.check_binding(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _observe(**overrides)
    except binding.AttachmentBindingError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _closed(result: dict[str, object]) -> None:
    assert result["kind"] == "binding"
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["owner_changed"] is False
    assert result["item_deleted"] is False


def test_observe_keeps_execution_even_when_permanent() -> None:
    seen = _observe(binding_class="permanent", execute_before=True)
    _closed(seen)
    assert seen["action"] == "observe"
    assert seen["consumed"] is False
    assert seen["attachment_remains"] is True
    assert seen["rights_move"] is False
    assert seen["execute_after"] is True
    assert seen["readable"] is True
    quiet = _observe(
        binding_class="custody_locked",
        custody_active=True,
        execute_before=False,
        lock_authority="protocol_imposed",
        terms_accepted=False,
    )
    assert quiet["execute_after"] is False
    assert quiet["consumed"] is False
    assert quiet["attachment_remains"] is True
    assert quiet["rights_move"] is False
    assert quiet["item_deleted"] is False


def test_permanent_detach_refused() -> None:
    _refuses("permanent", action="detach", binding_class="permanent")


def test_custody_lock_blocks_only_while_active() -> None:
    _refuses(
        "custody_block",
        action="detach",
        binding_class="custody_locked",
        custody_active=True,
        lock_authority="custody_imposed",
    )
    released = _observe(
        action="detach",
        binding_class="custody_locked",
        custody_active=False,
        lock_authority="custody_imposed",
        execute_before=True,
    )
    _closed(released)
    assert released["consumed"] is False
    assert released["attachment_remains"] is False
    assert released["item_deleted"] is False
    assert released["execute_after"] is False
    assert released["rights_move"] is False
    assert released["readable"] is True


def test_consumed_detach_keeps_history() -> None:
    consumed = _observe(
        action="detach",
        binding_class="consumed_on_detach",
        execute_before=True,
    )
    _closed(consumed)
    assert consumed["consumed"] is True
    assert consumed["attachment_remains"] is True
    assert consumed["item_deleted"] is False
    assert consumed["readable"] is True
    assert consumed["execute_after"] is False
    assert consumed["rights_move"] is False
    assert consumed["stored"] is False


def test_other_detach_leaves_the_good_addressable() -> None:
    for klass in (
        "owner_detachable",
        "creator_only_detachable",
        "freely_detachable",
        "license_gated_detachable",
    ):
        detached = _observe(
            action="detach",
            binding_class=klass,
            execute_before=True,
            lock_authority="creator_imposed",
            terms_accepted=True,
        )
        _closed(detached)
        assert detached["consumed"] is False
        assert detached["attachment_remains"] is False
        assert detached["item_deleted"] is False
        assert detached["execute_after"] is False
        assert detached["rights_move"] is False
        assert detached["readable"] is True


def test_bound_to_item_transfer_moves_rights() -> None:
    moved = _observe(
        action="transfer",
        transfer_behavior="bound_to_item",
        execute_before=True,
        binding_class="permanent",
    )
    _closed(moved)
    assert moved["rights_move"] is True
    assert moved["attachment_remains"] is True
    assert moved["execute_after"] is True
    assert moved["consumed"] is False
    stayed = _observe(
        action="transfer",
        transfer_behavior="bound_to_item",
        execute_before=False,
    )
    assert stayed["execute_after"] is False
    assert stayed["rights_move"] is True
    assert stayed["attachment_remains"] is True
    assert stayed["consumed"] is False


def test_transfer_keeps_relationship_and_drops_execution() -> None:
    for behavior in ("bound_to_owner", "non_transferable", "requires_relicense"):
        sold = _observe(
            action="transfer",
            transfer_behavior=behavior,
            execute_before=True,
            binding_class="freely_detachable",
        )
        _closed(sold)
        assert sold["rights_move"] is False
        assert sold["attachment_remains"] is True
        assert sold["execute_after"] is False
        assert sold["consumed"] is False
        assert sold["readable"] is True
        assert sold["item_deleted"] is False


def test_refusal_codes() -> None:
    _refuses("id_missing", attachment_id="")
    _refuses("id_missing", attachment_id=None)
    _refuses("id_missing", attachment_id=7)
    _refuses("bad_binding", binding_class="loose")
    _refuses("bad_binding", binding_class="")
    _refuses("bad_binding", binding_class=None)
    _refuses("bad_transfer", transfer_behavior="free")
    _refuses("bad_transfer", transfer_behavior=None)
    _refuses("bad_lock", lock_authority="admin")
    _refuses("bad_lock", lock_authority=1)
    _refuses(
        "silent_veto",
        lock_authority="creator_imposed",
        terms_accepted=False,
    )
    _refuses(
        "silent_veto",
        lock_authority="creator_imposed",
        terms_accepted="yes",
    )
    _refuses("silent_veto", lock_authority="owner_imposed", terms_accepted=None)
    _refuses("silent_veto", lock_authority="protocol_imposed", terms_accepted=1)
    _refuses("silent_veto", lock_authority="custody_imposed", terms_accepted="no")
    _refuses("custody_block", custody_active="yes")
    _refuses("custody_block", custody_active=None)
    _refuses("custody_block", custody_active=1)
    _refuses("bad_action", action="sell")
    _refuses("bad_action", action="")
    _refuses("bad_action", action=None)
    _refuses("bad_execute", execute_before="yes")
    _refuses("bad_execute", execute_before=1)
    _refuses("bad_execute", execute_before=None)
    _refuses("holds_sol", holds_sol=True)
    _refuses("holds_sol", holds_sol=1)
    _refuses("holds_sol", holds_sol=None)
    _refuses(
        "holds_sol",
        action="detach",
        binding_class="permanent",
        holds_sol=True,
    )
    _refuses("server_balance", writes_balance=True)
    _refuses("server_balance", writes_balance="no")
    _refuses("server_balance", writes_balance=None)
    _refuses(
        "server_balance",
        action="detach",
        binding_class="permanent",
        writes_balance=True,
    )
    _refuses("permanent", action="detach", binding_class="permanent")
    _refuses(
        "custody_block",
        action="detach",
        binding_class="custody_locked",
        custody_active=True,
    )
