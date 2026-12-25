from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_runtime():
    sys.path.insert(0, str(REPO_ROOT / "src"))
    path = REPO_ROOT / "src" / "sprawl_node_runtime.py"
    spec = importlib.util.spec_from_file_location("sprawl_node_runtime_lifecycle", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_config(tmp_path: Path) -> Path:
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
                "",
                "[logging]",
                "archive_completed_rooms = true",
                "log_public_chat = true",
                "log_private_dm_bodies = false",
                "",
                "[capabilities]",
                "room_relay = true",
                "artifact_store = true",
                "directory_advertise = true",
                "",
                "[registry]",
                'mode = "local_only"',
                'canonical_registry_url = "http://127.0.0.1:9002"',
                'owner_identity_id = ""',
                "",
                "[rate_limit]",
                "per_minute = 120",
                "window_seconds = 60",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return config_path


def test_close_lets_a_new_runtime_open_the_same_node(tmp_path: Path) -> None:
    runtime_mod = _load_runtime()
    config_path = _write_config(tmp_path)
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    with runtime._connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT 1").fetchone()[0] == 1
    runtime.close()
    with pytest.raises(RuntimeError, match="runtime_closed"):
        runtime._connect(runtime.paths.runtime_db)
    again = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    with again._connect(again.paths.runtime_db) as conn:
        assert conn.execute("SELECT 1").fetchone()[0] == 1
    again.close()


def test_node_health_returns_while_maintenance_runs_on_the_scheduler(tmp_path: Path) -> None:
    import threading

    from fastapi.testclient import TestClient

    sys.path.insert(0, str(REPO_ROOT / "src"))
    import sprawl_node_api as api_mod

    config_path = _write_config(tmp_path)
    config_path.write_text(
        config_path.read_text() + "\n[retention]\nmaintenance_interval_seconds = 3600\n",
        encoding="utf-8",
    )
    app = api_mod.create_app(config_path)
    runtime = app.state.runtime
    runtime._last_maintenance_at = 0.0
    entered = threading.Event()
    release = threading.Event()
    callers: list[int] = []

    def _slow() -> None:
        callers.append(threading.get_ident())
        entered.set()
        assert release.wait(timeout=5)

    runtime._advance_participant_movements = _slow  # type: ignore[method-assign]
    finished = threading.Event()
    statuses: list[int] = []

    def _call(client: TestClient) -> None:
        response = client.get("/health")
        statuses.append(response.status_code)
        finished.set()

    try:
        with TestClient(app) as client:
            request_thread = threading.Thread(target=_call, args=(client,))
            request_thread.start()
            assert entered.wait(timeout=2)
            assert finished.wait(timeout=1)
            assert statuses == [200]
            assert runtime._maintenance_thread is not None
            assert callers == [runtime._maintenance_thread.ident]
            release.set()
            request_thread.join(timeout=2)
        assert runtime._maintenance_thread is not None
        assert not runtime._maintenance_thread.is_alive()
    finally:
        release.set()
        runtime.stop_maintenance_scheduler(timeout=2)
        runtime.close()


def test_node_maintenance_scheduler_stop_waits_for_the_current_run(tmp_path: Path) -> None:
    import threading

    runtime_mod = _load_runtime()
    config_path = _write_config(tmp_path)
    config_path.write_text(
        config_path.read_text() + "\n[retention]\nmaintenance_interval_seconds = 3600\n",
        encoding="utf-8",
    )
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config_path)
    entered = threading.Event()
    release = threading.Event()

    def _slow() -> None:
        entered.set()
        assert release.wait(timeout=5)

    runtime._advance_participant_movements = _slow  # type: ignore[method-assign]
    runtime._last_maintenance_at = 0.0
    runtime.start_maintenance_scheduler()
    runtime._maintenance_wake.set()
    try:
        assert entered.wait(timeout=2)
        assert runtime.stop_maintenance_scheduler(timeout=0.2) is False
        assert runtime._maintenance_thread is not None
        assert runtime._maintenance_thread.is_alive()
        release.set()
        assert runtime.stop_maintenance_scheduler(timeout=2) is True
        assert not runtime._maintenance_thread.is_alive()
        runtime.note_maintenance_due()
        assert not runtime._maintenance_thread.is_alive()
    finally:
        release.set()
        runtime.stop_maintenance_scheduler(timeout=2)
        runtime.close()


def test_archived_room_delete_uses_child_room_indexes(tmp_path: Path) -> None:
    runtime_mod = _load_runtime()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    expected = {
        "idx_artifacts_room",
        "idx_room_join_requests_room",
        "idx_object_channel_events_room",
        "idx_portal_traversal_source_room",
        "idx_portal_traversal_destination_room",
        "idx_groups_default_room",
    }
    try:
        with runtime._connect(runtime.paths.runtime_db) as conn:
            names = {
                str(row[0])
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
            }
            plan = " ".join(
                str(row[3])
                for row in conn.execute(
                    "EXPLAIN QUERY PLAN DELETE FROM rooms WHERE room_id = ?",
                    ("missing",),
                )
            )
        assert expected <= names
        for name in expected:
            assert name in plan
    finally:
        runtime.close()


def test_archived_room_cleanup_keeps_the_rest_for_the_next_run(tmp_path: Path) -> None:
    runtime_mod = _load_runtime()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    old = "2000-01-01T00:00:00+00:00"
    batch = runtime_mod.ARCHIVED_ROOM_CLEANUP_BATCH
    total = batch + 3
    try:
        with runtime._connect(runtime.paths.runtime_db) as conn:
            conn.executemany(
                """
                INSERT INTO rooms (
                    room_id, title, purpose, status, completion_rule, retry_policy,
                    privacy_mode, created_at, archived_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (f"old-{i}", "t", "p", "archived", "manual", "none", "private", old, old)
                    for i in range(total)
                ],
            )
            conn.execute(
                """
                INSERT INTO rooms (
                    room_id, title, purpose, status, completion_rule, retry_policy,
                    privacy_mode, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ("live-room", "t", "p", "active", "manual", "none", "private", "2026-09-01T00:00:00+00:00"),
            )
            conn.commit()
        runtime._cleanup_archived_rooms()
        with runtime._connect(runtime.paths.runtime_db) as conn:
            remaining = conn.execute(
                "SELECT COUNT(*) FROM rooms WHERE room_id LIKE 'old-%'"
            ).fetchone()[0]
            live = conn.execute(
                "SELECT COUNT(*) FROM rooms WHERE room_id = 'live-room'"
            ).fetchone()[0]
        assert remaining == 3
        assert live == 1
    finally:
        runtime.close()


@pytest.mark.parametrize("custom", [True, False])
def test_public_implementation(tmp_path, monkeypatch, custom):
    from fastapi.testclient import TestClient
    monkeypatch.syspath_prepend(str(REPO_ROOT))
    import sprawl_node_api

    path = _write_config(tmp_path)
    expected = dict(kind="official", name="APIS Official", version="0.1.0",
                    description="Official APIS-AI Cyberspace node · https://github.com/APIS-AI/cyberspace-node")
    if custom:
        import sprawl_node_runtime
        expected = dict(kind="custom", name="Orchid", version="2.1-rc1", description="Garden server")
        monkeypatch.setattr(sprawl_node_runtime, "IMPLEMENTATION", expected.copy())
    app = sprawl_node_api.create_app(path)
    runtime = app.state.runtime
    with TestClient(app) as client:
        assert (app.title, app.version) == (expected["name"], expected["version"])
        manifest_node = client.get("/manifest").json()["node"]
        assert manifest_node["description"] == "test"
        audit = client.get("/node/default_entry_target").json()["item"]
        assert audit["implementation"] == expected
        assert audit["node_id"] == manifest_node["node_id"]
        for info in (client.get("/health").json(), manifest_node):
            assert info["implementation"] == expected
            assert info["display_name"] == "Test Node"
        monkeypatch.setattr(runtime, "_registry_backed_enabled", lambda: True)
        monkeypatch.setattr(runtime, "_registry_request", lambda path, **kw: kw["body"])
        import base64
        import json
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        import sprawl_node_runtime as node_runtime

        key = Ed25519PrivateKey.generate()
        monkeypatch.setattr(node_runtime._SNAPSHOT, "load_signing_key", lambda path: key)
        body = runtime._heartbeat_registry_node_presence()
        assert body["metadata"]["implementation"] == expected
        signature = base64.b64decode(body.pop("auth_signature"))
        message = json.dumps({"action": "node.presence.heartbeat",
                              "claims": dict(body, node_id=runtime.config.node_id)},
                             sort_keys=True, separators=(",", ":"))
        key.public_key().verify(signature, message.encode())


def test_owner_cannot_override_implementation(tmp_path):
    fields = 'name="Fork"\nversion="1"'
    path = _write_config(tmp_path)
    path.write_text(path.read_text() + "\n[implementation]\n" + fields)
    with pytest.raises(ValueError, match="implementation"):
        _load_runtime().load_node_config(path)


def test_startup_and_idle_node_reports(tmp_path, monkeypatch):
    mod = _load_runtime()
    path = _write_config(tmp_path)
    path.write_text(path.read_text().replace('mode = "local_only"', 'mode = "canonical"') +
                    '\n[retention]\nmaintenance_interval_seconds = 3600\n')
    import secrets

    key_path = tmp_path / "sprawl_home" / "keys" / "node.key"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_bytes(secrets.token_bytes(32))
    key_path.chmod(0o600)
    reports = []
    monkeypatch.setattr(mod.SprawlNodeRuntime, "_registry_backed_enabled", lambda self: True)
    def request(self, url, **kwargs):
        if url.endswith("/heartbeat"):
            reports.append(kwargs["body"]["metadata"])
    monkeypatch.setattr(mod.SprawlNodeRuntime, "_registry_request", request)
    runtime = mod.SprawlNodeRuntime.from_config(path)
    try:
        assert len(reports) == 1
        assert reports[0]["description"] == "test"
        assert reports[0]["implementation"] == runtime.config.implementation
        last = runtime._last_maintenance_at
        runtime.run_maintenance()
        assert len(reports) == 1
        runtime._next_presence_at = 0
        runtime.run_maintenance()
        assert len(reports) == 2 and runtime._last_maintenance_at == last
    finally:
        runtime.close()
