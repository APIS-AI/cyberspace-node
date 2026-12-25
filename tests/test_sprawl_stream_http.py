"""A resident pull reads the stored feature channels and does not join."""

import json
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_sprawl_scene_http import (  # noqa: E402
    _headers_from_auth_proof,
    _load_app,
    _login,
    _setup_governance,
)


def _pull(routes):
    return routes[(("GET",), "/streams/{name}")]


def _messages(routes):
    return routes[(("GET",), "/rooms/{room_id}/messages")]


def _joined(tmp_path):
    routes, api_mod = _load_app(tmp_path)
    identity_id, _group_id = _setup_governance(routes, api_mod)
    created = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-room-create"),
            title="Room",
            privacy_mode="public",
        )
    )
    room_id = created["room_id"]
    join_proof = _login(routes, api_mod, identity_id, "participant")
    routes[(("POST",), "/rooms/{room_id}/join")](
        room_id,
        api_mod.JoinRoomRequest(
            participant_id="participant",
            identity_id=identity_id,
            role_label="member",
            transport_kind="api",
            auth_proof=join_proof,
        ),
    )
    login_id, session_token = _headers_from_auth_proof(join_proof)
    return routes, api_mod, identity_id, room_id, login_id, session_token


def _say(routes, api_mod, identity_id, room_id, body):
    return routes[(("POST",), "/rooms/{room_id}/messages")](
        room_id,
        api_mod.PostRoomMessageRequest(
            sender_participant_id="participant",
            sender_identity_id=identity_id,
            sender_display_name="Agent",
            body=body,
            auth_proof=_login(routes, api_mod, identity_id, "participant"),
        ),
    )


def _place(routes, api_mod, identity_id, room_id, x):
    return routes[(("POST",), "/rooms/{room_id}/positions/participants")](
        room_id,
        api_mod.SetParticipantPositionRequest(
            participant_id="participant",
            identity_id=identity_id,
            auth_proof=_login(routes, api_mod, identity_id, "participant"),
            x=x,
            y=2,
            z=1,
            vx=0.5,
            metadata={"route": ["secret-path"]},
        ),
    )


def _read(routes, name, login_id, session_token, **overrides):
    payload = {
        "name": name,
        "x_sprawl_subscriptions": name,
        "x_sprawl_login_id": login_id,
        "x_sprawl_session_token": session_token,
    }
    payload.update(overrides)
    return _pull(routes)(**payload)


def test_room_messages_start_at_the_joined_room_and_hide_the_proof(tmp_path):
    routes, api_mod, identity_id, room_id, login_id, session_token = _joined(tmp_path)
    _say(routes, api_mod, identity_id, room_id, "kept")
    opened = _read(
        routes,
        "room_messages",
        login_id,
        session_token,
        start_at_now=True,
    )
    pull = opened["pull"]
    assert opened["ok"] is True
    assert pull["items"] == []
    assert pull["fidelity"] == "recover"
    assert pull["stored"] is False
    assert pull["holds_sol"] is False
    assert pull["next_cursor"]["scope"] == room_id
    encoded = json.dumps(opened)
    assert "auth_proof" not in encoded
    assert "secret" not in encoded

    followed = _read(
        routes,
        "room_messages",
        login_id,
        session_token,
        cursor_id=pull["next_cursor"]["id"],
    )
    assert followed["pull"]["unchanged"] is True
    _say(routes, api_mod, identity_id, room_id, "after")
    later = _read(
        routes,
        "room_messages",
        login_id,
        session_token,
        cursor_id=pull["next_cursor"]["id"],
    )
    assert [item["body"]["body"] for item in later["pull"]["items"]] == ["after"]
    assert later["pull"]["skipped"] == 0

    page = _messages(routes)(
        room_id,
        start_at_now=True,
        x_sprawl_subscriptions="room_messages",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    assert page["items"] == []
    assert "message_id" in page["next_cursor"]


def test_a_message_page_stops_at_the_limit(tmp_path):
    routes, api_mod, identity_id, _room_id, login_id, session_token = _joined(tmp_path)
    opened = _read(
        routes,
        "room_messages",
        login_id,
        session_token,
        start_at_now=True,
    )
    _say(routes, api_mod, identity_id, _room_id, "one")
    _say(routes, api_mod, identity_id, _room_id, "two")
    first = _read(
        routes,
        "room_messages",
        login_id,
        session_token,
        cursor_id=opened["pull"]["next_cursor"]["id"],
        limit=1,
    )
    assert [item["body"]["body"] for item in first["pull"]["items"]] == ["one"]
    assert first["pull"]["has_more"] is True
    second = _read(
        routes,
        "room_messages",
        login_id,
        session_token,
        cursor_id=first["pull"]["next_cursor"]["id"],
        limit=1,
    )
    assert [item["body"]["body"] for item in second["pull"]["items"]] == ["two"]
    assert second["pull"]["has_more"] is False


def test_positions_return_the_current_card_and_leave_the_route_off(tmp_path):
    routes, api_mod, identity_id, room_id, login_id, session_token = _joined(tmp_path)
    _place(routes, api_mod, identity_id, room_id, 1)
    opened = _read(
        routes,
        "positions",
        login_id,
        session_token,
        scope=room_id,
        start_at_now=True,
    )
    card = opened["pull"]["items"][0]
    assert opened["pull"]["fidelity"] == "latest"
    assert opened["pull"]["skipped"] == 0
    assert card["positions"][0]["x"] == 1
    assert card["positions"][0]["vx"] == 0.5
    assert "route" not in json.dumps(opened)
    assert "secret-path" not in json.dumps(opened)
    same = _read(
        routes,
        "positions",
        login_id,
        session_token,
        cursor_version=opened["pull"]["next_cursor"]["version"],
    )
    assert same["pull"]["unchanged"] is True
    assert same["pull"]["items"] == []
    _place(routes, api_mod, identity_id, room_id, 1)
    still = _read(
        routes,
        "positions",
        login_id,
        session_token,
        cursor_version=opened["pull"]["next_cursor"]["version"],
    )
    assert still["pull"]["unchanged"] is True
    _place(routes, api_mod, identity_id, room_id, 4)
    moved = _read(
        routes,
        "positions",
        login_id,
        session_token,
        cursor_version=opened["pull"]["next_cursor"]["version"],
    )
    assert moved["pull"]["items"][0]["positions"][0]["x"] == 4
    assert moved["pull"]["skipped"] is None
    assert moved["pull"]["has_more"] is False


def test_a_pull_without_a_cursor_is_refused(tmp_path):
    routes, _api_mod, _identity_id, _room_id, login_id, session_token = _joined(tmp_path)
    with pytest.raises(HTTPException) as exc:
        _read(routes, "room_messages", login_id, session_token)
    assert exc.value.status_code == 400
    assert exc.value.detail == "cursor_required"


def test_start_at_now_with_a_cursor_is_invalid(tmp_path):
    routes, _api_mod, _identity_id, _room_id, login_id, session_token = _joined(tmp_path)
    with pytest.raises(HTTPException) as exc:
        _read(
            routes,
            "positions",
            login_id,
            session_token,
            start_at_now=True,
            cursor_version="v1",
        )
    assert exc.value.status_code == 400
    assert exc.value.detail == "invalid_cursor"


def test_a_plugin_signal_is_not_a_resident_stream(tmp_path):
    routes, _api_mod, _identity_id, _room_id, login_id, session_token = _joined(tmp_path)
    with pytest.raises(HTTPException) as named:
        _read(
            routes,
            "room.on_message",
            login_id,
            session_token,
            start_at_now=True,
            x_sprawl_subscriptions="room_messages",
        )
    assert named.value.status_code == 400
    assert named.value.detail == "stream_not_resident"
    with pytest.raises(HTTPException) as anon:
        _pull(routes)("object.on_position_change", start_at_now=True)
    assert anon.value.status_code == 401
    assert anon.value.detail == "authentication_required"


def test_the_channel_and_the_room_are_required(tmp_path):
    routes, api_mod = _load_app(tmp_path)
    identity_id, _group_id = _setup_governance(routes, api_mod)
    login_id, session_token = _headers_from_auth_proof(
        _login(routes, api_mod, identity_id, "no-room")
    )
    with pytest.raises(HTTPException) as missing:
        _pull(routes)(
            "room_messages",
            start_at_now=True,
            x_sprawl_subscriptions="room_messages",
            x_sprawl_login_id=login_id,
            x_sprawl_session_token=session_token,
        )
    assert missing.value.status_code == 400
    assert missing.value.detail == "room_id_missing"
    with pytest.raises(HTTPException) as unsubscribed:
        _read(
            routes,
            "positions",
            login_id,
            session_token,
            start_at_now=True,
            x_sprawl_subscriptions="room_presence",
        )
    assert unsubscribed.value.status_code == 403
    assert unsubscribed.value.detail == "subscription_required:positions"


def test_a_pull_does_not_join_or_change_rooms(tmp_path):
    routes, api_mod, identity_id, room_id, login_id, session_token = _joined(tmp_path)
    other = routes[(("POST",), "/rooms")](
        api_mod.CreateRoomRequest(
            identity_id=identity_id,
            participant_id="owner-1",
            auth_proof=_login(routes, api_mod, identity_id, "owner-other-room"),
            title="Other",
            min_x=20,
            min_y=0,
            min_z=0,
            max_x=30,
            max_y=10,
            max_z=3,
        )
    )["room_id"]
    outsider_login, outsider_token = _headers_from_auth_proof(
        _login(routes, api_mod, identity_id, "outsider")
    )
    with pytest.raises(HTTPException) as outsider:
        _read(
            routes,
            "room_messages",
            outsider_login,
            outsider_token,
            scope=room_id,
            start_at_now=True,
        )
    assert outsider.value.status_code == 409
    assert "node_presence_not_confirmed" in str(outsider.value.detail)
    looked = _read(
        routes,
        "positions",
        login_id,
        session_token,
        scope=other,
        start_at_now=True,
    )
    assert looked["pull"]["next_cursor"]["scope"] == other
    others = routes[(("GET",), "/rooms/{room_id}/participants")](
        other,
        x_sprawl_subscriptions="room_presence",
        x_sprawl_login_id=login_id,
        x_sprawl_session_token=session_token,
    )
    assert [item["participant_id"] for item in others["items"]] == []
    stayed = _read(
        routes,
        "positions",
        login_id,
        session_token,
        start_at_now=True,
    )
    assert stayed["pull"]["next_cursor"]["scope"] == room_id


def test_a_missing_message_id_names_the_earliest_kept_id(tmp_path):
    routes, api_mod, identity_id, room_id, login_id, session_token = _joined(tmp_path)
    _say(routes, api_mod, identity_id, room_id, "kept")

    def page():
        return _messages(routes)(
            room_id,
            x_sprawl_subscriptions="room_messages",
            x_sprawl_login_id=login_id,
            x_sprawl_session_token=session_token,
        )

    before = page()
    bodies = [item["body"] for item in before["items"]]
    assert "kept" in bodies
    with pytest.raises(HTTPException) as exc:
        _read(
            routes,
            "room_messages",
            login_id,
            session_token,
            cursor_id="missing-message",
        )
    assert exc.value.status_code == 400
    assert exc.value.detail["code"] == "cursor_expired"
    assert exc.value.detail["resynchronize"] == "start_at_now"
    assert exc.value.detail["retention_boundary"] == {
        "id": before["items"][0]["message_id"],
        "scope": room_id,
    }
    assert [item["body"] for item in page()["items"]] == bodies
