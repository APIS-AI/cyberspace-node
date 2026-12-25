from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_portal_entry_fee as entry_fee
import sprawl_seen_fee as seen


WALLET = "T7XmrYDL3CAqjNjesM1SmM8bhPTPvWswFA8HfzFEgwS"
PRICE = 25_000
SIG_LOW = (
    "5NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwR"
)
SIG_LISTED = (
    "4NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwQ"
)
SIG_OK = (
    "5NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwS"
)


def _runtime_helpers():
    path = Path(__file__).with_name("test_sprawl_node_runtime.py")
    spec = importlib.util.spec_from_file_location("runtime_portal_helpers", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _remember(runtime, **kwargs: object) -> dict[str, object]:
    with runtime._connect(runtime.paths.runtime_db) as conn:
        return seen.remember(conn, **kwargs)


def _membership(runtime, room_id: str, participant_id: str) -> str:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT membership_state
            FROM room_participants
            WHERE room_id = ? AND participant_id = ?
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (room_id, participant_id),
        ).fetchone()
    assert row is not None
    return str(row["membership_state"])


def _stored(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "kind": "portal",
        "signature": SIG_OK,
        "recipient_wallet": WALLET,
        "principal": PRICE,
        "writes_balance": False,
    }
    payload.update(overrides)
    return payload


def _parts(mode: str = "flat_fee", **terms: object) -> list[dict[str, object]]:
    fee_terms = {"recipient_wallet": WALLET, "principal": PRICE}
    fee_terms.update(terms)
    return [
        {"fee_mode": mode, "fee_terms": fee_terms},
        {"fee_mode": mode, "fee_terms": dict(fee_terms)},
    ]


def test_a_free_portal_needs_no_signature() -> None:
    accepted = entry_fee.check_portal_entry_fee(
        parts=[{"fee_mode": "none", "fee_terms": {}}, {"fee_mode": "none", "fee_terms": {}}],
        stored=None,
    )
    assert accepted["required"] is False
    assert accepted["signature_seen"] is False
    assert accepted["writes_balance"] is False
    assert accepted["holds_sol"] is False


def test_a_flat_fee_without_a_stored_signature_is_not_an_entry() -> None:
    try:
        entry_fee.check_portal_entry_fee(parts=_parts(), stored=None)
    except entry_fee.PortalEntryFeeError as exc:
        assert exc.code == "signature_not_seen"
    else:
        raise AssertionError("signature_not_seen")
    try:
        entry_fee.check_portal_entry_fee(parts=_parts(), stored=True, fee_signature=True)
    except entry_fee.PortalEntryFeeError as exc:
        assert exc.code == "boolean_not_sighting"
    else:
        raise AssertionError("boolean_not_sighting")
    try:
        entry_fee.check_portal_entry_fee(
            parts=_parts(),
            stored=_stored(kind="listed_item"),
            fee_signature=SIG_OK,
        )
    except entry_fee.PortalEntryFeeError as exc:
        assert exc.code == "signature_not_seen"
    else:
        raise AssertionError("signature_not_seen")


def test_a_matching_portal_signature_is_the_entry() -> None:
    accepted = entry_fee.check_portal_entry_fee(
        parts=_parts(),
        stored=_stored(),
        fee_signature=SIG_OK,
    )
    assert accepted["required"] is True
    assert accepted["fee_mode"] == "flat_fee"
    assert accepted["recipient_wallet"] == WALLET
    assert accepted["principal"] == PRICE
    assert accepted["signature_seen"] is True
    assert accepted["writes_balance"] is False
    assert "balance" not in accepted


def test_a_different_principal_or_two_fees_do_not_count() -> None:
    try:
        entry_fee.check_portal_entry_fee(
            parts=_parts(),
            stored=_stored(principal=1),
            fee_signature=SIG_OK,
        )
    except entry_fee.PortalEntryFeeError as exc:
        assert exc.code == "principal_mismatch"
    else:
        raise AssertionError("principal_mismatch")
    try:
        entry_fee.check_portal_entry_fee(
            parts=[
                {"fee_mode": "flat_fee", "fee_terms": {"recipient_wallet": WALLET, "principal": PRICE}},
                {
                    "fee_mode": "flat_fee",
                    "fee_terms": {"recipient_wallet": WALLET, "principal": PRICE + 1},
                },
            ],
            stored=_stored(),
            fee_signature=SIG_OK,
        )
    except entry_fee.PortalEntryFeeError as exc:
        assert exc.code == "portal_fee_ambiguous"
    else:
        raise AssertionError("portal_fee_ambiguous")
    try:
        entry_fee.check_portal_entry_fee(
            parts=_parts(balance=1),
            stored=_stored(),
            fee_signature=SIG_OK,
        )
    except entry_fee.PortalEntryFeeError as exc:
        assert exc.code == "server_balance"
    else:
        raise AssertionError("server_balance")


def test_a_paid_portal_entry_requires_a_stored_signature(tmp_path) -> None:
    helpers = _runtime_helpers()
    helpers._load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = helpers._load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(helpers._write_config(tmp_path))
    owner_id, _group_id = helpers._create_governed_group(runtime)
    traveler_id = runtime.ensure_identity(display_name="Traveler")
    room_a = helpers._create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=helpers._login(runtime, owner_id, "owner-room-fee-a"),
        title="Source Room",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=10,
        max_y=10,
        max_z=3,
    )
    room_b = helpers._create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=helpers._login(runtime, owner_id, "owner-room-fee-b"),
        title="Destination Room",
        min_x=10,
        min_y=0,
        min_z=0,
        max_x=20,
        max_y=10,
        max_z=3,
    )
    runtime.join_room(
        room_id=room_a,
        participant_id="traveler-1",
        identity_id=traveler_id,
        role_label="member",
        transport_kind="test",
        auth_proof=helpers._login(runtime, traveler_id, "traveler-join-fee"),
    )
    portal = runtime.create_portal(
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=helpers._login(runtime, owner_id, "owner-portal-fee"),
        shape_type="rectangle",
        access_mode="identity",
        allowed_identity_subjects=[traveler_id],
        fee_mode="flat_fee",
        fee_terms={"recipient_wallet": WALLET, "principal": PRICE},
    )
    runtime.place_portal_part(
        portal_id=portal["source_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=helpers._login(runtime, owner_id, "owner-portal-fee-source"),
        room_id=room_a,
        boundary_name="east",
    )
    runtime.place_portal_part(
        portal_id=portal["destination_portal_id"],
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=helpers._login(runtime, owner_id, "owner-portal-fee-destination"),
        room_id=room_b,
        boundary_name="west",
    )

    def enter(signature: str | None = None):
        kwargs: dict[str, object] = {}
        if signature is not None:
            kwargs["fee_signature"] = signature
        return runtime.traverse_portal_part(
            portal_id=portal["source_portal_id"],
            identity_id=traveler_id,
            participant_id="traveler-1",
            auth_proof=helpers._login(runtime, traveler_id, "traveler-1"),
            **kwargs,
        )

    with pytest.raises(runtime_mod.RoomStateError, match="signature_not_seen"):
        enter()
    assert _membership(runtime, room_a, "traveler-1") == "connected"

    _remember(
        runtime,
        signature=SIG_LOW,
        recipient_wallet=WALLET,
        principal=1,
        kind="portal",
    )
    with pytest.raises(runtime_mod.RoomStateError, match="principal_mismatch"):
        enter(SIG_LOW)
    assert _membership(runtime, room_a, "traveler-1") == "connected"

    _remember(
        runtime,
        signature=SIG_LISTED,
        recipient_wallet=WALLET,
        principal=PRICE,
        kind="listed_item",
    )
    with pytest.raises(runtime_mod.RoomStateError, match="signature_not_seen"):
        enter(SIG_LISTED)
    assert _membership(runtime, room_a, "traveler-1") == "connected"

    _remember(
        runtime,
        signature=SIG_OK,
        recipient_wallet=WALLET,
        principal=PRICE,
        kind="portal",
    )
    moved = enter(SIG_OK)
    assert moved["destination_room_id"] == room_b
    assert _membership(runtime, room_a, "traveler-1") == "left"
    assert _membership(runtime, room_b, "traveler-1") == "connected"
    event = runtime.list_portal_traversal_events(portal["portal_pair_id"])[-1]
    assert event["outcome"] == "success"
    assert event["fee_mode"] == "flat_fee"
    assert event["fee_amount"] == str(PRICE)
    assert SIG_OK not in str(event)
