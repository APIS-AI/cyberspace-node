"""Tests for runtime constraint observation. Stores nothing.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md sections 5 and 6.
Section 5 defers websocket streaming, heartbeat disconnect detection, ping/pong,
cross-node stream relays, full direct-message end-to-end crypto, room-level
ACLs, and interpreted physics. Section 6 keeps the runtime standalone,
SQLite-backed in v1, headless-capable, and independent from KLAW. App-specific
logic is pushed to a client, plugin, or forge. Presence publication gates
initial room-state delivery. Witness convergence does not block that delivery.
A presence hash mismatch past the grace window stops consumption. The check
does not start a runtime, does not store anything, opens no file, socket,
database, or clock, calls no Solana, and returns no balance.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_constraint import ObservationError, check_runtime_constraint


def test_accepted_standalone():
    result = check_runtime_constraint(claim="standalone")
    assert result == {"accepted": True, "claim": "standalone"}


def test_accepted_sqlite():
    result = check_runtime_constraint(claim="sqlite")
    assert result == {"accepted": True, "claim": "sqlite"}


def test_accepted_headless():
    result = check_runtime_constraint(claim="headless")
    assert result == {"accepted": True, "claim": "headless"}


def test_accepted_independent_of_klaw():
    result = check_runtime_constraint(claim="independent_of_klaw")
    assert result == {"accepted": True, "claim": "independent_of_klaw"}


def test_accepted_presence_gates_delivery():
    result = check_runtime_constraint(claim="presence_gates_delivery")
    assert result == {"accepted": True, "claim": "presence_gates_delivery"}


def test_accepted_witness_does_not_block():
    result = check_runtime_constraint(claim="witness_does_not_block")
    assert result == {"accepted": True, "claim": "witness_does_not_block"}


def test_accepted_mismatch_stops():
    result = check_runtime_constraint(claim="mismatch_stops")
    assert result == {"accepted": True, "claim": "mismatch_stops"}


def test_deferred_websocket():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="websocket")
    assert caught.value.code == "deferred"


def test_deferred_heartbeat_disconnect():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="heartbeat_disconnect")
    assert caught.value.code == "deferred"


def test_deferred_ping_pong():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="ping_pong")
    assert caught.value.code == "deferred"


def test_deferred_cross_node_relay():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="cross_node_relay")
    assert caught.value.code == "deferred"


def test_deferred_full_dm_e2e():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="full_dm_e2e")
    assert caught.value.code == "deferred"


def test_deferred_room_acl():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="room_acl")
    assert caught.value.code == "deferred"


def test_deferred_interpreted_physics():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="interpreted_physics")
    assert caught.value.code == "deferred"


def test_refusal_witness_blocks_delivery():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="witness_blocks_delivery")
    assert caught.value.code == "witness_not_gate"


def test_refusal_mismatch_ignored():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="mismatch_ignored")
    assert caught.value.code == "mismatch_consumed"


def test_refusal_app_logic():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="app_logic")
    assert caught.value.code == "push_to_plugin"


def test_refusal_klaw_required():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="klaw_required")
    assert caught.value.code == "not_independent"


def test_claim_unknown_quorum_validated():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="quorum_validated")
    assert caught.value.code == "claim_unknown"


def test_claim_missing_empty():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim="")
    assert caught.value.code == "claim_missing"


def test_claim_missing_none():
    with pytest.raises(ObservationError) as caught:
        check_runtime_constraint(claim=None)
    assert caught.value.code == "claim_missing"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_runtime_constraint("standalone")
