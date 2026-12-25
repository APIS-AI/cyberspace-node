"""A delegated call is a claim. This check does not run it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_delegation import ObservationError, check_plugin_delegation


_DELEGABLE = (
    "room.allow_join",
    "room.deny_join",
    "user.datastream.request",
    "user.datastream.list",
    "user.datastream.revoke",
    "global.message.send",
    "global.message.list",
)


@pytest.mark.parametrize("op", ("plugin.call", "host.delegate", "plugin.dispatch"))
@pytest.mark.parametrize("action_id", _DELEGABLE)
def test_the_three_call_names_are_the_same_call(op, action_id):
    observed = check_plugin_delegation(
        op=op,
        grantee_plugin_id="asker",
        grantor_plugin_id="owner-plugin",
        action_id=action_id,
    )
    assert observed["op"] == op
    assert observed["action_id"] == action_id
    assert observed["recorded"] is False
    assert observed["ran"] is False
    assert observed["gains_permission"] is False
    assert observed["provenance"] == "owner"
    assert observed["holds_sol"] is False


@pytest.mark.parametrize("op", ("plugin.delegate", "delegation.grant", "host.grant_delegation"))
def test_a_plugin_cannot_grant(op):
    with pytest.raises(ObservationError) as caught:
        check_plugin_delegation(
            op=op,
            grantee_plugin_id="asker",
            grantor_plugin_id="owner-plugin",
            action_id="room.allow_join",
        )
    assert caught.value.code == "cannot_grant"


@pytest.mark.parametrize("action_id", ("network.fetch", "files.read", "files.write", "files.list", "artifacts.list", "sound.publish", "status.set"))
def test_a_non_delegable_action_is_unsupported(action_id):
    with pytest.raises(ObservationError) as caught:
        check_plugin_delegation(
            op="plugin.call",
            grantee_plugin_id="asker",
            grantor_plugin_id="owner-plugin",
            action_id=action_id,
        )
    assert caught.value.code == "unsupported_action"


def test_the_same_plugin_cannot_delegate_to_itself():
    with pytest.raises(ObservationError) as caught:
        check_plugin_delegation(
            op="plugin.call",
            grantee_plugin_id="asker",
            grantor_plugin_id="asker",
            action_id="room.allow_join",
        )
    assert caught.value.code == "delegation_denied"


def test_a_call_the_owner_did_not_name_is_denied():
    with pytest.raises(ObservationError) as caught:
        check_plugin_delegation(
            op="plugin.call",
            grantee_plugin_id="asker",
            grantor_plugin_id="owner-plugin",
            action_id="room.allow_join",
            owner_named=False,
        )
    assert caught.value.code == "delegation_denied"


def test_provenance_is_the_owner():
    with pytest.raises(ObservationError) as caught:
        check_plugin_delegation(
            op="plugin.call",
            grantee_plugin_id="asker",
            grantor_plugin_id="owner-plugin",
            action_id="room.allow_join",
            provenance="plugin",
        )
    assert caught.value.code == "delegation_provenance_required"


@pytest.mark.parametrize(
    "flag,code",
    (
        ("gains_permission", "gains_permission"),
        ("grants", "cannot_grant"),
        ("widens", "cannot_widen"),
        ("runs", "does_not_run"),
        ("records", "does_not_record"),
    ),
)
def test_the_grantee_does_not_gain_or_run(flag, code):
    with pytest.raises(ObservationError) as caught:
        check_plugin_delegation(
            op="host.delegate",
            grantee_plugin_id="asker",
            grantor_plugin_id="owner-plugin",
            action_id="global.message.send",
            **{flag: True},
        )
    assert caught.value.code == code


def test_an_unknown_op_is_refused():
    with pytest.raises(ObservationError) as caught:
        check_plugin_delegation(
            op="plugin.run",
            grantee_plugin_id="asker",
            grantor_plugin_id="owner-plugin",
            action_id="room.allow_join",
        )
    assert caught.value.code == "bad_op"
