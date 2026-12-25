"""The action table publishes a row. This check does not run it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_action_table import (
    ObservationError,
    check_plugin_action_shape,
    check_plugin_action_table,
)


_SESSION = (
    "schema_rejected",
    "request_rejected",
    "permission_denied",
    "scope_mismatch",
    "identity_mismatch",
)
_NETWORK = (
    "schema_rejected",
    "request_rejected",
    "permission_denied",
    "network_scope_denied",
    "url_rejected",
    "credential_rejected",
)
_FILES = (
    "schema_rejected",
    "request_rejected",
    "permission_denied",
    "file_scope_denied",
    "root_not_granted",
    "path_rejected",
    "access_denied",
)

_ROWS = (
    ("room.allow_join", "room.join_request_decide", "session", True, _SESSION, ("room_id", "join_request_id", "reason")),
    ("room.deny_join", "room.join_request_decide", "session", True, _SESSION, ("room_id", "join_request_id", "reason")),
    ("user.datastream.request", "datastreams.user_to_user", "session", True, _SESSION, ("target_identity_id", "relay_mode", "stream_kind", "idempotency_key", "request_ttl_seconds", "metadata")),
    ("user.datastream.list", "datastreams.user_to_user", "session", True, _SESSION, ("peer_identity_id", "status")),
    ("user.datastream.revoke", "datastreams.user_to_user", "session", True, _SESSION, ("stream_id",)),
    ("global.message.send", "datastreams.user_to_user", "session", True, _SESSION, ("stream_id", "body_encrypted", "idempotency_key", "metadata")),
    ("global.message.list", "datastreams.user_to_user", "session", True, _SESSION, ("peer_identity_id", "mark_consumed", "limit", "unconsumed_only")),
    ("network.fetch", "network.external", "owner_network", False, _NETWORK, ("url", "method", "headers", "body", "credential_id")),
    ("files.read", "files.external", "owner_files", False, _FILES, ("root", "path")),
    ("files.write", "files.external", "owner_files", False, _FILES, ("root", "path", "body")),
    ("files.list", "files.external", "owner_files", False, _FILES, ("root", "path")),
    ("artifacts.list", "datapipes.artifacts.read", "session", False, _SESSION, ("parcel_id",)),
    ("sound.publish", "sound.publish", "session", False, _SESSION, ("source", "mode", "x", "y", "z")),
)

_DENIED = (
    "secret",
    "authorization",
    "token",
    "password",
    "external_hosts",
    "internal_targets",
    "roots",
    "paths",
    "host_path",
    "access",
    "absolute_path",
)


@pytest.mark.parametrize("action_id,permission,scope,delegable,errors,names", _ROWS)
def test_each_listed_action(action_id, permission, scope, delegable, errors, names):
    observed = check_plugin_action_table(action_id=action_id)
    assert observed["permission_id"] == permission
    assert observed["scope"] == scope
    assert observed["delegable"] is delegable
    assert observed["errors"] == errors
    assert tuple(name for name, _kinds in observed["fields"]) == names
    assert observed["executed"] is False
    assert observed["holds_sol"] is False
    assert observed["writes_balance"] is False
    assert observed["routes_sol"] is False


def test_sound_meters_accept_an_integer_or_a_float():
    observed = check_plugin_action_table(action_id="sound.publish")
    kinds = {name: types for name, types in observed["fields"]}
    assert kinds["x"] == ("integer", "float")
    assert kinds["y"] == ("integer", "float")
    assert kinds["z"] == ("integer", "float")


@pytest.mark.parametrize("action_id", ("status.set", "status.read", "room.policy_rule", "", "room.allow_join ", None, 1))
def test_a_client_status_action_is_not_in_the_table(action_id):
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_table(action_id=action_id)
    assert caught.value.code == "not_listed"


@pytest.mark.parametrize(
    "flag,code",
    (
        ("executes", "does_not_execute"),
        ("joins", "does_not_join"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_row_does_not_run(flag, code):
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_table(action_id="room.allow_join", **{flag: True})
    assert caught.value.code == code


def test_a_declared_shape_is_not_kept():
    observed = check_plugin_action_shape(
        action_id="room.deny_join",
        params={"room_id": "room-1", "join_request_id": None, "reason": "no"},
        session_plugin_id="bouncer",
    )
    assert observed == {
        "kind": "plugin_action_shape",
        "readable": True,
        "stored": False,
        "executed": False,
        "joins": False,
        "reads_target": False,
        "reads_arguments": False,
        "action_id": "room.deny_join",
        "permission_id": "room.join_request_decide",
        "scope": "session",
        "delegable": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "params" not in observed


def test_an_undeclared_field_is_schema_rejected():
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_shape(
            action_id="files.read",
            params={"root": "notes", "path": "a.txt", "body": "no"},
            session_plugin_id="reader",
        )
    assert caught.value.code == "schema_rejected"


@pytest.mark.parametrize("name", _DENIED)
def test_a_denied_name_is_request_rejected(name):
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_shape(
            action_id="network.fetch",
            params={"url": "https://example.com", name: "x"},
            session_plugin_id="dialer",
        )
    assert caught.value.code == "request_rejected"


def test_a_bool_is_not_an_integer():
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_shape(
            action_id="global.message.list",
            params={"limit": True},
            session_plugin_id="mail",
        )
    assert caught.value.code == "schema_rejected"


def test_a_sound_bool_is_not_a_meter():
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_shape(
            action_id="sound.publish",
            params={"source": "voice", "x": True, "y": 1, "z": 1},
            session_plugin_id="hear",
        )
    assert caught.value.code == "schema_rejected"


def test_a_float_meter_is_accepted():
    observed = check_plugin_action_shape(
        action_id="sound.publish",
        params={"x": 1.5, "y": 2, "z": 3.0},
        session_plugin_id="hear",
    )
    assert observed["executed"] is False


def test_bytes_are_a_body():
    observed = check_plugin_action_shape(
        action_id="files.write",
        params={"root": "notes", "path": "a.txt", "body": b"hi"},
        session_plugin_id="writer",
    )
    assert observed["delegable"] is False


def test_a_different_plugin_id_is_a_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_shape(
            action_id="room.allow_join",
            params={"plugin_id": "other"},
            session_plugin_id="bouncer",
        )
    assert caught.value.code == "plugin_id_mismatch"


def test_the_session_plugin_matches():
    observed = check_plugin_action_shape(
        action_id="room.allow_join",
        params={"plugin_id": "bouncer", "target_plugin_id": "bouncer"},
        session_plugin_id="bouncer",
    )
    assert observed["action_id"] == "room.allow_join"


def test_a_different_identity_is_a_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_shape(
            action_id="room.allow_join",
            params={"identity_id": "mina"},
            session_plugin_id="bouncer",
            session_identity_id="kip",
        )
    assert caught.value.code == "identity_mismatch"


def test_a_matching_identity_is_accepted():
    observed = check_plugin_action_shape(
        action_id="room.allow_join",
        params={"identity_id": "kip", "participant_id": "p1", "profile_id": "main"},
        session_plugin_id="bouncer",
        session_identity_id="kip",
        session_participant_id="p1",
        session_profile_id="main",
    )
    assert observed["stored"] is False


def test_params_must_be_an_object():
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_shape(
            action_id="artifacts.list",
            params=["parcel"],
            session_plugin_id="render",
        )
    assert caught.value.code == "schema_rejected"


@pytest.mark.parametrize("flag,code", (("reads_target", "reads_target"), ("reads_arguments", "reads_arguments"), ("executes", "does_not_execute")))
def test_the_shape_does_not_read_a_target_or_run(flag, code):
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_shape(
            action_id="artifacts.list",
            params={},
            session_plugin_id="render",
            **{flag: True},
        )
    assert caught.value.code == code


def test_a_missing_session_plugin_is_refused():
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_shape(action_id="artifacts.list", params={}, session_plugin_id="")
    assert caught.value.code == "plugin_id_missing"
