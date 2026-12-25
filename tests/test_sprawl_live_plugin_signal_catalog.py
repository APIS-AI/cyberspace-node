"""A plugin signal catalog row is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_signal_catalog as live  # noqa: E402
import sprawl_plugin_signal_catalog as catalog  # noqa: E402


class _Text(str):
    pass


_JOIN_FIELDS = (
    "join_request_id\nroom_id\nidentity_id\ndisplay_name\ntimestamp"
)
_MESSAGE_BODY = (
    "message_id\nroom_id\nsender_identity_id\nsender_display_name\n"
    "message_kind\ntimestamp\nbody"
)
_MESSAGE_SUMMARY = (
    "message_id\nroom_id\nsender_identity_id\nsender_display_name\n"
    "message_kind\ntimestamp\nbody_summary"
)
_POSITION_FIELDS = "object_id\nroom_id\nx\ny\nz\nvx\nvy\nvz\ntimestamp"
_DISABLE_FIELDS = "reason\ndeadline_ms"
_REVOKED_FIELDS = "permission_id\nprevious_state\nnew_state\ntimestamp"


def _row(
    signal: str = "room.on_join_request",
    scope: str = "room_id",
    scope_id: str = "room-1",
    fields: str = _JOIN_FIELDS,
    privacy: str = "identity_visible",
    permission: str = "room.join_request_inspect",
    gated: int = 1,
    fidelity: str = "recover",
) -> tuple[object, ...]:
    return (
        "plugin_signal_catalog",
        signal,
        scope,
        scope_id,
        fields,
        privacy,
        permission,
        gated,
        fidelity,
        1,
        1,
    )


LINE = _row()
SUMMARY = _row(
    "room.on_message",
    fields=_MESSAGE_SUMMARY,
    privacy="high_privilege",
    permission="room.message_inspect",
)
BODY = _row(
    "room.on_message",
    fields=_MESSAGE_BODY,
    privacy="high_privilege",
    permission="room.message_inspect",
)
POSITION = _row(
    "object.on_position_change",
    scope="object_id",
    scope_id="lamp-1",
    fields=_POSITION_FIELDS,
    privacy="structural",
    permission="object.position_inspect",
    fidelity="latest",
)
ROOM_POSITION = _row(
    "object.on_position_change",
    fields=_POSITION_FIELDS,
    privacy="structural",
    permission="object.position_inspect",
    fidelity="latest",
)
DISABLE = _row(
    "plugin.on_disable",
    scope="plugin_id",
    scope_id="bouncer",
    fields=_DISABLE_FIELDS,
    privacy="structural",
    permission="",
    gated=0,
)
REVOKED = _row(
    "permission.on_revoked",
    scope="plugin_id",
    scope_id="bouncer",
    fields=_REVOKED_FIELDS,
    privacy="structural",
    permission="permission.inspect",
)

_COLUMNS = """
    kind, signal, scope, scope_id, fields, privacy, permission, gated,
    fidelity, accepted, readable
"""


def _join_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "join_request_id": "join-1",
        "room_id": "room-1",
        "identity_id": "mina",
        "display_name": "Mina",
        "timestamp": "2026-11-01T00:00:00Z",
    }
    payload.update(overrides)
    return payload


def _join(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "signal": "room.on_join_request",
        "scope": {"room_id": "room-1"},
        "privacy": "identity_visible",
        "permission": "room.join_request_inspect",
        "fidelity": "recover",
        "payload": _join_payload(),
    }
    fields.update(overrides)
    return fields


_CASES = {
    "room.on_join_request": _join(),
    "room.on_message": {
        "signal": "room.on_message",
        "scope": {"room_id": "room-1"},
        "privacy": "high_privilege",
        "permission": "room.message_inspect",
        "fidelity": "recover",
        "payload": {
            "message_id": "msg-1",
            "room_id": "room-1",
            "sender_identity_id": "mina",
            "sender_display_name": "Mina",
            "message_kind": "chat",
            "timestamp": "2026-11-01T00:00:00Z",
            "body": "hello",
        },
    },
    "room.on_policy_change": {
        "signal": "room.on_policy_change",
        "scope": {"room_id": "room-1"},
        "privacy": "structural",
        "permission": "room.policy_inspect",
        "fidelity": "recover",
        "payload": {
            "room_id": "room-1",
            "policy_action": "set",
            "target_kind": "role",
            "target_id": "role-1",
            "permission_id": "room.say",
            "new_mode": "allow",
            "timestamp": "2026-11-01T00:00:00Z",
        },
    },
    "room.on_join": {
        "signal": "room.on_join",
        "scope": {"room_id": "room-1"},
        "privacy": "identity_visible",
        "permission": "room.membership_inspect",
        "fidelity": "recover",
        "payload": {
            "room_id": "room-1",
            "identity_id": "mina",
            "display_name": "Mina",
            "participant_id": "part-1",
            "membership_state": "active",
            "timestamp": "2026-11-01T00:00:00Z",
        },
    },
    "object.on_state_change": {
        "signal": "object.on_state_change",
        "scope": {"object_id": "lamp-1"},
        "privacy": "structural",
        "permission": "object.state_inspect",
        "fidelity": "recover",
        "payload": {
            "object_id": "lamp-1",
            "room_id": "room-1",
            "object_kind": "lamp",
            "channel": "power",
            "sequence": 1,
            "value": "on",
            "timestamp": "2026-11-01T00:00:00Z",
        },
    },
    "object.on_position_change": {
        "signal": "object.on_position_change",
        "scope": {"object_id": "lamp-1"},
        "privacy": "structural",
        "permission": "object.position_inspect",
        "fidelity": "latest",
        "payload": {
            "object_id": "lamp-1",
            "room_id": "room-1",
            "x": 1,
            "y": 2.5,
            "z": 0,
            "vx": 0,
            "vy": 0,
            "vz": 0.0,
            "timestamp": "2026-11-01T00:00:00Z",
        },
    },
    "permission.on_revoked": {
        "signal": "permission.on_revoked",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "permission.inspect",
        "fidelity": "recover",
        "payload": {
            "permission_id": "room.join_request_decide",
            "previous_state": "granted",
            "new_state": "revoked",
            "timestamp": "2026-11-01T00:00:00Z",
            "reason": "owner",
        },
    },
    "plugin.on_disable": {
        "signal": "plugin.on_disable",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "",
        "fidelity": "recover",
        "payload": {"reason": "stop", "deadline_ms": 1000},
    },
    "plugin.on_permission_revoked": {
        "signal": "plugin.on_permission_revoked",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "",
        "fidelity": "recover",
        "payload": {"permission_id": "room.join_request_decide"},
    },
    "plugin.on_subscription_terminated": {
        "signal": "plugin.on_subscription_terminated",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "",
        "fidelity": "recover",
        "payload": {
            "subscription_id": "sub-1",
            "signal": "room.on_join_request",
            "reason": "disabled",
        },
    },
    "plugin.on_sandbox_warning": {
        "signal": "plugin.on_sandbox_warning",
        "scope": {"plugin_id": "bouncer"},
        "privacy": "structural",
        "permission": "",
        "fidelity": "recover",
        "payload": {"warning_kind": "cpu", "details": "near the cap"},
    },
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-signal-catalog-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
    ]


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_signal_catalog(conn, **_join(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_signal_catalog
            ORDER BY signal, scope, scope_id, fields
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except catalog.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    signal: str = "room.on_join_request",
    scope: str = "room_id",
    scope_id: str = "room-1",
    privacy: str = "identity_visible",
    permission: str = "room.join_request_inspect",
    gated: bool = True,
    fidelity: str = "recover",
    last_field: str = "timestamp",
) -> None:
    assert result["kind"] == "plugin_signal_catalog"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["subscribed"] is False
    assert result["joins"] is False
    assert result["signal"] == signal
    assert type(result["signal"]) is str
    assert result["scope"] == scope
    assert result["scope_id"] == scope_id
    assert result["privacy"] == privacy
    assert result["permission"] == permission
    assert result["gated"] is gated
    assert result["fidelity"] == fidelity
    assert type(result["fields"]) is tuple
    assert result["fields"][-1] == last_field
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "payload" not in result
    assert "catalog-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "catalog-secret" not in dumped
    assert "join-1" not in dumped
    assert "hello" not in dumped
    assert "near the cap" not in dumped
    assert "subscribed" not in dumped
    assert "subscribes" not in dumped
    assert "payload" not in dumped
    assert "joins" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped.replace("fidelity", "")
    assert "lamport" not in dumped
    assert "solana" not in dumped
    assert "node_id" not in dumped
    assert "user_id" not in dumped


def _with(conn: sqlite3.Connection, change, save=_save) -> dict[str, object]:
    original = live.check_plugin_signal_catalog

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_signal_catalog = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_signal_catalog = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_signal_catalog

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_signal_catalog = wrapped
    try:
        try:
            save(conn)
        except catalog.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_signal_catalog = original


def test_a_join_request_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(
        conn,
        scope={"room_id": "  room-1  "},
        payload=_join_payload(display_name="catalog-secret"),
        constrained=True,
        claims_gated=True,
    )
    _reading(created)
    assert "payload" not in created
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_signal_catalog"]
    _stays_off(_dump(conn))


def test_the_same_request_does_not_write_again() -> None:
    conn = _private()
    _save(conn, scope={"room_id": "  room-1  "}, payload=_join_payload(display_name="catalog-secret"))
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        constrained=True,
        claims_gated=True,
        payload=_join_payload(),
    )
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_a_message_body_and_a_summary_are_different_rows() -> None:
    conn = _private()
    body = dict(_CASES["room.on_message"])
    body["payload"] = dict(body["payload"])
    body["payload"]["body"] = "catalog-secret"
    created = live.store_plugin_signal_catalog(conn, **body)
    _reading(
        created,
        signal="room.on_message",
        privacy="high_privilege",
        permission="room.message_inspect",
        last_field="body",
    )
    summary = dict(_CASES["room.on_message"])
    payload = dict(summary["payload"])
    del payload["body"]
    payload["body_summary"] = "catalog-secret"
    summary["payload"] = payload
    listed = live.store_plugin_signal_catalog(conn, **summary)
    _reading(
        listed,
        signal="room.on_message",
        privacy="high_privilege",
        permission="room.message_inspect",
        last_field="body_summary",
    )
    assert _rows(conn) == [BODY, SUMMARY]
    _stays_off(_dump(conn))


def test_an_optional_reason_does_not_change_the_row() -> None:
    conn = _private()
    live.store_plugin_signal_catalog(conn, **_CASES["permission.on_revoked"])
    before = _dump(conn)
    plain = dict(_CASES["permission.on_revoked"])
    payload = dict(plain["payload"])
    del payload["reason"]
    plain["payload"] = payload
    again = live.store_plugin_signal_catalog(conn, **plain)
    assert again["fields"] == (
        "permission_id",
        "previous_state",
        "new_state",
        "timestamp",
    )
    assert "owner" not in repr(again)
    assert _dump(conn) == before
    assert _rows(conn) == [REVOKED]
    assert "owner" not in _dump(conn)


def test_another_subject_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, scope={"room_id": "room 1"})
    live.store_plugin_signal_catalog(conn, **_CASES["room.on_message"])
    summary = dict(_CASES["room.on_message"])
    payload = dict(summary["payload"])
    del payload["body"]
    payload["body_summary"] = "hello"
    summary["payload"] = payload
    live.store_plugin_signal_catalog(conn, **summary)
    live.store_plugin_signal_catalog(conn, **_CASES["object.on_position_change"])
    roomed = dict(_CASES["object.on_position_change"])
    roomed["scope"] = {"room_id": "room-1"}
    roomed["constrained"] = True
    live.store_plugin_signal_catalog(conn, **roomed)
    live.store_plugin_signal_catalog(conn, **_CASES["plugin.on_disable"])
    spaced = _save(conn, scope={"room_id": "room-1"})
    _reading(spaced)
    assert _rows(conn) == [
        POSITION,
        ROOM_POSITION,
        DISABLE,
        _row(scope_id="room 1"),
        LINE,
        BODY,
        SUMMARY,
    ]


@pytest.mark.parametrize("signal", tuple(_CASES))
def test_each_catalog_name_is_stored(signal: str) -> None:
    conn = _private()
    created = live.store_plugin_signal_catalog(conn, **_CASES[signal])
    assert created["signal"] == signal
    assert created["stored"] is False
    assert created["subscribed"] is False
    assert "payload" not in created
    assert created["gated"] is (created["permission"] != "")
    assert _tables(conn) == ["live_plugin_signal_catalog"]
    dumped = _dump(conn)
    assert "join-1" not in dumped
    assert "hello" not in dumped
    assert "near the cap" not in dumped
    assert "owner" not in dumped
    assert "disabled" not in dumped
    assert "stop" not in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refusals = (
        ({"signal": "room.on_kick", "subscribes": True}, "not_cataloged"),
        ({"signal": "commerce.on_paid", "holds_sol": True}, "not_cataloged"),
        ({"signal": "ghost"}, "not_cataloged"),
        ({"signal": "resident.wake", "fidelity": "ghost"}, "light_client_only"),
        ({"signal": _Text("room.on_join_request"), "fidelity": 1}, "bad_signal"),
        ({"signal": None, "holds_sol": True}, "bad_signal"),
        ({"signal": "", "routes_sol": True}, "bad_signal"),
        ({"signal": " room.on_join_request"}, "not_cataloged"),
        ({"subscribes": "yes", "stores": True}, "subscribes"),
        ({"subscribes": True, "holds_sol": True}, "does_not_subscribe"),
        ({"stores": "yes", "joins": True}, "stores"),
        ({"stores": True, "joins": True}, "does_not_store"),
        ({"joins": "yes", "holds_sol": True}, "joins"),
        ({"joins": True, "holds_sol": True}, "does_not_join"),
        ({"holds_sol": "yes", "writes_balance": True}, "holds_sol"),
        ({"holds_sol": True, "writes_balance": True}, "holds_sol"),
        ({"writes_balance": "yes", "routes_sol": True}, "writes_balance"),
        ({"writes_balance": True, "routes_sol": True}, "writes_balance"),
        ({"routes_sol": "yes"}, "routes_sol"),
        ({"routes_sol": True}, "routes_sol"),
        ({"occupancy": True, "payload": []}, "not_occupancy"),
        ({"predicted": True, "payload": []}, "predicted_position"),
        ({"collapsed": True, "fidelity": "ghost"}, "not_the_same_signal"),
        ({"lowers_fidelity": True, "fidelity": "ghost"}, "fidelity_lowered"),
        ({"lowers_fidelity": "yes", "fidelity": "ghost"}, "lowers_fidelity"),
        ({"constrained": "yes", "fidelity": "ghost"}, "constrained"),
        ({"claims_gated": "yes", "fidelity": "ghost"}, "claims_gated"),
        ({"fidelity": 1, "privacy": "structural"}, "fidelity_mismatch"),
        ({"fidelity": _Text("recover"), "privacy": "structural"}, "fidelity_mismatch"),
        ({"fidelity": "ghost", "privacy": "structural"}, "ghost_not_fidelity"),
        ({"fidelity": "latest", "privacy": "structural"}, "fidelity_mismatch"),
        ({"privacy": "structural", "permission": "room.say"}, "privacy_mismatch"),
        ({"privacy": _Text("identity_visible"), "permission": "room.say"}, "privacy_mismatch"),
        ({"permission": "room.say", "claims_gated": False}, "below_baseline"),
        (
            {"permission": _Text("room.join_request_inspect"), "scope": []},
            "below_baseline",
        ),
        ({"claims_gated": False, "scope": []}, "subscription_required"),
        ({"scope": [], "payload": []}, "bad_scope"),
        ({"scope": {"room_id": "  "}, "payload": []}, "bad_scope"),
        ({"scope": {"room_id": _Text("room-1")}, "payload": []}, "bad_scope"),
        ({"scope": {"room_id": "room-1", "object_id": "lamp-1"}, "payload": []}, "bad_scope"),
        ({"payload": []}, "bad_payload"),
        ({"payload": None}, "bad_payload"),
        (
            {"payload": {**_join_payload(), "secret": "catalog-secret"}},
            "private_dump",
        ),
    )
    for overrides, code in refusals:
        _refuses(conn, code, **overrides)
    _refuses(
        conn,
        "not_subscription_gated",
        signal="plugin.on_disable",
        scope={"plugin_id": "bouncer"},
        privacy="structural",
        permission="permission.inspect",
        fidelity="recover",
        payload={"reason": "stop", "deadline_ms": 1000},
        claims_gated=False,
    )
    _refuses(
        conn,
        "not_subscription_gated",
        signal="plugin.on_disable",
        scope={"plugin_id": "bouncer"},
        privacy="structural",
        permission="",
        fidelity="recover",
        payload={"reason": "stop", "deadline_ms": 1000},
        claims_gated=True,
    )
    _refuses(
        conn,
        "room_scope_unconstrained",
        signal="object.on_position_change",
        scope={"room_id": "room-1"},
        privacy="structural",
        permission="object.position_inspect",
        fidelity="latest",
        payload={"predicted": "catalog-secret"},
    )
    position = dict(_CASES["object.on_position_change"])
    position["payload"] = dict(position["payload"])
    position["payload"]["predicted"] = 4
    del position["payload"]["x"]
    try:
        live.store_plugin_signal_catalog(conn, **position)
    except catalog.ObservationError as exc:
        assert exc.code == "predicted_position"
    else:
        raise AssertionError("predicted_position")
    entered = dict(_CASES["room.on_join"])
    entered["payload"] = dict(entered["payload"])
    entered["payload"]["occupancy"] = 3
    del entered["payload"]["identity_id"]
    try:
        live.store_plugin_signal_catalog(conn, **entered)
    except catalog.ObservationError as exc:
        assert exc.code == "not_occupancy"
    else:
        raise AssertionError("not_occupancy")
    message = dict(_CASES["room.on_message"])
    message["payload"] = dict(message["payload"])
    message["payload"]["body_summary"] = "catalog-secret"
    del message["payload"]["message_id"]
    try:
        live.store_plugin_signal_catalog(conn, **message)
    except catalog.ObservationError as exc:
        assert exc.code == "private_dump"
    else:
        raise AssertionError("private_dump")
    missing = dict(_CASES["room.on_message"])
    missing["payload"] = dict(missing["payload"])
    del missing["payload"]["body"]
    missing["payload"]["secret"] = "catalog-secret"
    try:
        live.store_plugin_signal_catalog(conn, **missing)
    except catalog.ObservationError as exc:
        assert exc.code == "field_missing"
    else:
        raise AssertionError("field_missing")
    coordinate = dict(_CASES["object.on_position_change"])
    coordinate["payload"] = dict(coordinate["payload"])
    coordinate["payload"]["x"] = True
    try:
        live.store_plugin_signal_catalog(conn, **coordinate)
    except catalog.ObservationError as exc:
        assert exc.code == "field_missing"
    else:
        raise AssertionError("field_missing")
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", "no"))
    assert created["stored"] == "no"
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    created = _with(conn, lambda result: result.__setitem__("stored", "no"))
    assert created["stored"] == "no"
    assert _dump(conn) == before


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    _reading(created)
    assert _rows(conn) == [LINE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_global_message"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("plugin_signal_catalog")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    _reading(created)
    assert _rows(conn) == [LINE]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert "accepted" not in created
    assert _rows(conn) == [LINE]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_missing_label_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("privacy")
        result.pop("permission")
        result.pop("gated")
        result.pop("fidelity")
        result.pop("subscribed")

    created = _with(conn, drop)
    _reading(created)
    assert _rows(conn) == [LINE]


def test_a_wrong_label_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("signal"))
    _mutate(conn, lambda result: result.__setitem__("signal", ""))
    _mutate(conn, lambda result: result.__setitem__("signal", _Text("room.on_join_request")))
    _mutate(conn, lambda result: result.__setitem__("privacy", "structural"))
    _mutate(conn, lambda result: result.__setitem__("privacy", _Text("identity_visible")))
    _mutate(conn, lambda result: result.__setitem__("permission", ""))
    _mutate(conn, lambda result: result.__setitem__("gated", False))
    _mutate(conn, lambda result: result.__setitem__("gated", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fidelity", "latest"))
    _mutate(conn, lambda result: result.__setitem__("fidelity", _Text("recover")))
    assert _tables(conn) == []


def test_a_bad_subject_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("scope", "plugin_id"))
    _mutate(conn, lambda result: result.__setitem__("scope", " room_id"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("room_id")))
    _mutate(conn, lambda result: result.__setitem__("scope_id", ""))
    _mutate(conn, lambda result: result.__setitem__("scope_id", " room-1"))
    _mutate(conn, lambda result: result.__setitem__("scope_id", _Text("room-1")))
    _mutate(conn, lambda result: result.pop("scope_id"))
    _mutate(conn, lambda result: result.pop("fields"))
    _mutate(conn, lambda result: result.__setitem__("fields", list(result["fields"])))
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "fields", tuple(_Text(name) for name in result["fields"])
        ),
    )
    _mutate(conn, lambda result: result.__setitem__("fields", result["fields"][::-1]))
    assert _tables(conn) == []


def test_a_different_privacy_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("privacy", "structural"))
    _mutate(conn, lambda result: result.__setitem__("gated", False))
    assert _dump(conn) == before
    assert _rows(conn) == [LINE]


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "subscribed",
        "subscribes",
        "stores",
        "joins",
        "payload",
        "constrained",
        "claims_gated",
        "occupancy",
        "predicted",
        "collapsed",
        "lowers_fidelity",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "balance",
        "internal_economy",
        "plugin_object_semantics",
        "fee",
    ):
        _mutate(conn, lambda result, name=name: result.__setitem__(name, True))
        _mutate(conn, lambda result, name=name: result.__setitem__(name, _Text("no")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.update(
            {
                "subscribed": False,
                "subscribes": False,
                "stores": False,
                "joins": False,
                "payload": False,
                "constrained": False,
                "claims_gated": False,
                "holds_sol": False,
                "fee": False,
                "balance": False,
            }
        ),
    )
    _reading(created)
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE live_plugin_signal_catalog SET readable = 0")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_plugin_signal_catalog")
    assert _rows(conn) == [LINE]
