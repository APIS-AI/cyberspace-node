from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

NODE_DIR = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _reader():
    return _load("sprawl_published_sanction", NODE_DIR / "src" / "sprawl_published_sanction.py")


def _writer():
    return _load(
        "sprawl_canonical_sanctions",
        NODE_DIR.parent / "identity" / "sprawl_canonical_sanctions.py",
    )


NOW = "2026-10-12T12:00:00+00:00"
APPROVED = "2026-10-03T00:00:00+00:00"


def _issue(writer, conn, **kwargs):
    payload = {
        "sanction_id": kwargs["sanction_id"],
        "subject_identity_id": kwargs.get("subject_identity_id", "alice"),
        "solana_address": kwargs.get("solana_address"),
        "scope": kwargs["scope"],
        "allowlist_id": kwargs.get("allowlist_id"),
        "destinations": kwargs.get("destinations"),
        "freeze_wrapped_token": False,
        "reason": "recorded",
        "approver_id": "judge-1",
        "approved_at": APPROVED,
        "expires_at": kwargs.get("expires_at"),
    }
    writer.record_sanction(conn, **payload)


def _answers(module, conn):
    return {
        "bridge": module.bridge_frozen(conn, "alice", now=NOW),
        "transfer": module.transfer_frozen(conn, "alice", now=NOW),
        "banned": module.wallet_banned(conn, "BannedAddr", now=NOW),
        "shop": module.destination_allowed(conn, "alice", "shop", now=NOW),
        "other": module.destination_allowed(conn, "alice", "other", now=NOW),
        "blank": module.destination_allowed(conn, "", "shop", now=NOW),
    }


def test_the_reader_does_not_load_the_identity_tree_or_write() -> None:
    source = (NODE_DIR / "src" / "sprawl_published_sanction.py").read_text()
    runtime = (NODE_DIR / "src" / "sprawl_node_runtime.py").read_text()
    assert "identity/" not in source
    assert "CREATE TABLE" not in source
    assert "INSERT" not in source
    assert "record_sanction" not in source
    assert 'identity" / "sprawl_canonical_sanctions.py"' not in runtime
    reader = _reader()
    assert not hasattr(reader, "record_sanction")
    assert not hasattr(reader, "ensure_schema")
    assert not hasattr(reader, "lift_sanction")


def test_a_missing_table_is_not_a_sanction_and_is_not_created() -> None:
    reader = _reader()
    conn = sqlite3.connect(":memory:")
    before = conn.total_changes
    assert reader.bridge_frozen(conn, "alice", now="not-a-time") is False
    assert reader.transfer_frozen(conn, "alice", now=NOW) is False
    assert reader.wallet_banned(conn, "BannedAddr", now=NOW) is False
    assert reader.wallet_banned(conn, "  ", now=NOW) is False
    assert reader.destination_allowed(conn, "alice", "shop", now=NOW) is True
    assert reader.destination_allowed(conn, "", "shop", now=NOW) is True
    names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master")}
    assert "canonical_sanctions" not in names
    assert conn.total_changes == before


def test_the_reader_matches_the_identity_record(tmp_path: Path) -> None:
    reader = _reader()
    writer = _writer()
    path = tmp_path / "registry.sqlite"

    def fresh() -> sqlite3.Connection:
        if path.exists():
            path.unlink()
        return sqlite3.connect(path)

    cases = [
        {"sanction_id": "bridge", "scope": "bridge_freeze"},
        {"sanction_id": "transfer", "scope": "transfer_freeze"},
        {
            "sanction_id": "ban",
            "scope": "wallet_ban",
            "subject_identity_id": None,
            "solana_address": "BannedAddr",
        },
        {
            "sanction_id": "empty",
            "scope": "restricted_destinations",
            "allowlist_id": "list-empty",
            "destinations": [],
        },
        {
            "sanction_id": "listed",
            "scope": "restricted_destinations",
            "allowlist_id": "list-shop",
            "destinations": ["shop"],
        },
        {
            "sanction_id": "stale",
            "scope": "bridge_freeze",
            "expires_at": "2026-10-01T00:00:00+00:00",
        },
        {
            "sanction_id": "other",
            "scope": "transfer_freeze",
            "subject_identity_id": "carol",
        },
    ]
    for case in cases:
        conn = fresh()
        _issue(writer, conn, **case)
        assert _answers(reader, conn) == _answers(writer, conn)
        conn.close()

    conn = fresh()
    _issue(writer, conn, sanction_id="bridge-live", scope="bridge_freeze")
    writer.lift_sanction(
        conn,
        sanction_id="bridge-lift",
        lifts_sanction_id="bridge-live",
        approver_id="judge-1",
        reason="lifted",
        approved_at="2026-10-04T00:00:00+00:00",
    )
    opened = _answers(reader, conn)
    assert opened == _answers(writer, conn)
    assert opened["bridge"] is False
    try:
        reader.bridge_frozen(conn, "alice", now="not-a-time")
    except reader.SanctionReadError as exc:
        assert exc.code == "invalid_time"
    else:
        raise AssertionError("invalid_time")
    try:
        writer.bridge_frozen(conn, "alice", now="not-a-time")
    except writer.SanctionError as exc:
        assert exc.code == "invalid_time"
    else:
        raise AssertionError("invalid_time")
    names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "canonical_sanctions" in names
