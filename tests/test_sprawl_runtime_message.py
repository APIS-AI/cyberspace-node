"""Tests for runtime message observation. Stores nothing.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Message Routing:
public room messages are persisted. DM events are persisted as metadata only.
readable DM bodies are not persisted by default. all participant-authored
messages require valid auth.

Plugin channels and cross-node streams are not this function. The check does
not store a message, opens no file, socket, database, or clock, calls no
Solana, and returns no balance.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_message import ObservationError, check_runtime_message


def test_room_body_stored_auth_valid():
    result = check_runtime_message(
        kind="room",
        stores_readable_body=True,
        auth_valid=True,
    )
    assert result["accepted"] is True
    assert result["kind"] == "room"
    assert result["body_stored"] is True


def test_direct_body_not_stored_auth_valid():
    result = check_runtime_message(
        kind="direct",
        stores_readable_body=False,
        auth_valid=True,
    )
    assert result["accepted"] is True
    assert result["kind"] == "direct"
    assert result["body_stored"] is False


def test_room_body_not_stored():
    with pytest.raises(ObservationError) as caught:
        check_runtime_message(
            kind="room",
            stores_readable_body=False,
            auth_valid=True,
        )
    assert caught.value.code == "room_not_persisted"


def test_direct_body_stored():
    with pytest.raises(ObservationError) as caught:
        check_runtime_message(
            kind="direct",
            stores_readable_body=True,
            auth_valid=True,
        )
    assert caught.value.code == "body_persisted"


def test_auth_required_both_kinds():
    for kind in ("room", "direct"):
        with pytest.raises(ObservationError) as caught:
            check_runtime_message(
                kind=kind,
                stores_readable_body=True,
                auth_valid=False,
            )
        assert caught.value.code == "auth_required"


def test_kind_unknown_plugin_and_cross_node_stream():
    for kind in ("plugin", "cross_node_stream"):
        with pytest.raises(ObservationError) as caught:
            check_runtime_message(
                kind=kind,
                stores_readable_body=False,
                auth_valid=True,
            )
        assert caught.value.code == "kind_unknown"


def test_kind_missing_empty_and_none():
    for kind in ("", None):
        with pytest.raises(ObservationError) as caught:
            check_runtime_message(
                kind=kind,
                stores_readable_body=True,
                auth_valid=True,
            )
        assert caught.value.code == "kind_missing"


def test_dishonest_claim_body_and_auth():
    with pytest.raises(ObservationError) as caught:
        check_runtime_message(
            kind="room",
            stores_readable_body=1,
            auth_valid=True,
        )
    assert caught.value.code == "dishonest_claim"
    with pytest.raises(ObservationError) as caught:
        check_runtime_message(
            kind="room",
            stores_readable_body=True,
            auth_valid="yes",
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_runtime_message("room", True, True)
