"""Observe one named signal from the V1 design catalog.

protocol/specs/SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md sections 3.1 through 3.6,
4 through 7, 8, and 9. Section 3.7 names the fidelity. A pull of that
maximum stays in node/sprawl_stream_pull.py.

One row is the scope, the privacy tier, the permission baseline, the
fidelity, and the minimum fields. A lifecycle name is not subscription
gated. resident.wake is not in this catalog. Commerce, artifacts, relay,
federation, collision, ghost, and marketplace are not cataloged, and
commerce is not a balance. ghost is not a fidelity.

This check does not subscribe, does not return the payload, and keeps
no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_GAP_DOMAINS = frozenset(
    {
        "commerce",
        "artifact",
        "artifacts",
        "relay",
        "federation",
        "collision",
        "proximity",
        "ghost",
        "marketplace",
        "store",
    }
)


def _row(
    *,
    scopes: frozenset[str],
    privacy: str,
    permission: str,
    gated: bool,
    fidelity: str,
    fields: tuple[tuple[str, str], ...],
    optional: frozenset[str] = frozenset(),
    room_policy: bool = False,
    body: bool = False,
) -> dict[str, object]:
    return {
        "scopes": scopes,
        "privacy": privacy,
        "permission": permission,
        "gated": gated,
        "fidelity": fidelity,
        "fields": fields,
        "optional": optional,
        "room_policy": room_policy,
        "body": body,
    }


_TEXT = "text"
_NUMBER = "number"
_MILLIS = "millis"
_SCALAR = "scalar"
_SEQUENCE = "sequence"

_CATALOG = {
    "room.on_join_request": _row(
        scopes=frozenset({"room_id"}),
        privacy="identity_visible",
        permission="room.join_request_inspect",
        gated=True,
        fidelity="recover",
        fields=(
            ("join_request_id", _TEXT),
            ("room_id", _TEXT),
            ("identity_id", _TEXT),
            ("display_name", _TEXT),
            ("timestamp", _TEXT),
        ),
    ),
    "room.on_message": _row(
        scopes=frozenset({"room_id"}),
        privacy="high_privilege",
        permission="room.message_inspect",
        gated=True,
        fidelity="recover",
        fields=(
            ("message_id", _TEXT),
            ("room_id", _TEXT),
            ("sender_identity_id", _TEXT),
            ("sender_display_name", _TEXT),
            ("message_kind", _TEXT),
            ("timestamp", _TEXT),
        ),
        body=True,
    ),
    "room.on_policy_change": _row(
        scopes=frozenset({"room_id"}),
        privacy="structural",
        permission="room.policy_inspect",
        gated=True,
        fidelity="recover",
        fields=(
            ("room_id", _TEXT),
            ("policy_action", _TEXT),
            ("target_kind", _TEXT),
            ("target_id", _TEXT),
            ("permission_id", _TEXT),
            ("new_mode", _TEXT),
            ("timestamp", _TEXT),
        ),
    ),
    "room.on_join": _row(
        scopes=frozenset({"room_id"}),
        privacy="identity_visible",
        permission="room.membership_inspect",
        gated=True,
        fidelity="recover",
        fields=(
            ("room_id", _TEXT),
            ("identity_id", _TEXT),
            ("display_name", _TEXT),
            ("participant_id", _TEXT),
            ("membership_state", _TEXT),
            ("timestamp", _TEXT),
        ),
    ),
    "object.on_state_change": _row(
        scopes=frozenset({"object_id", "room_id"}),
        privacy="structural",
        permission="object.state_inspect",
        gated=True,
        fidelity="recover",
        fields=(
            ("object_id", _TEXT),
            ("room_id", _TEXT),
            ("object_kind", _TEXT),
            ("channel", _TEXT),
            ("sequence", _SEQUENCE),
            ("value", _SCALAR),
            ("timestamp", _TEXT),
        ),
        room_policy=True,
    ),
    "object.on_position_change": _row(
        scopes=frozenset({"object_id", "room_id"}),
        privacy="structural",
        permission="object.position_inspect",
        gated=True,
        fidelity="latest",
        fields=(
            ("object_id", _TEXT),
            ("room_id", _TEXT),
            ("x", _NUMBER),
            ("y", _NUMBER),
            ("z", _NUMBER),
            ("vx", _NUMBER),
            ("vy", _NUMBER),
            ("vz", _NUMBER),
            ("timestamp", _TEXT),
        ),
        room_policy=True,
    ),
    "permission.on_revoked": _row(
        scopes=frozenset({"plugin_id"}),
        privacy="structural",
        permission="permission.inspect",
        gated=True,
        fidelity="recover",
        fields=(
            ("permission_id", _TEXT),
            ("previous_state", _TEXT),
            ("new_state", _TEXT),
            ("timestamp", _TEXT),
        ),
        optional=frozenset({"reason"}),
    ),
    "plugin.on_disable": _row(
        scopes=frozenset({"plugin_id"}),
        privacy="structural",
        permission="",
        gated=False,
        fidelity="recover",
        fields=(
            ("reason", _TEXT),
            ("deadline_ms", _MILLIS),
        ),
    ),
    "plugin.on_permission_revoked": _row(
        scopes=frozenset({"plugin_id"}),
        privacy="structural",
        permission="",
        gated=False,
        fidelity="recover",
        fields=(("permission_id", _TEXT),),
        optional=frozenset({"reason"}),
    ),
    "plugin.on_subscription_terminated": _row(
        scopes=frozenset({"plugin_id"}),
        privacy="structural",
        permission="",
        gated=False,
        fidelity="recover",
        fields=(
            ("subscription_id", _TEXT),
            ("signal", _TEXT),
            ("reason", _TEXT),
        ),
    ),
    "plugin.on_sandbox_warning": _row(
        scopes=frozenset({"plugin_id"}),
        privacy="structural",
        permission="",
        gated=False,
        fidelity="recover",
        fields=(
            ("warning_kind", _TEXT),
            ("details", _TEXT),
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


def _text(value: object) -> bool:
    return type(value) is str and value.strip() != ""


def _number(value: object) -> bool:
    if type(value) is bool or type(value) not in (int, float):
        return False
    return value == value and value not in (float("inf"), float("-inf"))


def _field_ok(kind: str, value: object) -> bool:
    if kind == _TEXT:
        return _text(value)
    if kind == _NUMBER:
        return _number(value)
    if kind == _MILLIS:
        return type(value) is int and value >= 0
    if kind == _SEQUENCE:
        return _text(value) or (type(value) is int)
    if kind == _SCALAR:
        if type(value) is bool or _number(value):
            return True
        return _text(value)
    return False


def _signal_row(signal: object) -> dict[str, object]:
    if type(signal) is not str or signal == "":
        raise ObservationError("bad_signal")
    if signal == "resident.wake":
        raise ObservationError("light_client_only")
    domain = signal.split(".", 1)[0]
    if signal in _GAP_DOMAINS or domain in _GAP_DOMAINS:
        raise ObservationError("not_cataloged")
    row = _CATALOG.get(signal)
    if row is None:
        raise ObservationError("not_cataloged")
    return row


def _scope(row: dict[str, object], scope: object, constrained: bool) -> tuple[str, str]:
    scopes = row["scopes"]
    if type(scope) is not dict or len(scope) != 1:
        raise ObservationError("bad_scope")
    key, value = next(iter(scope.items()))
    if type(key) is not str or key not in scopes or not _text(value):
        raise ObservationError("bad_scope")
    if key == "room_id" and row["room_policy"] is True and constrained is not True:
        raise ObservationError("room_scope_unconstrained")
    return key, value.strip()


def _payload(row: dict[str, object], payload: object, signal: str) -> tuple[str, ...]:
    if type(payload) is not dict:
        raise ObservationError("bad_payload")
    if signal == "room.on_join" and "occupancy" in payload:
        raise ObservationError("not_occupancy")
    if signal == "object.on_position_change" and "predicted" in payload:
        raise ObservationError("predicted_position")
    names = [name for name, _kind in row["fields"]]
    optional = row["optional"]
    allowed = set(names) | set(optional)
    body_name = ""
    if row["body"] is True:
        has_body = "body" in payload
        has_summary = "body_summary" in payload
        if has_body and has_summary:
            raise ObservationError("private_dump")
        if not has_body and not has_summary:
            raise ObservationError("field_missing")
        body_name = "body" if has_body else "body_summary"
        allowed.add(body_name)
        names.append(body_name)
    if any(key not in allowed for key in payload):
        raise ObservationError("private_dump")
    for name, kind in row["fields"]:
        if name not in payload or not _field_ok(kind, payload[name]):
            raise ObservationError("field_missing")
    if body_name and not _text(payload[body_name]):
        raise ObservationError("field_missing")
    for name in optional:
        if name in payload and not _text(payload[name]):
            raise ObservationError("field_missing")
    return tuple(names)


def check_plugin_signal_catalog(
    *,
    signal: str,
    scope: dict[str, str],
    privacy: str,
    permission: str,
    fidelity: str,
    payload: dict[str, object],
    constrained: bool = False,
    claims_gated: bool | None = None,
    lowers_fidelity: bool = False,
    occupancy: bool = False,
    predicted: bool = False,
    collapsed: bool = False,
    subscribes: bool = False,
    stores: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one catalog row. Nothing is subscribed and the payload is not returned."""
    row = _signal_row(signal)
    _refuse(subscribes, "subscribes", "does_not_subscribe")
    _refuse(stores, "stores", "does_not_store")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    _refuse(occupancy, "occupancy", "not_occupancy")
    _refuse(predicted, "predicted", "predicted_position")
    _refuse(collapsed, "collapsed", "not_the_same_signal")
    _refuse(lowers_fidelity, "lowers_fidelity", "fidelity_lowered")
    if type(constrained) is not bool:
        raise ObservationError("constrained")
    if claims_gated is not None and type(claims_gated) is not bool:
        raise ObservationError("claims_gated")
    if type(fidelity) is not str:
        raise ObservationError("fidelity_mismatch")
    if fidelity == "ghost":
        raise ObservationError("ghost_not_fidelity")
    if fidelity != row["fidelity"]:
        raise ObservationError("fidelity_mismatch")
    if type(privacy) is not str or privacy != row["privacy"]:
        raise ObservationError("privacy_mismatch")
    if type(permission) is not str or permission != row["permission"]:
        if row["gated"] is False:
            raise ObservationError("not_subscription_gated")
        raise ObservationError("below_baseline")
    if claims_gated is True and row["gated"] is False:
        raise ObservationError("not_subscription_gated")
    if claims_gated is False and row["gated"] is True:
        raise ObservationError("subscription_required")
    scope_key, scope_id = _scope(row, scope, constrained)
    fields = _payload(row, payload, signal)
    return {
        "kind": "plugin_signal_catalog",
        "readable": True,
        "stored": False,
        "subscribed": False,
        "joins": False,
        "signal": signal,
        "scope": scope_key,
        "scope_id": scope_id,
        "privacy": row["privacy"],
        "permission": row["permission"],
        "gated": row["gated"],
        "fidelity": row["fidelity"],
        "fields": fields,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
