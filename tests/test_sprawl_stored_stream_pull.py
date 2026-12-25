import json
import sqlite3
import sys
from pathlib import Path

import pytest

NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sprawl_stored_stream_pull import pull_stored_stream
from sprawl_stream_pull import PullError
from test_sprawl_node_runtime import _create_room, _load_module, _login, _write_config


def _db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE room_messages (
            message_id TEXT PRIMARY KEY,
            room_id TEXT NOT NULL,
            sender_participant_id TEXT NOT NULL,
            sender_identity_id TEXT NOT NULL,
            sender_display_name TEXT NOT NULL,
            target TEXT NOT NULL,
            message_kind TEXT NOT NULL,
            body TEXT NOT NULL,
            artifact_links_json TEXT NOT NULL DEFAULT '[]',
            auth_proof TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            is_system_authored INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE spatial_positions (
            entity_kind TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            room_id TEXT,
            x REAL NOT NULL,
            y REAL NOT NULL,
            z REAL NOT NULL,
            vx REAL,
            vy REAL,
            vz REAL,
            updated_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            PRIMARY KEY (entity_kind, entity_id)
        );
        """
    )
    return conn


def _message(conn, room_id, message_id, body, timestamp, proof="secret-proof"):
    conn.execute(
        """
        INSERT INTO room_messages (
            message_id, room_id, sender_participant_id, sender_identity_id,
            sender_display_name, target, message_kind, body,
            artifact_links_json, auth_proof, timestamp, is_system_authored
        ) VALUES (?, ?, 'kimmy-1', 'id-1', 'Kimmy', 'room', 'chat', ?, '[]', ?, ?, 0)
        """,
        (message_id, room_id, body, proof, timestamp),
    )


def _place(conn, kind, entity_id, room_id, x, updated_at, metadata=None):
    if metadata is None:
        metadata = '{"route": ["a"]}'
    conn.execute(
        """
        INSERT INTO spatial_positions (
            entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
        ) VALUES (?, ?, ?, ?, 2, 3, 0.5, 0, 0, ?, ?)
        """,
        (kind, entity_id, room_id, x, updated_at, metadata),
    )


def test_room_messages_start_at_the_end_and_hide_the_proof():
    conn = _db()
    _message(conn, "room-1", "m-b", "second", "2026-10-16T00:00:00+00:00")
    _message(conn, "room-1", "m-a", "first", "2026-10-16T00:00:00+00:00")
    _message(conn, "room-2", "m-other", "elsewhere", "2026-10-16T00:00:00+00:00")
    opened = pull_stored_stream(
        conn,
        family="feature_channel",
        name="room_messages",
        scope="room-1",
        start_at_now=True,
    )
    assert opened["items"] == []
    assert opened["fidelity"] == "recover"
    assert opened["next_cursor"] == {"id": "m-b", "scope": "room-1"}
    assert "secret-proof" not in json.dumps(opened)
    _message(conn, "room-1", "m-c", "later", "2026-10-16T00:00:01+00:00")
    page = pull_stored_stream(
        conn,
        family="plugin_signal",
        name="room.on_message",
        scope="room-1",
        cursor=opened["next_cursor"],
        limit=1,
    )
    assert page["items"][0]["body"]["body"] == "later"
    assert "auth_proof" not in page["items"][0]["body"]
    assert page["has_more"] is False
    assert page["skipped"] == 0


def test_a_deleted_message_cursor_expires():
    conn = _db()
    _message(conn, "room-1", "gone", "old", "2026-10-16T00:00:00+00:00")
    _message(conn, "room-1", "kept", "now", "2026-10-16T00:00:01+00:00")
    conn.execute("DELETE FROM room_messages WHERE message_id = 'gone'")
    with pytest.raises(PullError) as expired:
        pull_stored_stream(
            conn,
            family="feature_channel",
            name="room_messages",
            scope="room-1",
            cursor={"id": "gone", "scope": "room-1"},
        )
    assert expired.value.code == "cursor_expired"
    assert expired.value.detail["retention_boundary"] == {"id": "kept", "scope": "room-1"}


def test_a_position_card_ignores_the_clock_and_the_route():
    conn = _db()
    _place(conn, "object", "object-1", "room-1", 1, "t1")
    _place(conn, "participant", "person-1", "room-1", 4, "t1")
    _place(conn, "object", "object-2", None, 9, "t9")
    opened = pull_stored_stream(
        conn,
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        start_at_now=True,
    )
    assert opened["fidelity"] == "latest"
    assert opened["items"] == [{
        "entity_kind": "object",
        "entity_id": "object-1",
        "room_id": "room-1",
        "x": 1.0,
        "y": 2.0,
        "z": 3.0,
        "vx": 0.5,
        "vy": 0.0,
        "vz": 0.0,
    }]
    assert opened["skipped"] == 0
    assert "route" not in json.dumps(opened)
    first = opened["next_cursor"]["version"]
    conn.execute(
        "UPDATE spatial_positions SET updated_at = 't2' WHERE entity_id = 'object-1'"
    )
    same = pull_stored_stream(
        conn,
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        cursor=opened["next_cursor"],
    )
    assert same["unchanged"] is True
    assert same["skipped"] == 0
    assert same["next_cursor"]["version"] == first
    conn.execute(
        "UPDATE spatial_positions SET x = 8, updated_at = 't3' WHERE entity_id = 'object-1'"
    )
    moved = pull_stored_stream(
        conn,
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        cursor=opened["next_cursor"],
    )
    assert moved["items"][0]["x"] == 8.0
    assert moved["skipped"] is None
    conn.execute(
        "UPDATE spatial_positions SET x = 1, updated_at = 't4' WHERE entity_id = 'object-1'"
    )
    returned = pull_stored_stream(
        conn,
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        cursor=opened["next_cursor"],
    )
    assert returned["unchanged"] is True


def test_a_room_position_card_is_the_current_set():
    conn = _db()
    _place(conn, "participant", "person-1", "room-1", 4, "t1")
    _place(conn, "object", "object-1", "room-1", 1, "t1")
    _place(conn, "object", "object-2", None, 9, "t9")
    opened = pull_stored_stream(
        conn,
        family="feature_channel",
        name="positions",
        scope="room-1",
        start_at_now=True,
    )
    kinds = [item["entity_kind"] for item in opened["items"][0]["positions"]]
    assert kinds == ["object", "participant"]
    assert all(item["room_id"] == "room-1" for item in opened["items"][0]["positions"])
    empty = pull_stored_stream(
        conn,
        family="feature_channel",
        name="positions",
        scope="room-2",
        start_at_now=True,
    )
    assert empty["items"] == [{"positions": []}]


def test_a_missing_object_position_is_refused():
    conn = _db()
    with pytest.raises(PullError) as missing:
        pull_stored_stream(
            conn,
            family="plugin_signal",
            name="object.on_position_change",
            scope="object-9",
            start_at_now=True,
        )
    assert missing.value.code == "position_missing"


def test_voice_is_not_this_store():
    conn = _db()
    with pytest.raises(PullError) as missing:
        pull_stored_stream(
            conn,
            family="user_datastream",
            name="voice",
            scope="peer-1",
            start_at_now=True,
        )
    assert missing.value.code == "stream_not_stored"


def test_the_runtime_page_stays_beside_the_stored_pull(tmp_path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    identity_id = runtime.ensure_identity(display_name="Kimmy")
    room_id = _create_room(runtime, title="Pull Room", purpose="review")
    runtime.join_room(
        room_id=room_id,
        participant_id="kimmy-1",
        identity_id=identity_id,
        role_label="kimmy",
        transport_kind="klaw_session",
        auth_proof=_login(runtime, identity_id, "kimmy-1"),
    )
    message_id = runtime.post_room_message(
        room_id=room_id,
        sender_participant_id="kimmy-1",
        sender_identity_id=identity_id,
        sender_display_name="Kimmy",
        body="kept",
        auth_proof=_login(runtime, identity_id, "kimmy-1"),
    )
    with runtime._connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            "UPDATE room_messages SET auth_proof = ? WHERE message_id = ?",
            ("secret-proof", message_id),
        )
        conn.execute(
            """
            INSERT INTO spatial_positions (
                entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
            ) VALUES ('object', 'object-1', ?, 1, 2, 3, 0.5, 0, 0, 't1', '{"route":["secret-path"]}')
            """,
            (room_id,),
        )
        conn.commit()
    opened = runtime.pull_stored_stream(
        family="feature_channel",
        name="room_messages",
        scope=room_id,
        start_at_now=True,
    )
    assert opened["items"] == []
    assert opened["next_cursor"]["id"] == message_id
    page = runtime.page_room_messages(room_id, start_at_now=True)
    assert page["items"] == []
    assert page["next_cursor"]["message_id"] == message_id
    assert "scope" not in page["next_cursor"]
    assert "timestamp" not in opened["next_cursor"]
    position = runtime.pull_stored_stream(
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        start_at_now=True,
    )
    rendered = json.dumps(position)
    assert "secret-proof" not in rendered
    assert "secret-path" not in rendered
    assert position["items"][0]["x"] == 1.0
    with pytest.raises(runtime_mod.SprawlNodeError) as missing:
        runtime.pull_stored_stream(
            family="user_datastream",
            name="movement",
            scope="peer-1",
            start_at_now=True,
        )
    assert str(missing.value) == "stream_not_stored"
