"""Observe one light-client action row and the shape of action.execute.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md sections 14, 14.2, and 14.3.
One row names the permission, the scope, whether the action is delegable,
the fields, and the errors for that scope. Publishing the row does not
grant the action. status.set and status.read are on the client and are
not in this table. The shape reads action_id and params. A target object
or an arguments object is not read. A denied name is request_rejected.
An undeclared field or a value of the wrong type is schema_rejected.
This check does not run the action, does not join, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SESSION_ERRORS = (
    "schema_rejected",
    "request_rejected",
    "permission_denied",
    "scope_mismatch",
    "identity_mismatch",
)
_NETWORK_ERRORS = (
    "schema_rejected",
    "request_rejected",
    "permission_denied",
    "network_scope_denied",
    "url_rejected",
    "credential_rejected",
)
_FILE_ERRORS = (
    "schema_rejected",
    "request_rejected",
    "permission_denied",
    "file_scope_denied",
    "root_not_granted",
    "path_rejected",
    "access_denied",
)

_DENIED = frozenset({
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
})

_PLUGIN_FIELDS = frozenset({
    "plugin_id",
    "target_plugin_id",
    "grantor_plugin_id",
    "delegate_plugin_id",
})

_IDENTITY_FIELDS = frozenset({"identity_id", "sender_identity_id"})
_PARTICIPANT_FIELDS = frozenset({"participant_id", "sender_participant_id"})

# name, accepted types. A bool is only a boolean. An integer field refuses it.
_ROWS = {
    "room.allow_join": (
        "room.join_request_decide",
        "session",
        True,
        _SESSION_ERRORS,
        (("room_id", ("string",)), ("join_request_id", ("string",)), ("reason", ("string",))),
    ),
    "room.deny_join": (
        "room.join_request_decide",
        "session",
        True,
        _SESSION_ERRORS,
        (("room_id", ("string",)), ("join_request_id", ("string",)), ("reason", ("string",))),
    ),
    "user.datastream.request": (
        "datastreams.user_to_user",
        "session",
        True,
        _SESSION_ERRORS,
        (
            ("target_identity_id", ("string",)),
            ("relay_mode", ("string",)),
            ("stream_kind", ("string",)),
            ("idempotency_key", ("string",)),
            ("request_ttl_seconds", ("integer",)),
            ("metadata", ("object",)),
        ),
    ),
    "user.datastream.list": (
        "datastreams.user_to_user",
        "session",
        True,
        _SESSION_ERRORS,
        (("peer_identity_id", ("string",)), ("status", ("string",))),
    ),
    "user.datastream.revoke": (
        "datastreams.user_to_user",
        "session",
        True,
        _SESSION_ERRORS,
        (("stream_id", ("string",)),),
    ),
    "global.message.send": (
        "datastreams.user_to_user",
        "session",
        True,
        _SESSION_ERRORS,
        (
            ("stream_id", ("string",)),
            ("body_encrypted", ("string",)),
            ("idempotency_key", ("string",)),
            ("metadata", ("object",)),
        ),
    ),
    "global.message.list": (
        "datastreams.user_to_user",
        "session",
        True,
        _SESSION_ERRORS,
        (
            ("peer_identity_id", ("string",)),
            ("mark_consumed", ("boolean",)),
            ("limit", ("integer",)),
            ("unconsumed_only", ("boolean",)),
        ),
    ),
    "network.fetch": (
        "network.external",
        "owner_network",
        False,
        _NETWORK_ERRORS,
        (
            ("url", ("string",)),
            ("method", ("string",)),
            ("headers", ("object",)),
            ("body", ("string", "bytes")),
            ("credential_id", ("string",)),
        ),
    ),
    "files.read": (
        "files.external",
        "owner_files",
        False,
        _FILE_ERRORS,
        (("root", ("string",)), ("path", ("string",))),
    ),
    "files.write": (
        "files.external",
        "owner_files",
        False,
        _FILE_ERRORS,
        (("root", ("string",)), ("path", ("string",)), ("body", ("string", "bytes"))),
    ),
    "files.list": (
        "files.external",
        "owner_files",
        False,
        _FILE_ERRORS,
        (("root", ("string",)), ("path", ("string",))),
    ),
    "artifacts.list": (
        "datapipes.artifacts.read",
        "session",
        False,
        _SESSION_ERRORS,
        (("parcel_id", ("string",)),),
    ),
    "sound.publish": (
        "sound.publish",
        "session",
        False,
        _SESSION_ERRORS,
        (
            ("source", ("string",)),
            ("mode", ("string",)),
            ("x", ("integer", "float")),
            ("y", ("integer", "float")),
            ("z", ("integer", "float")),
        ),
    ),
}


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _row(action_id: object) -> tuple:
    if type(action_id) is not str or action_id not in _ROWS:
        raise ObservationError("not_listed")
    return _ROWS[action_id]


def _fits(value: object, names: tuple[str, ...]) -> None:
    if value is None:
        return
    if type(value) is bool:
        if "boolean" in names:
            return
        raise ObservationError("schema_rejected")
    if type(value) is str and "string" in names:
        return
    if type(value) is int and "integer" in names:
        return
    if type(value) is float and "float" in names:
        return
    if type(value) is dict and "object" in names:
        return
    if type(value) in (bytes, bytearray) and "bytes" in names:
        return
    raise ObservationError("schema_rejected")


def _session_text(value: object) -> str:
    if type(value) is not str:
        raise ObservationError("schema_rejected")
    return value.strip()


def check_plugin_action_table(
    *,
    action_id: str,
    executes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one published action row. The action is not run."""
    permission, scope, delegable, errors, fields = _row(action_id)
    _refuse(executes, "executes", "does_not_execute")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_action_table",
        "readable": True,
        "stored": False,
        "executed": False,
        "joins": False,
        "action_id": action_id,
        "permission_id": permission,
        "scope": scope,
        "delegable": delegable,
        "fields": fields,
        "errors": errors,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def check_plugin_action_shape(
    *,
    action_id: str,
    params: object,
    session_plugin_id: str,
    session_identity_id: str = "",
    session_participant_id: str = "",
    session_profile_id: str = "",
    reads_target: bool = False,
    reads_arguments: bool = False,
    executes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read the shape of one action.execute. The params are not kept."""
    permission, scope, delegable, _errors, fields = _row(action_id)
    if type(session_plugin_id) is not str or session_plugin_id == "":
        raise ObservationError("plugin_id_missing")
    for label, bound in (
        ("session_identity_id", session_identity_id),
        ("session_participant_id", session_participant_id),
        ("session_profile_id", session_profile_id),
    ):
        if type(bound) is not str:
            raise ObservationError(label)
    if type(params) is not dict:
        raise ObservationError("schema_rejected")
    declared = {name: kinds for name, kinds in fields}
    for key, value in params.items():
        if type(key) is not str:
            raise ObservationError("schema_rejected")
        if key in _DENIED:
            raise ObservationError("request_rejected")
        if key in declared:
            _fits(value, declared[key])
            continue
        if key in _PLUGIN_FIELDS or key in _IDENTITY_FIELDS or key in _PARTICIPANT_FIELDS or key == "profile_id":
            if value is None:
                continue
            supplied = _session_text(value)
            if supplied == "":
                continue
            if key in _PLUGIN_FIELDS and supplied != session_plugin_id:
                raise ObservationError("plugin_id_mismatch")
            if key in _IDENTITY_FIELDS and supplied != session_identity_id:
                raise ObservationError("identity_mismatch")
            if key in _PARTICIPANT_FIELDS and supplied != session_participant_id:
                raise ObservationError("identity_mismatch")
            if key == "profile_id" and supplied != session_profile_id:
                raise ObservationError("identity_mismatch")
            continue
        raise ObservationError("schema_rejected")
    _refuse(reads_target, "reads_target", "reads_target")
    _refuse(reads_arguments, "reads_arguments", "reads_arguments")
    _refuse(executes, "executes", "does_not_execute")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_action_shape",
        "readable": True,
        "stored": False,
        "executed": False,
        "joins": False,
        "reads_target": False,
        "reads_arguments": False,
        "action_id": action_id,
        "permission_id": permission,
        "scope": scope,
        "delegable": delegable,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
