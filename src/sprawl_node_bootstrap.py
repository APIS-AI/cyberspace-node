from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class SprawlPaths:
    sprawl_home: Path
    registry_db: Path
    runtime_db: Path
    logs_dir: Path
    rooms_dir: Path
    keys_dir: Path
    plugins_dir: Path
    plugin_manifests_dir: Path


def _repo_dir() -> Path:
    return Path(__file__).resolve().parent


def load_config(config_path: str | Path) -> dict:
    path = Path(config_path).expanduser().resolve()
    with path.open("rb") as handle:
        return tomllib.load(handle)


def resolve_paths(config: dict, *, config_path: str | Path | None = None) -> SprawlPaths:
    storage = dict(config.get("storage") or {})
    config_dir = Path(config_path).expanduser().resolve().parent if config_path else Path.cwd()
    sprawl_home_raw = str(storage.get("sprawl_home") or ".sprawl").strip()
    sprawl_home = Path(sprawl_home_raw).expanduser()
    if not sprawl_home.is_absolute():
        sprawl_home = (config_dir / sprawl_home).resolve()
    else:
        sprawl_home = sprawl_home.resolve()

    def _resolve_under_home(value: str, default: str) -> Path:
        raw = str(storage.get(value) or default).strip()
        path = Path(raw)
        if path.is_absolute():
            return path
        return sprawl_home / path

    return SprawlPaths(
        sprawl_home=sprawl_home,
        registry_db=_resolve_under_home("registry_db", "registry/registry.sqlite"),
        runtime_db=_resolve_under_home("runtime_db", "runtime/runtime.sqlite"),
        logs_dir=_resolve_under_home("logs_dir", "logs"),
        rooms_dir=_resolve_under_home("rooms_dir", "rooms"),
        keys_dir=sprawl_home / "keys",
        plugins_dir=sprawl_home / "plugins",
        plugin_manifests_dir=sprawl_home / "plugins" / "manifests",
    )


def ensure_home(paths: SprawlPaths) -> None:
    paths.sprawl_home.mkdir(parents=True, exist_ok=True)
    paths.registry_db.parent.mkdir(parents=True, exist_ok=True)
    paths.runtime_db.parent.mkdir(parents=True, exist_ok=True)
    paths.logs_dir.mkdir(parents=True, exist_ok=True)
    paths.rooms_dir.mkdir(parents=True, exist_ok=True)
    paths.keys_dir.mkdir(parents=True, exist_ok=True)
    paths.plugins_dir.mkdir(parents=True, exist_ok=True)
    paths.plugin_manifests_dir.mkdir(parents=True, exist_ok=True)


def schema_sql() -> str:
    return (_repo_dir() / "sprawl_node_schema_v1.sql").read_text(encoding="utf-8")


def _table_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {str(row[1]) for row in rows}


def _rebuild_room_participants_if_needed(conn: sqlite3.Connection) -> None:
    existing_tables = {
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    if "room_participants" not in existing_tables:
        return
    fks = conn.execute("PRAGMA foreign_key_list(room_participants)").fetchall()
    if not any(str(row[2]) == "identities" for row in fks):
        return

    conn.execute("DROP INDEX IF EXISTS idx_room_participants_identity")
    conn.execute("ALTER TABLE room_participants RENAME TO room_participants_legacy")
    conn.execute(
        """
        CREATE TABLE room_participants (
            room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
            participant_id TEXT NOT NULL,
            identity_id TEXT NOT NULL,
            role_label TEXT NOT NULL,
            transport_kind TEXT NOT NULL,
            visibility_policy TEXT NOT NULL,
            continuity_policy TEXT NOT NULL,
            membership_state TEXT NOT NULL DEFAULT 'connected',
            client_context_ref TEXT,
            joined_at TEXT NOT NULL,
            left_at TEXT,
            PRIMARY KEY (room_id, participant_id)
        )
        """
    )
    legacy_columns = _table_columns(conn, "room_participants_legacy")
    target_columns = [
        "room_id",
        "participant_id",
        "identity_id",
        "role_label",
        "transport_kind",
        "visibility_policy",
        "continuity_policy",
        "membership_state",
        "client_context_ref",
        "joined_at",
        "left_at",
    ]
    select_exprs: list[str] = []
    for column in target_columns:
        if column in legacy_columns:
            select_exprs.append(column)
        elif column == "membership_state":
            select_exprs.append("'connected'")
        elif column == "client_context_ref":
            select_exprs.append("NULL")
        elif column == "left_at":
            select_exprs.append("NULL")
        else:
            raise RuntimeError(f"legacy room_participants missing required column: {column}")
    conn.execute(
        f"""
        INSERT INTO room_participants ({", ".join(target_columns)})
        SELECT {", ".join(select_exprs)}
        FROM room_participants_legacy
        """
    )
    conn.execute("DROP TABLE room_participants_legacy")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_room_participants_identity ON room_participants(identity_id)"
    )


def _rebuild_table_without_identity_fk(
    conn: sqlite3.Connection,
    *,
    table_name: str,
    create_sql: str,
    target_columns: list[str],
    extra_indexes: list[str] | None = None,
) -> None:
    existing_tables = {
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    if table_name not in existing_tables:
        return
    fks = conn.execute(f"PRAGMA foreign_key_list({table_name})").fetchall()
    if not any(str(row[2]) == "identities" for row in fks):
        return

    conn.execute(f"ALTER TABLE {table_name} RENAME TO {table_name}_legacy")
    conn.execute(create_sql)
    legacy_columns = _table_columns(conn, f"{table_name}_legacy")
    select_exprs: list[str] = []
    for column in target_columns:
        if column in legacy_columns:
            select_exprs.append(column)
        else:
            raise RuntimeError(f"legacy {table_name} missing required column: {column}")
    conn.execute(
        f"""
        INSERT INTO {table_name} ({", ".join(target_columns)})
        SELECT {", ".join(select_exprs)}
        FROM {table_name}_legacy
        """
    )
    conn.execute(f"DROP TABLE {table_name}_legacy")
    for statement in extra_indexes or []:
        conn.execute(statement)


def _artifacts_reference_identities(conn: sqlite3.Connection) -> bool:
    tables = {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    if "artifacts" not in tables:
        return False
    fks = conn.execute("PRAGMA foreign_key_list(artifacts)").fetchall()
    return any(str(row[2]) == "identities" for row in fks)


def _detach_artifact_locks(conn: sqlite3.Connection) -> list[tuple]:
    tables = {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    if "artifact_locks" not in tables:
        return []
    rows = [
        tuple(row)
        for row in conn.execute(
            """
            SELECT artifact_id, locked_by_identity_id, locked_by_participant_id, locked_at, expires_at
            FROM artifact_locks
            """
        ).fetchall()
    ]
    conn.execute("DROP TABLE artifact_locks")
    return rows


def _attach_artifact_locks(conn: sqlite3.Connection, rows: list[tuple]) -> None:
    conn.execute(
        """
        CREATE TABLE artifact_locks (
            artifact_id TEXT PRIMARY KEY REFERENCES artifacts(artifact_id) ON DELETE CASCADE,
            locked_by_identity_id TEXT NOT NULL,
            locked_by_participant_id TEXT NOT NULL,
            locked_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        )
        """
    )
    for row in rows:
        conn.execute(
            """
            INSERT INTO artifact_locks (
                artifact_id, locked_by_identity_id, locked_by_participant_id, locked_at, expires_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            row,
        )


def _rebuild_runtime_identity_fk_tables(conn: sqlite3.Connection) -> None:
    _rebuild_table_without_identity_fk(
        conn,
        table_name="room_messages",
        create_sql="""
        CREATE TABLE room_messages (
            message_id TEXT PRIMARY KEY,
            room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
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
        )
        """,
        target_columns=[
            "message_id",
            "room_id",
            "sender_participant_id",
            "sender_identity_id",
            "sender_display_name",
            "target",
            "message_kind",
            "body",
            "artifact_links_json",
            "auth_proof",
            "timestamp",
            "is_system_authored",
        ],
        extra_indexes=[
            "CREATE INDEX IF NOT EXISTS idx_room_messages_room_time ON room_messages(room_id, timestamp)",
            "CREATE INDEX IF NOT EXISTS idx_room_messages_room_time_id ON room_messages(room_id, timestamp, message_id)"
        ],
    )
    _rebuild_table_without_identity_fk(
        conn,
        table_name="dm_events",
        create_sql="""
        CREATE TABLE dm_events (
            message_id TEXT PRIMARY KEY,
            room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
            sender_participant_id TEXT NOT NULL,
            sender_identity_id TEXT NOT NULL,
            recipient_participant_id TEXT NOT NULL,
            auth_proof TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            body_encrypted TEXT,
            delivery_metadata_json TEXT NOT NULL DEFAULT '{}'
        )
        """,
        target_columns=[
            "message_id",
            "room_id",
            "sender_participant_id",
            "sender_identity_id",
            "recipient_participant_id",
            "auth_proof",
            "timestamp",
            "body_encrypted",
            "delivery_metadata_json",
        ],
        extra_indexes=[
            "CREATE INDEX IF NOT EXISTS idx_dm_events_room_time ON dm_events(room_id, timestamp)"
        ],
    )
    # Dropping the renamed artifacts table cascades into artifact_locks while
    # foreign keys are on. Hold the lock rows, then put them back on the new table.
    held_artifact_locks = _detach_artifact_locks(conn) if _artifacts_reference_identities(conn) else None
    _rebuild_table_without_identity_fk(
        conn,
        table_name="artifacts",
        create_sql="""
        CREATE TABLE artifacts (
            artifact_id TEXT PRIMARY KEY,
            room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
            artifact_kind TEXT NOT NULL,
            title TEXT NOT NULL,
            path TEXT,
            content_hash TEXT,
            created_by_identity_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}'
        )
        """,
        target_columns=[
            "artifact_id",
            "room_id",
            "artifact_kind",
            "title",
            "path",
            "content_hash",
            "created_by_identity_id",
            "created_at",
            "updated_at",
            "metadata_json",
        ],
        extra_indexes=[
            "CREATE INDEX IF NOT EXISTS idx_artifacts_room ON artifacts(room_id)",
        ],
    )
    if held_artifact_locks is not None:
        _attach_artifact_locks(conn, held_artifact_locks)
    _rebuild_table_without_identity_fk(
        conn,
        table_name="rate_limit_events",
        create_sql="""
        CREATE TABLE rate_limit_events (
            identity_id TEXT NOT NULL,
            action_id TEXT NOT NULL,
            room_id TEXT,
            timestamp REAL NOT NULL,
            PRIMARY KEY (identity_id, action_id, timestamp)
        )
        """,
        target_columns=[
            "identity_id",
            "action_id",
            "room_id",
            "timestamp",
        ],
        extra_indexes=[
            "CREATE INDEX IF NOT EXISTS idx_rate_limit_events_identity ON rate_limit_events(identity_id, action_id, timestamp)"
        ],
    )


def _rebuild_node_plugin_role_policies_if_needed(conn: sqlite3.Connection) -> None:
    existing_tables = {
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    if "node_plugin_role_policies" not in existing_tables:
        return
    columns = _table_columns(conn, "node_plugin_role_policies")
    fks = conn.execute("PRAGMA foreign_key_list(node_plugin_role_policies)").fetchall()
    if "group_scope" in columns and not fks:
        return
    conn.execute("ALTER TABLE node_plugin_role_policies RENAME TO node_plugin_role_policies_legacy")
    conn.execute(
        """
        CREATE TABLE node_plugin_role_policies (
            node_id TEXT NOT NULL,
            plugin_id TEXT NOT NULL,
            group_id TEXT NOT NULL,
            group_scope TEXT NOT NULL DEFAULT 'local',
            role_id TEXT NOT NULL,
            access_mode TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (node_id, plugin_id, group_scope, role_id)
        )
        """
    )
    legacy_columns = _table_columns(conn, "node_plugin_role_policies_legacy")
    target_columns = [
        "node_id",
        "plugin_id",
        "group_id",
        "group_scope",
        "role_id",
        "access_mode",
        "updated_at",
    ]
    select_exprs: list[str] = []
    for column in target_columns:
        if column in legacy_columns:
            select_exprs.append(column)
        elif column == "group_scope":
            select_exprs.append("'local'")
        else:
            raise RuntimeError(f"legacy node_plugin_role_policies missing required column: {column}")
    conn.execute(
        f"""
        INSERT INTO node_plugin_role_policies ({", ".join(target_columns)})
        SELECT {", ".join(select_exprs)}
        FROM node_plugin_role_policies_legacy
        """
    )
    conn.execute("DROP TABLE node_plugin_role_policies_legacy")


def _apply_commerce_ledger_cutover(conn: sqlite3.Connection) -> None:
    """Insert opening ledger rows once. Do not assign commerce_accounts.balance."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS commerce_ledger_cutover (
            cutover_id TEXT PRIMARY KEY,
            completed_at TEXT NOT NULL
        )
        """
    )
    done = conn.execute(
        "SELECT 1 FROM commerce_ledger_cutover WHERE cutover_id = 'opening_balances'"
    ).fetchone()
    if done:
        return
    duplicates = conn.execute(
        """
        SELECT owner_identity_id, asset_code, COUNT(*)
        FROM commerce_accounts
        WHERE status = 'active'
        GROUP BY 1, 2
        HAVING COUNT(*) > 1
        """
    ).fetchall()
    if duplicates:
        raise RuntimeError("commerce_duplicate_active_accounts")
    accounts = conn.execute(
        "SELECT account_id, balance FROM commerce_accounts"
    ).fetchall()
    parsed: list[tuple[str, Decimal]] = []
    for account_id, balance in accounts:
        try:
            amount = Decimal(str(balance))
        except Exception as exc:
            raise RuntimeError("commerce_balance_not_decimal") from exc
        if amount < 0:
            raise RuntimeError("commerce_negative_balance")
        parsed.append((str(account_id), amount))
    now = datetime.now(UTC).isoformat()
    for account_id, amount in parsed:
        held_rows = conn.execute(
            """
            SELECT escrow_id, amount
            FROM commerce_escrows
            WHERE from_account_id = ? AND status = 'held'
            """,
            (account_id,),
        ).fetchall()
        held_sum = Decimal("0")
        held_parts: list[tuple[str, Decimal]] = []
        for escrow_id, held_amount in held_rows:
            try:
                part = Decimal(str(held_amount))
            except Exception as exc:
                raise RuntimeError("commerce_balance_not_decimal") from exc
            if part < 0:
                raise RuntimeError("commerce_negative_balance")
            held_sum += part
            held_parts.append((str(escrow_id), part))
        if amount == 0 and held_sum == 0:
            continue
        opening_ref = f"opening:{account_id}"
        already = conn.execute(
            """
            SELECT 1 FROM commerce_ledger_entries
            WHERE related_record_ref = ? AND entry_type = 'credit'
            """,
            (opening_ref,),
        ).fetchone()
        if already:
            continue
        conn.execute(
            """
            INSERT INTO commerce_ledger_entries (
                ledger_entry_id, account_id, entry_type, amount,
                related_record_ref, occurred_at, metadata_json
            ) VALUES (?, ?, 'credit', ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                account_id,
                str(amount + held_sum),
                opening_ref,
                now,
                json.dumps({"reason": "opening_balance"}),
            ),
        )
        for escrow_id, part in held_parts:
            conn.execute(
                """
                INSERT INTO commerce_ledger_entries (
                    ledger_entry_id, account_id, entry_type, amount,
                    related_record_ref, occurred_at, metadata_json
                ) VALUES (?, ?, 'hold_opened', ?, ?, ?, '{}')
                """,
                (str(uuid.uuid4()), account_id, str(part), escrow_id, now),
            )
    conn.execute(
        """
        INSERT INTO commerce_ledger_cutover (cutover_id, completed_at)
        VALUES ('opening_balances', ?)
        """,
        (now,),
    )


def _artifact_room_id_is_nullable(conn: sqlite3.Connection) -> bool:
    for row in conn.execute("PRAGMA table_info(artifacts)").fetchall():
        if str(row[1]) == "room_id":
            return int(row[3]) == 0
    return False


def _rebuild_artifacts_for_scope(conn: sqlite3.Connection) -> None:
    """Room documents stay room documents. Node and parcel documents have no room.

    Renaming artifacts rewrites the lock foreign key onto the legacy name, so the
    lock table is copied aside and created again against the new artifacts table.
    """
    existing_tables = {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    if "artifacts" not in existing_tables:
        return
    columns = _table_columns(conn, "artifacts")
    if "scope" in columns and "parcel_id" in columns and _artifact_room_id_is_nullable(conn):
        return
    previous_foreign_keys = int(conn.execute("PRAGMA foreign_keys").fetchone()[0])
    conn.execute("PRAGMA foreign_keys = OFF")
    lock_rows: list[sqlite3.Row] = []
    if "artifact_locks" in existing_tables:
        lock_rows = list(
            conn.execute(
                """
                SELECT artifact_id, locked_by_identity_id, locked_by_participant_id, locked_at, expires_at
                FROM artifact_locks
                """
            ).fetchall()
        )
        conn.execute("DROP TABLE artifact_locks")
    conn.execute("ALTER TABLE artifacts RENAME TO artifacts_legacy")
    conn.execute(
        """
        CREATE TABLE artifacts (
            artifact_id TEXT PRIMARY KEY,
            scope TEXT NOT NULL DEFAULT 'room',
            room_id TEXT REFERENCES rooms(room_id) ON DELETE CASCADE,
            parcel_id TEXT NOT NULL DEFAULT '',
            artifact_kind TEXT NOT NULL,
            title TEXT NOT NULL,
            path TEXT,
            content_hash TEXT,
            created_by_identity_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            copyable INTEGER NOT NULL DEFAULT 0,
            loc_x REAL,
            loc_y REAL,
            loc_z REAL,
            rot_x REAL,
            rot_y REAL,
            rot_z REAL,
            CHECK (scope IN ('node', 'parcel', 'room')),
            CHECK (
                (scope = 'room' AND room_id IS NOT NULL AND parcel_id = '')
                OR (scope = 'node' AND room_id IS NULL AND parcel_id = '')
                OR (scope = 'parcel' AND room_id IS NULL AND parcel_id != '')
            )
        )
        """
    )
    legacy_columns = _table_columns(conn, "artifacts_legacy")
    scope_expr = "scope" if "scope" in legacy_columns else "'room'"
    parcel_expr = "parcel_id" if "parcel_id" in legacy_columns else "''"
    copyable_expr = "copyable" if "copyable" in legacy_columns else "0"
    conn.execute(
        f"""
        INSERT INTO artifacts (
            artifact_id, scope, room_id, parcel_id, artifact_kind, title, path, content_hash,
            created_by_identity_id, created_at, updated_at, metadata_json, copyable
        )
        SELECT artifact_id, {scope_expr}, room_id, {parcel_expr}, artifact_kind, title, path,
               content_hash, created_by_identity_id, created_at, updated_at, metadata_json,
               {copyable_expr}
        FROM artifacts_legacy
        """
    )
    conn.execute("DROP TABLE artifacts_legacy")
    conn.execute(
        """
        CREATE TABLE artifact_locks (
            artifact_id TEXT PRIMARY KEY REFERENCES artifacts(artifact_id) ON DELETE CASCADE,
            locked_by_identity_id TEXT NOT NULL,
            locked_by_participant_id TEXT NOT NULL,
            locked_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        )
        """
    )
    for row in lock_rows:
        conn.execute(
            """
            INSERT INTO artifact_locks (
                artifact_id, locked_by_identity_id, locked_by_participant_id, locked_at, expires_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                row[0],
                row[1],
                row[2],
                row[3],
                row[4],
            ),
        )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_artifacts_room ON artifacts(room_id)")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_artifacts_scope ON artifacts(scope, parcel_id)"
    )
    conn.execute(f"PRAGMA foreign_keys = {'ON' if previous_foreign_keys else 'OFF'}")


def _ensure_artifact_pose_columns(conn: sqlite3.Connection) -> None:
    """A rezzed artifact stores meters and degrees. An older table gets the columns.

    The scope rebuild already includes them. This covers a table that was already
    scoped and was not rebuilt. A missing artifacts table is left alone.
    """
    tables = {
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    if "artifacts" not in tables:
        return
    columns = _table_columns(conn, "artifacts")
    for name in ("loc_x", "loc_y", "loc_z", "rot_x", "rot_y", "rot_z"):
        if name not in columns:
            conn.execute(f"ALTER TABLE artifacts ADD COLUMN {name} REAL")


def _apply_additive_migrations(conn: sqlite3.Connection) -> None:
    migrations: dict[str, list[tuple[str, str]]] = {
        "identities": [
            ("trust_origin", "TEXT NOT NULL DEFAULT 'local'"),
            ("metadata_json", "TEXT NOT NULL DEFAULT '{}'"),
        ],
        "session_logins": [
            ("session_token", "TEXT NOT NULL DEFAULT ''"),
            ("session_binding_kind", "TEXT NOT NULL DEFAULT 'unknown'"),
            ("status", "TEXT NOT NULL DEFAULT 'active'"),
            ("last_heartbeat_at", "TEXT"),
            ("connection_generation", "INTEGER NOT NULL DEFAULT 1"),
            ("disconnected_generation", "INTEGER"),
        ],
        "nodes": [
            ("metadata_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("last_heartbeat_at", "TEXT"),
        ],
        "groups": [
            ("group_scope", "TEXT NOT NULL DEFAULT 'local'"),
            ("relay_id", "TEXT NOT NULL DEFAULT ''"),
            ("relay_updated_at", "TEXT"),
        ],
        "node_governance": [
            ("governing_group_scope", "TEXT NOT NULL DEFAULT 'local'"),
        ],
        "group_memberships": [
            ("invited_by_identity_id", "TEXT"),
            ("invite_expires_at", "TEXT"),
        ],
        "rooms": [
            ("chat_binding_mode", "TEXT NOT NULL DEFAULT 'room_private'"),
            ("map_visibility", "TEXT NOT NULL DEFAULT 'all'"),
            ("avatar_collision_mode", "TEXT NOT NULL DEFAULT 'avatars_pass_through'"),
            ("entry_policy", "TEXT NOT NULL DEFAULT 'boundary_controlled'"),
            ("wall_thickness", "REAL NOT NULL DEFAULT 0.25"),
            ("min_x", "REAL NOT NULL DEFAULT 0"),
            ("min_y", "REAL NOT NULL DEFAULT 0"),
            ("min_z", "REAL NOT NULL DEFAULT 0"),
            ("max_x", "REAL NOT NULL DEFAULT 10"),
            ("max_y", "REAL NOT NULL DEFAULT 10"),
            ("max_z", "REAL NOT NULL DEFAULT 3"),
            ("boundary_settings_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("metadata_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("walls_locked", "INTEGER NOT NULL DEFAULT 0"),
            ("completed_at", "TEXT"),
            ("archived_at", "TEXT"),
        ],
        "room_participants": [
            ("client_context_ref", "TEXT"),
        ],
        "dm_events": [
            ("body_encrypted", "TEXT"),
            ("delivery_metadata_json", "TEXT NOT NULL DEFAULT '{}'"),
        ],
        "bridge_wraps": [
            ("external_tx_ref", "TEXT"),
            ("signed_tx", "TEXT"),
            ("recent_blockhash", "TEXT"),
        ],
        "bridge_unwraps": [
            ("external_tx_ref", "TEXT"),
            ("signed_tx", "TEXT"),
            ("recent_blockhash", "TEXT"),
        ],
        "parcels": [
            ("min_x", "REAL"),
            ("min_y", "REAL"),
            ("max_x", "REAL"),
            ("max_y", "REAL"),
        ],
        "artifacts": [
            ("copyable", "INTEGER NOT NULL DEFAULT 0"),
        ],
    }
    existing_tables = {
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    if "consent_requests" not in existing_tables:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS consent_requests (
                request_id TEXT PRIMARY KEY,
                request_kind TEXT NOT NULL,
                sender_identity_id TEXT NOT NULL,
                recipient_identity_id TEXT NOT NULL,
                subject_kind TEXT NOT NULL,
                subject_ref TEXT NOT NULL,
                request_state TEXT NOT NULL DEFAULT 'pending',
                whitelist_expires_at TEXT,
                payload_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                responded_at TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_consent_requests_recipient_state ON consent_requests(recipient_identity_id, request_state, updated_at)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_consent_requests_subject_state ON consent_requests(subject_kind, subject_ref, request_state, updated_at)"
        )
    if "friendships" not in existing_tables:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS friendships (
                identity_low_id TEXT NOT NULL,
                identity_high_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_by_identity_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                PRIMARY KEY (identity_low_id, identity_high_id)
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_friendships_identity_low ON friendships(identity_low_id, status, updated_at)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_friendships_identity_high ON friendships(identity_high_id, status, updated_at)"
        )
    if "user_datastreams" not in existing_tables:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_datastreams (
                stream_id TEXT PRIMARY KEY,
                request_id TEXT REFERENCES consent_requests(request_id) ON DELETE SET NULL,
                stream_kind TEXT NOT NULL,
                initiator_identity_id TEXT NOT NULL,
                recipient_identity_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                relay_mode_requested TEXT NOT NULL DEFAULT 'auto',
                plugin_id TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                revoked_at TEXT,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_user_datastreams_identity ON user_datastreams(initiator_identity_id, recipient_identity_id, status, updated_at)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_user_datastreams_request ON user_datastreams(request_id, status)"
        )
    for table_name, columns in migrations.items():
        if table_name not in existing_tables:
            continue
        current_columns = _table_columns(conn, table_name)
        for column_name, column_sql in columns:
            if column_name in current_columns:
                continue
            conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_sql}")
    _rebuild_room_participants_if_needed(conn)
    _rebuild_runtime_identity_fk_tables(conn)
    _rebuild_artifacts_for_scope(conn)
    _ensure_artifact_pose_columns(conn)
    _rebuild_node_plugin_role_policies_if_needed(conn)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS parcels (
            parcel_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            created_by_identity_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            min_x REAL,
            min_y REAL,
            max_x REAL,
            max_y REAL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_message_reach (
            message_id TEXT PRIMARY KEY,
            chat_mode TEXT NOT NULL,
            parcel_id TEXT NOT NULL DEFAULT '',
            x REAL,
            y REAL,
            z REAL,
            emit_public INTEGER NOT NULL DEFAULT 1
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_consent_requests_recipient_state ON consent_requests(recipient_identity_id, request_state, updated_at)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_consent_requests_subject_state ON consent_requests(subject_kind, subject_ref, request_state, updated_at)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_friendships_identity_low ON friendships(identity_low_id, status, updated_at)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_friendships_identity_high ON friendships(identity_high_id, status, updated_at)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_user_datastreams_identity ON user_datastreams(initiator_identity_id, recipient_identity_id, status, updated_at)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_user_datastreams_request ON user_datastreams(request_id, status)"
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS presence_validation_reports (
            report_id TEXT PRIMARY KEY,
            reported_by_identity_id TEXT NOT NULL,
            reported_by_participant_id TEXT NOT NULL,
            viewer_visibility_mode TEXT NOT NULL DEFAULT 'participant',
            mismatch_kind TEXT NOT NULL,
            node_presence_nonce TEXT NOT NULL DEFAULT '',
            node_presence_hash TEXT NOT NULL DEFAULT '',
            locally_computed_presence_nonce TEXT NOT NULL DEFAULT '',
            locally_computed_presence_hash TEXT NOT NULL DEFAULT '',
            participant_count INTEGER NOT NULL DEFAULT 0,
            grace_window_ms INTEGER NOT NULL DEFAULT 0,
            details_json TEXT NOT NULL DEFAULT '{}',
            report_state TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_presence_validation_reports_created
        ON presence_validation_reports(created_at DESC)
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_presence_validation_reports_reporter
        ON presence_validation_reports(reported_by_identity_id, created_at DESC)
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS node_presence_witness_receipts (
            receipt_id TEXT PRIMARY KEY,
            witness_identity_id TEXT NOT NULL,
            witness_participant_id TEXT NOT NULL,
            viewer_visibility_mode TEXT NOT NULL DEFAULT 'participant',
            presence_nonce TEXT NOT NULL,
            presence_hash TEXT NOT NULL,
            participant_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_node_presence_witness_unique
        ON node_presence_witness_receipts(witness_participant_id, presence_nonce, presence_hash)
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_node_presence_witness_lookup
        ON node_presence_witness_receipts(presence_nonce, presence_hash, created_at DESC)
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS artifact_permission_grants (
            grant_id TEXT PRIMARY KEY,
            artifact_id TEXT NOT NULL DEFAULT '',
            action TEXT NOT NULL,
            subject_kind TEXT NOT NULL,
            subject_id TEXT NOT NULL,
            granted_by_identity_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (artifact_id, action, subject_kind, subject_id)
        )
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_artifact_permission_grants_lookup
        ON artifact_permission_grants(artifact_id, action)
        """
    )
    for statement in (
        "CREATE INDEX IF NOT EXISTS idx_artifacts_room ON artifacts(room_id)",
        "CREATE INDEX IF NOT EXISTS idx_room_join_requests_room ON room_join_requests(room_id)",
        "CREATE INDEX IF NOT EXISTS idx_object_channel_events_room ON object_channel_events(room_id)",
        "CREATE INDEX IF NOT EXISTS idx_portal_traversal_source_room ON portal_traversal_events(source_room_id)",
        "CREATE INDEX IF NOT EXISTS idx_portal_traversal_destination_room ON portal_traversal_events(destination_room_id)",
        "CREATE INDEX IF NOT EXISTS idx_groups_default_room ON groups(default_room_id)",
    ):
        conn.execute(statement)
    for statement in (
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_wraps_tx
        ON bridge_wraps(external_tx_ref)
        WHERE external_tx_ref IS NOT NULL
        """,
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_unwraps_tx
        ON bridge_unwraps(external_tx_ref)
        WHERE external_tx_ref IS NOT NULL
        """,
    ):
        if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            ("bridge_wraps" if "bridge_wraps" in statement else "bridge_unwraps",),
        ).fetchone():
            conn.execute(statement)
    _apply_commerce_ledger_cutover(conn)


def initialize_sqlite(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(schema_sql())
        _apply_additive_migrations(conn)
        conn.commit()


def initialize_from_config(config_path: str | Path) -> SprawlPaths:
    config = load_config(config_path)
    paths = resolve_paths(config, config_path=config_path)
    ensure_home(paths)
    initialize_sqlite(paths.registry_db)
    initialize_sqlite(paths.runtime_db)
    return paths


if __name__ == "__main__":
    example = _repo_dir() / "sprawl_config.example.toml"
    paths = initialize_from_config(example)
    print(f"Initialized SPRAWL_HOME at {paths.sprawl_home}")
