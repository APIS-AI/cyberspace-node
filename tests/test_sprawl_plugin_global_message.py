"""A message action is a claim. This check does not send it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_global_message import ObservationError, check_plugin_global_message


def test_a_send_keeps_the_encrypted_body_unread():
    observed = check_plugin_global_message(
        action_id="global.message.send",
        stream_id="stream-1",
        body_encrypted="cipher",
        idempotency_key="abc.def:1",
        metadata={"note": "x"},
    )
    assert observed["body_encrypted"] is True
    assert observed["encrypts"] is False
    assert observed["sends"] is False
    assert observed["idempotency_key"] == "abc.def:1"
    assert observed["metadata_read"] is False
    assert "cipher" not in observed.values()
    assert observed["holds_sol"] is False


@pytest.mark.parametrize("body", ("", "   ", None, 1))
def test_plaintext_or_an_empty_body_is_refused(body):
    with pytest.raises(ObservationError) as caught:
        check_plugin_global_message(
            action_id="global.message.send",
            stream_id="stream-1",
            body_encrypted=body,
        )
    assert caught.value.code == "body_encrypted_required"


def test_a_send_does_not_encrypt():
    with pytest.raises(ObservationError) as caught:
        check_plugin_global_message(
            action_id="global.message.send",
            stream_id="stream-1",
            body_encrypted="cipher",
            encrypts=True,
        )
    assert caught.value.code == "does_not_encrypt"


def test_a_missing_stream_is_required():
    with pytest.raises(ObservationError) as caught:
        check_plugin_global_message(action_id="global.message.send", stream_id="", body_encrypted="cipher")
    assert caught.value.code == "stream_id_required"


def test_a_list_does_not_mark_mail_consumed():
    observed = check_plugin_global_message(
        action_id="global.message.list",
        peer_identity_id="mina",
        limit=1,
        unconsumed_only=False,
    )
    assert observed["mark_consumed"] is False
    assert observed["limit"] == 1
    assert observed["unconsumed_only"] is False
    assert observed["lists"] is False


def test_an_omitted_limit_is_100():
    observed = check_plugin_global_message(action_id="global.message.list")
    assert observed["limit"] == 100
    assert observed["unconsumed_only"] is True
    assert observed["peer_identity_id"] == ""


def test_mark_consumed_true_is_unscoped():
    with pytest.raises(ObservationError) as caught:
        check_plugin_global_message(action_id="global.message.list", mark_consumed=True)
    assert caught.value.code == "mark_consumed_unscoped"


@pytest.mark.parametrize("limit", (0, 101, True, "10"))
def test_a_limit_outside_1_to_100_is_refused(limit):
    with pytest.raises(ObservationError) as caught:
        check_plugin_global_message(action_id="global.message.list", limit=limit)
    assert caught.value.code == "invalid_limit"


@pytest.mark.parametrize("key", ("has space", "y" * 129))
def test_a_bad_send_key_is_refused(key):
    with pytest.raises(ObservationError) as caught:
        check_plugin_global_message(
            action_id="global.message.send",
            stream_id="stream-1",
            body_encrypted="cipher",
            idempotency_key=key,
        )
    assert caught.value.code == "invalid_idempotency_key"


def test_a_blank_key_is_omitted():
    observed = check_plugin_global_message(
        action_id="global.message.send",
        stream_id="stream-1",
        body_encrypted="cipher",
        idempotency_key="   ",
    )
    assert observed["idempotency_key"] == ""


def test_the_check_does_not_send():
    with pytest.raises(ObservationError) as caught:
        check_plugin_global_message(
            action_id="global.message.send",
            stream_id="stream-1",
            body_encrypted="cipher",
            sends=True,
        )
    assert caught.value.code == "does_not_send"
