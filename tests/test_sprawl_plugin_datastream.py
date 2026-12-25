"""A datastream action is a claim. This check does not open a stream."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_datastream import ObservationError, check_plugin_datastream


def test_an_auto_request_does_not_need_relay_bypass():
    observed = check_plugin_datastream(
        action_id="user.datastream.request",
        target_identity_id="mina",
        idempotency_key="key-1",
        request_ttl_seconds=60,
        metadata={"note": "hi"},
    )
    assert observed["relay_mode"] == "auto"
    assert observed["relay_bypass"] is False
    assert observed["stream_kind"] == ""
    assert observed["request_ttl_seconds"] == 60
    assert observed["idempotency_key"] == "key-1"
    assert observed["opens"] is False
    assert observed["metadata_read"] is False
    assert observed["delegable"] is True
    assert observed["holds_sol"] is False


@pytest.mark.parametrize("mode", ("direct", "prefer_direct", "force_direct", "bypass_relay"))
def test_a_direct_mode_requires_relay_bypass(mode):
    observed = check_plugin_datastream(
        action_id="user.datastream.request",
        target_identity_id="mina",
        relay_mode=mode.upper(),
        relay_bypass=True,
        stream_kind="global.messaging",
    )
    assert observed["relay_mode"] == mode
    assert observed["relay_bypass"] is True
    assert observed["stream_kind"] == "global.messaging"


def test_a_direct_mode_without_bypass_is_permission_denied():
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(
            action_id="user.datastream.request",
            target_identity_id="mina",
            relay_mode="direct",
        )
    assert caught.value.code == "permission_denied"


@pytest.mark.parametrize("mode", ("relay", "none", "force"))
def test_another_relay_mode_is_scope_mismatch(mode):
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(
            action_id="user.datastream.request",
            target_identity_id="mina",
            relay_mode=mode,
        )
    assert caught.value.code == "scope_mismatch"


def test_another_stream_kind_is_scope_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(
            action_id="user.datastream.request",
            target_identity_id="mina",
            stream_kind="room.chat",
        )
    assert caught.value.code == "scope_mismatch"


def test_a_missing_target_is_required():
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(action_id="user.datastream.request", target_identity_id="  ")
    assert caught.value.code == "target_identity_id_required"


@pytest.mark.parametrize("ttl", (59, 86401, True, 1.5, "60"))
def test_a_ttl_outside_the_window_is_refused(ttl):
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(
            action_id="user.datastream.request",
            target_identity_id="mina",
            request_ttl_seconds=ttl,
        )
    assert caught.value.code == "invalid_request_ttl"


def test_the_ttl_window_includes_both_ends():
    low = check_plugin_datastream(
        action_id="user.datastream.request",
        target_identity_id="mina",
        request_ttl_seconds=60,
    )
    high = check_plugin_datastream(
        action_id="user.datastream.request",
        target_identity_id="mina",
        request_ttl_seconds=86400,
    )
    assert low["request_ttl_seconds"] == 60
    assert high["request_ttl_seconds"] == 86400


@pytest.mark.parametrize("key", ("bad key", "x" * 129, 1))
def test_a_bad_idempotency_key_is_refused(key):
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(
            action_id="user.datastream.request",
            target_identity_id="mina",
            idempotency_key=key,
        )
    assert caught.value.code == "invalid_idempotency_key"


@pytest.mark.parametrize("status", ("", "active", "ACTIVE"))
def test_a_list_accepts_an_empty_or_active_status(status):
    observed = check_plugin_datastream(
        action_id="user.datastream.list",
        peer_identity_id="mina",
        status=status,
    )
    assert observed["status"] == status.lower()
    assert observed["opens"] is False
    assert observed["peer_identity_id"] == "mina"


def test_another_list_status_is_scope_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(action_id="user.datastream.list", status="closed")
    assert caught.value.code == "scope_mismatch"


def test_a_revoke_names_a_stream():
    observed = check_plugin_datastream(action_id="user.datastream.revoke", stream_id="stream-1")
    assert observed["stream_id"] == "stream-1"
    assert observed["opens"] is False


def test_a_revoke_without_a_stream_is_required():
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(action_id="user.datastream.revoke", stream_id="")
    assert caught.value.code == "stream_id_required"


def test_the_check_does_not_open_a_stream():
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(
            action_id="user.datastream.request",
            target_identity_id="mina",
            opens=True,
        )
    assert caught.value.code == "does_not_open"


def test_a_message_action_is_not_a_datastream():
    with pytest.raises(ObservationError) as caught:
        check_plugin_datastream(action_id="global.message.send")
    assert caught.value.code == "not_listed"
