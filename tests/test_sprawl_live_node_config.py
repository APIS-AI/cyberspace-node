"""A node-config claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_node_config as live  # noqa: E402
import sprawl_node_config as config_check  # noqa: E402


COLUMNS = [
    "kind",
    "public_access_mode",
    "relay_mode",
    "private_key_path_named",
    "applied",
    "readable",
]

DIRECT_NONE = ("node_config", "direct", "none", 1, 0, 1)
DIRECT_COMM = ("node_config", "direct", "comm", 1, 0, 1)
DISABLED_COMM = ("node_config", "disabled", "comm", 1, 0, 1)
DISABLED_NONE = ("node_config", "disabled", "none", 1, 0, 1)
RELAY_COMM = ("node_config", "relay_only", "comm", 1, 0, 1)
RELAY_NONE = ("node_config", "relay_only", "none", 1, 0, 1)

_FIELDS = {
    "node_id": "node-config-id-secret",
    "display_name": "node-config-display-secret",
    "description": "node-config-description-secret",
    "endpoint": "wss://node-config-endpoint-secret.example/sprawl",
    "default_entry_target": "node-config-entry-secret",
    "anonymity_policy": "node-config-policy-secret",
    "headless": False,
    "public_access_mode": "direct",
    "relay_mode": "none",
    "sprawl_home": "/obs/node-config-home-secret",
    "registry_db": "/obs/node-config-registry-secret.sqlite",
    "runtime_db": "/obs/node-config-runtime-secret.sqlite",
    "logs_dir": "/obs/node-config-logs-secret",
    "rooms_dir": "/obs/node-config-rooms-secret",
    "node_private_key": "/obs/node-config-private-key-secret",
    "node_public_key": "/obs/node-config-public-key-secret",
    "archive_completed_rooms": False,
    "log_public_chat": True,
    "log_private_dm_bodies": False,
    "room_relay": False,
    "artifact_store": False,
    "directory_advertise": True,
    "registry_mode": "node-config-mode-secret",
    "canonical_registry_url": "https://node-config-registry-url-secret.example",
    "directory_validation_cache_ttl_seconds": 60,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-node-config-")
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


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields = dict(_FIELDS)
    fields.update(overrides)
    return live.store_node_config(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, public_access_mode, relay_mode,
                private_key_path_named, applied, readable
            FROM live_node_config
            ORDER BY public_access_mode, relay_mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except config_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], access: str, relay: str) -> None:
    assert result == {
        "kind": "node_config",
        "readable": True,
        "stored": False,
        "applied": False,
        "public_access_mode": access,
        "relay_mode": relay,
        "private_key_path_named": True,
    }
    assert "node_id" not in result
    assert "endpoint" not in result
    assert "node_private_key" not in result
    assert "canonical_registry_url" not in result
    assert "sprawl_home" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "node-config-id-secret" not in rendered
    assert "node-config-endpoint-secret" not in rendered
    assert "node-config-private-key-secret" not in rendered
    assert "node-config-registry-url-secret" not in rendered
    assert "node-config-home-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "node-config-id-secret" not in dumped
    assert "node-config-display-secret" not in dumped
    assert "node-config-description-secret" not in dumped
    assert "node-config-endpoint-secret" not in dumped
    assert "node-config-entry-secret" not in dumped
    assert "node-config-policy-secret" not in dumped
    assert "node-config-home-secret" not in dumped
    assert "node-config-registry-secret" not in dumped
    assert "node-config-runtime-secret" not in dumped
    assert "node-config-logs-secret" not in dumped
    assert "node-config-rooms-secret" not in dumped
    assert "node-config-private-key-secret" not in dumped
    assert "node-config-public-key-secret" not in dumped
    assert "node-config-mode-secret" not in dumped
    assert "node-config-registry-url-secret" not in dumped
    assert "node-config-id-again" not in dumped
    assert "node_id" not in dumped
    assert "display_name" not in dumped
    assert "endpoint" not in dumped
    assert "default_entry_target" not in dumped
    assert "anonymity_policy" not in dumped
    assert "sprawl_home" not in dumped
    assert "registry_db" not in dumped
    assert "runtime_db" not in dumped
    assert "logs_dir" not in dumped
    assert "rooms_dir" not in dumped
    assert "node_private_key" not in dumped
    assert "node_public_key" not in dumped
    assert "canonical_registry_url" not in dumped
    assert "log_private_dm_bodies" not in dumped
    assert "directory_validation" not in dumped
    assert "registry_mode" not in dumped
    assert "headless" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_home_layout" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_modes_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "direct", "none")
    assert _tables(conn) == ["live_node_config"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_node_config)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "endpoint" not in lowered
        assert "display" not in lowered
        assert "description" not in lowered
        assert "anonymity" not in lowered
        assert "ttl" not in lowered
        assert "url" not in lowered
        assert "sprawl" not in lowered
        assert "node_id" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        node_id="node-config-id-again",
        endpoint="wss://node-config-endpoint-again.example/sprawl",
        node_private_key="/obs/node-config-private-key-again",
        directory_validation_cache_ttl_seconds=0,
        headless=True,
    )
    _quiet(again, "direct", "none")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    direct_comm = _store(
        conn,
        public_access_mode="direct",
        relay_mode="comm",
    )
    _quiet(direct_comm, "direct", "comm")
    disabled_comm = _store(
        conn,
        public_access_mode="disabled",
        relay_mode="comm",
    )
    _quiet(disabled_comm, "disabled", "comm")
    disabled_none = _store(
        conn,
        public_access_mode="disabled",
        relay_mode="none",
    )
    _quiet(disabled_none, "disabled", "none")
    relay_comm = _store(
        conn,
        public_access_mode="relay_only",
        relay_mode="comm",
        headless=True,
        directory_validation_cache_ttl_seconds=0,
    )
    _quiet(relay_comm, "relay_only", "comm")
    relay_none = _store(
        conn,
        public_access_mode="relay_only",
        relay_mode="none",
    )
    _quiet(relay_none, "relay_only", "none")
    before = _dump(conn)
    changes = conn.total_changes
    for access, relay in (
        ("direct", "none"),
        ("direct", "comm"),
        ("disabled", "comm"),
        ("disabled", "none"),
        ("relay_only", "comm"),
        ("relay_only", "none"),
    ):
        repeated = _store(
            conn,
            public_access_mode=access,
            relay_mode=relay,
            node_id="node-config-id-again",
        )
        _quiet(repeated, access, relay)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_field", node_id="")
    _refuses(conn, "bad_field", display_name=None)
    _refuses(conn, "bad_field", endpoint="")
    _refuses(conn, "bad_field", node_private_key="")
    _refuses(conn, "bad_field", canonical_registry_url="")
    _refuses(conn, "bad_field", headless="yes")
    _refuses(conn, "bad_field", directory_advertise=1)
    _refuses(conn, "bad_access_mode", public_access_mode="public")
    _refuses(conn, "bad_access_mode", public_access_mode="")
    _refuses(conn, "bad_access_mode", public_access_mode=None)
    _refuses(conn, "bad_relay_mode", relay_mode="full")
    _refuses(conn, "bad_relay_mode", relay_mode="")
    _refuses(conn, "bad_relay_mode", relay_mode=None)
    _refuses(conn, "dm_body", log_private_dm_bodies=True)
    _refuses(conn, "dm_body", log_private_dm_bodies=1)
    _refuses(conn, "dm_body", log_private_dm_bodies=None)
    _refuses(conn, "bad_ttl", directory_validation_cache_ttl_seconds=-1)
    _refuses(conn, "bad_ttl", directory_validation_cache_ttl_seconds=True)
    _refuses(conn, "bad_ttl", directory_validation_cache_ttl_seconds="60")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        DIRECT_COMM,
        DIRECT_NONE,
        DISABLED_COMM,
        DISABLED_NONE,
        RELAY_COMM,
        RELAY_NONE,
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_node_config" in dumped
    assert "direct" in dumped
    assert "relay_only" in dumped
    assert "disabled" in dumped
    assert "comm" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_field", {"node_id": ""}),
        ("bad_field", {"display_name": None}),
        ("bad_field", {"description": 1}),
        ("bad_field", {"endpoint": ""}),
        ("bad_field", {"default_entry_target": ""}),
        ("bad_field", {"anonymity_policy": ""}),
        ("bad_field", {"sprawl_home": ""}),
        ("bad_field", {"registry_db": ""}),
        ("bad_field", {"runtime_db": ""}),
        ("bad_field", {"logs_dir": ""}),
        ("bad_field", {"rooms_dir": ""}),
        ("bad_field", {"node_private_key": ""}),
        ("bad_field", {"node_public_key": ""}),
        ("bad_field", {"registry_mode": ""}),
        ("bad_field", {"canonical_registry_url": ""}),
        ("bad_field", {"headless": "yes"}),
        ("bad_field", {"archive_completed_rooms": 1}),
        ("bad_field", {"log_public_chat": None}),
        ("bad_field", {"room_relay": "on"}),
        ("bad_field", {"artifact_store": 0}),
        ("bad_field", {"directory_advertise": "true"}),
        ("bad_access_mode", {"public_access_mode": "public"}),
        ("bad_access_mode", {"public_access_mode": ""}),
        ("bad_access_mode", {"public_access_mode": None}),
        ("bad_relay_mode", {"relay_mode": "full"}),
        ("bad_relay_mode", {"relay_mode": ""}),
        ("bad_relay_mode", {"relay_mode": None}),
        ("dm_body", {"log_private_dm_bodies": True}),
        ("dm_body", {"log_private_dm_bodies": 1}),
        ("dm_body", {"log_private_dm_bodies": None}),
        ("bad_ttl", {"directory_validation_cache_ttl_seconds": -1}),
        ("bad_ttl", {"directory_validation_cache_ttl_seconds": True}),
        ("bad_ttl", {"directory_validation_cache_ttl_seconds": False}),
        ("bad_ttl", {"directory_validation_cache_ttl_seconds": 1.0}),
        ("bad_ttl", {"directory_validation_cache_ttl_seconds": "60"}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 0}),
        ("dishonest_claim", {"routes_sol": "no"}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_field", node_id="")
    _refuses(conn, "bad_access_mode", public_access_mode="public")
    _refuses(conn, "dm_body", log_private_dm_bodies=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_node_config").fetchone()[0]
    assert count == 0
    assert "node-config-id-secret" not in before
    assert "node-config-private-key-secret" not in before


def test_a_result_that_is_not_the_config_writes_nothing() -> None:
    original = live.check_node_config
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "config"
        return result

    live.check_node_config = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_node_config = original
    assert created["kind"] == "config"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_node_config = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_node_config = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_an_applied_result_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def applied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["applied"] = True
        return result

    live.check_node_config = applied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_an_unnamed_private_key_path_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["private_key_path_named"] = False
        return result

    live.check_node_config = unnamed
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_a_missing_access_mode_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["public_access_mode"]
        return result

    live.check_node_config = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_an_access_mode_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["public_access_mode"] = 1
        return result

    live.check_node_config = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_an_unknown_access_mode_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def unknown(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["public_access_mode"] = "public"
        return result

    live.check_node_config = unknown
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_a_missing_relay_mode_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["relay_mode"]
        return result

    live.check_node_config = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_a_relay_mode_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["relay_mode"] = 1
        return result

    live.check_node_config = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_an_unknown_relay_mode_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def unknown(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["relay_mode"] = "full"
        return result

    live.check_node_config = unknown
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_a_missing_applied_bit_writes_nothing() -> None:
    original = live.check_node_config
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["applied"]
        return result

    live.check_node_config = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_config = original
    assert "applied" not in created
    assert _tables(conn) == []


def test_an_applied_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_config
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["applied"] = "yes"
        return result

    live.check_node_config = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_config = original
    assert created["applied"] == "yes"
    assert _tables(conn) == []


def test_a_missing_named_bit_writes_nothing() -> None:
    original = live.check_node_config
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["private_key_path_named"]
        return result

    live.check_node_config = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_config = original
    assert "private_key_path_named" not in created
    assert _tables(conn) == []


def test_a_named_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_config
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["private_key_path_named"] = "yes"
        return result

    live.check_node_config = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_config = original
    assert created["private_key_path_named"] == "yes"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_node_config
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_node_config = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_config = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_node_config
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_node_config = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_config = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_config
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_node_config = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_config = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_node_config
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_node_config = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_config = original
    assert _tables(conn) == []


def test_a_different_applied_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_config (
            kind, public_access_mode, relay_mode, private_key_path_named,
            applied, readable
        ) VALUES ('node_config', 'direct', 'none', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("node_config", "direct", "none", 1, 1, 1)]
    created = _store(conn, public_access_mode="relay_only", relay_mode="comm")
    _quiet(created, "relay_only", "comm")
    assert _rows(conn) == [
        ("node_config", "direct", "none", 1, 1, 1),
        RELAY_COMM,
    ]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_config (
            kind, public_access_mode, relay_mode, private_key_path_named,
            applied, readable
        ) VALUES ('node_config', 'direct', 'none', 1, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("node_config", "direct", "none", 1, 0, 0)]


def test_a_different_named_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_config (
            kind, public_access_mode, relay_mode, private_key_path_named,
            applied, readable
        ) VALUES ('node_config', 'direct', 'none', 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("node_config", "direct", "none", 0, 0, 1)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_node_config
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_id"] = "node-config-id-secret"
        result["endpoint"] = "wss://node-config-endpoint-secret.example/sprawl"
        result["node_private_key"] = "/obs/node-config-private-key-secret"
        result["canonical_registry_url"] = (
            "https://node-config-registry-url-secret.example"
        )
        result["sprawl_home"] = "/obs/node-config-home-secret"
        result["log_private_dm_bodies"] = True
        return result

    live.check_node_config = leaked
    try:
        created = _store(conn)
    finally:
        live.check_node_config = original
    assert created["kind"] == "node_config"
    assert created["public_access_mode"] == "direct"
    assert created["relay_mode"] == "none"
    assert created["private_key_path_named"] is True
    assert created["applied"] is False
    assert created["readable"] is True
    assert _rows(conn) == [DIRECT_NONE]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_node_config SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_node_config")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [DIRECT_NONE]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_config(  # type: ignore[misc]
            conn,
            "node-config-id-secret",
            "node-config-display-secret",
            "node-config-description-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
