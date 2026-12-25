from __future__ import annotations

import importlib.util
import sqlite3
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module():
    path = REPO_ROOT / "src" / "sprawl_node_bootstrap.py"
    spec = importlib.util.spec_from_file_location("sprawl_node_bootstrap", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_initialize_from_config_creates_layout(tmp_path):
    bootstrap = _load_module()
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        "\n".join(
            [
                "[node]",
                'node_id = "11111111-1111-1111-1111-111111111111"',
                'display_name = "Test Node"',
                'description = "test"',
                'endpoint = "ws://127.0.0.1:9001"',
                'anonymity_policy = "allowed"',
                'public_access_mode = "direct"',
                'relay_mode = "none"',
                "headless = true",
                "",
                "[storage]",
                'sprawl_home = "./sprawl_home"',
                'registry_db = "registry/registry.sqlite"',
                'runtime_db = "runtime/runtime.sqlite"',
                'logs_dir = "logs"',
                'rooms_dir = "rooms"',
                "",
                "[keys]",
                'node_private_key = "keys/node.key"',
                'node_public_key = "keys/node.pub"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    paths = bootstrap.initialize_from_config(config_path)

    assert paths.sprawl_home.exists()
    assert paths.registry_db.exists()
    assert paths.runtime_db.exists()
    assert paths.logs_dir.exists()
    assert paths.rooms_dir.exists()
    assert paths.keys_dir.exists()


def test_schema_initializes_expected_tables(tmp_path):
    bootstrap = _load_module()
    db_path = tmp_path / "registry.sqlite"
    bootstrap.initialize_sqlite(db_path)

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()

    table_names = {name for (name,) in rows}
    assert "identities" in table_names
    assert "nodes" in table_names
    assert "rooms" in table_names
    assert "room_messages" in table_names
    assert "artifact_locks" in table_names
    assert "objects" in table_names
    assert "spatial_positions" in table_names
    assert "portal_pairs" in table_names
    assert "portal_parts" in table_names
    assert "participant_movements" in table_names


def test_initialize_sqlite_adds_missing_additive_columns(tmp_path):
    bootstrap = _load_module()
    db_path = tmp_path / "registry.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE nodes (
                node_id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                public_key TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                anonymity_policy TEXT NOT NULL,
                status TEXT NOT NULL,
                capabilities_json TEXT NOT NULL DEFAULT '[]',
                owner_identity_id TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()

    bootstrap.initialize_sqlite(db_path)

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("PRAGMA table_info(nodes)").fetchall()
    column_names = {str(row[1]) for row in rows}
    assert "metadata_json" in column_names
    assert "last_heartbeat_at" in column_names


def test_initialize_sqlite_migrates_session_logins_shape(tmp_path):
    bootstrap = _load_module()
    db_path = tmp_path / "registry.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE session_logins (
                login_id TEXT PRIMARY KEY,
                identity_id TEXT NOT NULL,
                challenge TEXT NOT NULL,
                challenge_signed TEXT NOT NULL,
                issued_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                session_binding TEXT NOT NULL,
                session_binding_kind TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active'
            )
            """
        )
        conn.commit()

    bootstrap.initialize_sqlite(db_path)

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("PRAGMA table_info(session_logins)").fetchall()
    column_names = {str(row[1]) for row in rows}
    assert "session_token" in column_names


def test_initialize_sqlite_rebuilds_legacy_room_participants_foreign_key(tmp_path):
    bootstrap = _load_module()
    db_path = tmp_path / "runtime.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("CREATE TABLE identities (identity_id TEXT PRIMARY KEY)")
        conn.execute("CREATE TABLE rooms (room_id TEXT PRIMARY KEY)")
        conn.execute(
            """
            CREATE TABLE room_participants (
                room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
                participant_id TEXT NOT NULL,
                identity_id TEXT NOT NULL REFERENCES identities(identity_id) ON DELETE CASCADE,
                role_label TEXT NOT NULL,
                transport_kind TEXT NOT NULL,
                visibility_policy TEXT NOT NULL,
                continuity_policy TEXT NOT NULL,
                membership_state TEXT NOT NULL DEFAULT 'connected',
                joined_at TEXT NOT NULL,
                left_at TEXT,
                PRIMARY KEY (room_id, participant_id)
            )
            """
        )
        conn.execute("INSERT INTO rooms(room_id) VALUES ('room-1')")
        conn.execute("INSERT INTO identities(identity_id) VALUES ('ident-1')")
        conn.execute(
            """
            INSERT INTO room_participants (
                room_id, participant_id, identity_id, role_label, transport_kind,
                visibility_policy, continuity_policy, membership_state, joined_at, left_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "room-1",
                "part-1",
                "ident-1",
                "Kimmy",
                "klaw_discussion",
                "full_room",
                "native",
                "connected",
                "2026-03-11T00:00:00+00:00",
                None,
            ),
        )
        conn.commit()

    bootstrap.initialize_sqlite(db_path)

    with sqlite3.connect(db_path) as conn:
        fks = conn.execute("PRAGMA foreign_key_list(room_participants)").fetchall()
        rows = conn.execute(
            "SELECT room_id, participant_id, identity_id, client_context_ref FROM room_participants"
        ).fetchall()
    assert not any(str(row[2]) == "identities" for row in fks)
    assert rows == [("room-1", "part-1", "ident-1", None)]


def test_initialize_sqlite_adds_room_topology_columns(tmp_path):
    bootstrap = _load_module()
    db_path = tmp_path / "runtime.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE rooms (
                room_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                purpose TEXT NOT NULL,
                status TEXT NOT NULL,
                completion_rule TEXT NOT NULL,
                retry_policy TEXT NOT NULL,
                privacy_mode TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO rooms (
                room_id, title, purpose, status, completion_rule, retry_policy, privacy_mode, created_at
            ) VALUES ('room-1', 'Legacy Room', 'custom', 'active', 'owner_close', 'none', 'mixed', '2026-03-18T00:00:00+00:00')
            """
        )
        conn.commit()

    bootstrap.initialize_sqlite(db_path)

    with sqlite3.connect(db_path) as conn:
        columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(rooms)").fetchall()}
        row = conn.execute(
            """
            SELECT chat_binding_mode, map_visibility, avatar_collision_mode, wall_thickness,
                   min_x, min_y, min_z, max_x, max_y, max_z, boundary_settings_json, metadata_json
            FROM rooms
            WHERE room_id = 'room-1'
            """
        ).fetchone()
    assert {
        "chat_binding_mode",
        "map_visibility",
        "avatar_collision_mode",
        "entry_policy",
        "wall_thickness",
        "min_x",
        "min_y",
        "min_z",
        "max_x",
        "max_y",
        "max_z",
        "boundary_settings_json",
        "metadata_json",
    }.issubset(columns)
    assert row == ("room_private", "all", "avatars_pass_through", 0.25, 0.0, 0.0, 0.0, 10.0, 10.0, 3.0, "{}", "{}")


def test_initialize_sqlite_rebuilds_runtime_identity_fk_tables(tmp_path):
    bootstrap = _load_module()
    db_path = tmp_path / "runtime.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("CREATE TABLE identities (identity_id TEXT PRIMARY KEY)")
        conn.execute("CREATE TABLE rooms (room_id TEXT PRIMARY KEY)")
        conn.execute("INSERT INTO rooms(room_id) VALUES ('room-1')")
        conn.execute("INSERT INTO identities(identity_id) VALUES ('ident-1')")
        conn.execute(
            """
            CREATE TABLE room_messages (
                message_id TEXT PRIMARY KEY,
                room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
                sender_participant_id TEXT NOT NULL,
                sender_identity_id TEXT NOT NULL REFERENCES identities(identity_id) ON DELETE CASCADE,
                sender_display_name TEXT NOT NULL,
                target TEXT NOT NULL,
                message_kind TEXT NOT NULL,
                body TEXT NOT NULL,
                artifact_links_json TEXT NOT NULL DEFAULT '[]',
                auth_proof TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                is_system_authored INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE dm_events (
                message_id TEXT PRIMARY KEY,
                room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
                sender_participant_id TEXT NOT NULL,
                sender_identity_id TEXT NOT NULL REFERENCES identities(identity_id) ON DELETE CASCADE,
                recipient_participant_id TEXT NOT NULL,
                auth_proof TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                body_encrypted TEXT,
                delivery_metadata_json TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE artifacts (
                artifact_id TEXT PRIMARY KEY,
                room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
                artifact_kind TEXT NOT NULL,
                title TEXT NOT NULL,
                path TEXT,
                content_hash TEXT,
                created_by_identity_id TEXT NOT NULL REFERENCES identities(identity_id) ON DELETE RESTRICT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO room_messages (
                message_id, room_id, sender_participant_id, sender_identity_id, sender_display_name,
                target, message_kind, body, artifact_links_json, auth_proof, timestamp, is_system_authored
            ) VALUES ('msg-1', 'room-1', 'part-1', 'ident-1', 'Kimmy', 'room', 'chat', 'hi', '[]', 'proof', '2026-03-11T00:00:00+00:00', 0)
            """
        )
        conn.execute(
            """
            INSERT INTO dm_events (
                message_id, room_id, sender_participant_id, sender_identity_id, recipient_participant_id,
                auth_proof, timestamp, body_encrypted, delivery_metadata_json
            ) VALUES ('dm-1', 'room-1', 'part-1', 'ident-1', 'part-2', 'proof', '2026-03-11T00:00:00+00:00', NULL, '{}')
            """
        )
        conn.execute(
            """
            INSERT INTO artifacts (
                artifact_id, room_id, artifact_kind, title, path, content_hash, created_by_identity_id, created_at, updated_at, metadata_json
            ) VALUES ('art-1', 'room-1', 'document', 'Spec', NULL, NULL, 'ident-1', '2026-03-11T00:00:00+00:00', '2026-03-11T00:00:00+00:00', '{}')
            """
        )
        conn.commit()

    bootstrap.initialize_sqlite(db_path)

    with sqlite3.connect(db_path) as conn:
        room_message_fks = conn.execute("PRAGMA foreign_key_list(room_messages)").fetchall()
        dm_fks = conn.execute("PRAGMA foreign_key_list(dm_events)").fetchall()
        artifact_fks = conn.execute("PRAGMA foreign_key_list(artifacts)").fetchall()
        room_messages = conn.execute("SELECT message_id FROM room_messages").fetchall()
        dm_events = conn.execute("SELECT message_id FROM dm_events").fetchall()
        artifacts = conn.execute("SELECT artifact_id FROM artifacts").fetchall()

    assert not any(str(row[2]) == "identities" for row in room_message_fks)
    assert not any(str(row[2]) == "identities" for row in dm_fks)
    assert not any(str(row[2]) == "identities" for row in artifact_fks)
    assert room_messages == [("msg-1",)]
    assert dm_events == [("dm-1",)]
    assert artifacts == [("art-1",)]
