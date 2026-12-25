from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_governance as gov  # noqa: E402
import sprawl_live_item_governance as live  # noqa: E402


ITEM = "item-1"
COLUMNS = [
    "item_id",
    "actor_role",
    "lifecycle",
    "prior_lifecycle",
    "reason",
    "authority_ref",
    "imposer_role",
    "record_state",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-governance-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _suspend(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "item_id": ITEM,
        "actor_role": "owner",
        "action": "inspect",
    }
    body.update(overrides)
    return live.store_suspend(conn, **body)


def _quarantine(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "item_id": ITEM,
        "actor_role": "node_operator",
        "reason": "contraband",
        "authority_ref": "auth-1",
    }
    body.update(overrides)
    return live.store_quarantine(conn, **body)


def _clear(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "item_id": ITEM,
        "from_lifecycle": "suspended",
        "to_lifecycle": "active",
        "imposer_role": "owner",
        "actor_role": "owner",
        "dispute_resolved": False,
    }
    body.update(overrides)
    return live.store_clear(conn, **body)


def _destroy(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "item_id": ITEM,
        "actor_role": "owner",
        "reason": "owner_request",
        "lifecycle": "active",
    }
    body.update(overrides)
    return live.store_destroy(conn, **body)


def _row(conn: sqlite3.Connection, item_id: str = ITEM) -> tuple:
    found = conn.execute(
        """
        SELECT item_id, actor_role, lifecycle, prior_lifecycle, reason,
               authority_ref, imposer_role, record_state
        FROM live_item_governance
        WHERE item_id = ?
        """,
        (item_id,),
    ).fetchone()
    assert found is not None
    return found


def _refuses(conn: sqlite3.Connection, call, code: str, **overrides: object) -> None:
    try:
        call(conn, **overrides)
    except gov.ItemGovernanceError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_an_allowed_suspend_stores_the_item_and_not_a_balance() -> None:
    conn = _private()
    suspended = _suspend(conn)
    assert suspended == {
        "kind": "item_suspend",
        "item_id": ITEM,
        "actor_role": "owner",
        "action": "inspect",
        "allowed": True,
        "exercised": False,
        "event": "",
        "lifecycle": "suspended",
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _tables(conn) == ["live_item_governance"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_item_governance)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _row(conn) == (ITEM, "owner", "suspended", "", "", "", "owner", "open")
    placed = _suspend(conn, action="place")
    assert placed["action"] == "place"
    assert placed["allowed"] is True
    assert placed["holds_sol"] is False
    assert placed["writes_balance"] is False
    assert _row(conn)[2] == "suspended"
    assert conn.execute("SELECT COUNT(*) FROM live_item_governance").fetchone()[0] == 1


def test_a_refused_suspend_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("suspend_denied", {"actor_role": "guest"}),
        ("transfer_blocked", {"action": "transfer"}),
        ("place_blocked", {"actor_role": "node_operator", "action": "place"}),
        ("exercise_blocked", {"action": "exercise"}),
        ("bad_action", {"action": "drop"}),
        ("id_missing", {"item_id": ""}),
    )
    for code, overrides in refused:
        _refuses(conn, _suspend, code, **overrides)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, _suspend, "transfer_blocked", action="transfer")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_item_governance").fetchone()[0] == 0


def test_the_same_inspect_does_not_rewrite_the_row() -> None:
    conn = _private()
    _suspend(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _suspend(conn)
    assert again["action"] == "inspect"
    assert again["holds_sol"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _suspend(conn, actor_role="node_operator")
    assert _row(conn)[1] == "node_operator"
    assert _row(conn)[6] == "owner"
    assert _row(conn)[2] == "suspended"
    _refuses(
        conn,
        _suspend,
        "place_blocked",
        actor_role="registry",
        action="place",
    )
    assert _row(conn)[1] == "node_operator"
    assert _row(conn)[6] == "owner"


def test_a_quarantine_stores_the_reason_and_keeps_one_row() -> None:
    conn = _private()
    _suspend(conn)
    quarantined = _quarantine(conn)
    assert quarantined == {
        "kind": "item_quarantine",
        "item_id": ITEM,
        "actor_role": "node_operator",
        "reason": "contraband",
        "authority_ref": "auth-1",
        "lifecycle": "quarantined",
        "transfer_blocked": True,
        "exercise_blocked": True,
        "event": "item.status_changed",
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _row(conn) == (
        ITEM,
        "node_operator",
        "quarantined",
        "",
        "contraband",
        "auth-1",
        "node_operator",
        "open",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_item_governance").fetchone()[0] == 1
    fresh = _private()
    opened = _quarantine(fresh, actor_role="registry", authority_ref="reg-9")
    assert opened["actor_role"] == "registry"
    assert opened["holds_sol"] is False
    assert opened["writes_balance"] is False
    assert _row(fresh) == (
        ITEM,
        "registry",
        "quarantined",
        "",
        "contraband",
        "reg-9",
        "registry",
        "open",
    )


def test_a_refused_quarantine_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, _quarantine, "quarantine_denied", actor_role="owner")
    _refuses(conn, _quarantine, "reason_missing", reason="")
    _refuses(conn, _quarantine, "authority_missing", authority_ref="")
    _refuses(conn, _quarantine, "id_missing", item_id="")
    assert _tables(conn) == []

    _suspend(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, _quarantine, "quarantine_denied", actor_role="owner")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == "suspended"


def test_a_second_quarantine_is_status_mismatch() -> None:
    conn = _private()
    _quarantine(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, _quarantine, "status_mismatch", reason="fraud")
    _refuses(conn, _quarantine, "status_mismatch", actor_role="owner")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[4] == "contraband"


def test_a_clear_keeps_the_row() -> None:
    conn = _private()
    _suspend(conn)
    cleared = _clear(conn)
    assert cleared == {
        "kind": "item_clear",
        "item_id": ITEM,
        "from_lifecycle": "suspended",
        "to_lifecycle": "active",
        "imposer_role": "owner",
        "actor_role": "owner",
        "dispute_resolved": False,
        "record_kept": True,
        "deleted": False,
        "event": "item.status_changed",
        "lifecycle": "active",
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _row(conn) == (ITEM, "owner", "active", "", "", "", "owner", "open")
    assert conn.execute("SELECT COUNT(*) FROM live_item_governance").fetchone()[0] == 1
    _quarantine(conn)
    disputed = _clear(
        conn,
        from_lifecycle="quarantined",
        to_lifecycle="suspended",
        imposer_role="node_operator",
        actor_role="owner",
        dispute_resolved=True,
    )
    assert disputed["dispute_resolved"] is True
    assert disputed["deleted"] is False
    assert disputed["holds_sol"] is False
    assert _row(conn)[1] == "owner"
    assert _row(conn)[2] == "suspended"
    assert _row(conn)[4] == "contraband"
    assert _row(conn)[5] == "auth-1"
    assert _row(conn)[6] == "node_operator"
    _quarantine(conn, reason="fraud", authority_ref="auth-2")
    voided = _clear(
        conn,
        from_lifecycle="quarantined",
        to_lifecycle="destroyed",
        imposer_role="node_operator",
        actor_role="registry",
    )
    assert voided["event"] == "item.destroyed"
    assert voided["record_kept"] is True
    assert voided["deleted"] is False
    assert voided["writes_balance"] is False
    assert _row(conn) == (
        ITEM,
        "registry",
        "destroyed",
        "quarantined",
        "fraud",
        "auth-2",
        "node_operator",
        "destroyed",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_item_governance").fetchone()[0] == 1


def test_a_missing_clear_does_not_create_the_table() -> None:
    conn = _private()
    _refuses(conn, _clear, "record_missing")
    _refuses(conn, _clear, "record_missing", item_id="")
    assert _tables(conn) == []
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, _clear, "record_missing")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_low_authority_clear_writes_nothing() -> None:
    conn = _private()
    _suspend(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, _clear, "authority_low", actor_role="guest")
    _refuses(
        conn,
        _clear,
        "bad_transition",
        to_lifecycle="destroyed",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == "suspended"


def test_an_imposer_mismatch_wins_over_authority_low() -> None:
    conn = _private()
    _suspend(conn)
    _quarantine(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        _clear,
        "imposer_mismatch",
        from_lifecycle="quarantined",
        to_lifecycle="active",
        imposer_role="owner",
        actor_role="registry",
    )
    _refuses(
        conn,
        _clear,
        "status_mismatch",
        from_lifecycle="suspended",
        to_lifecycle="active",
        imposer_role="owner",
        actor_role="owner",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == "quarantined"
    assert _row(conn)[6] == "node_operator"


def test_a_destroy_keeps_the_record() -> None:
    conn = _private()
    destroyed = _destroy(conn)
    assert destroyed == {
        "kind": "item_destroy",
        "item_id": ITEM,
        "actor_role": "owner",
        "reason": "owner_request",
        "lifecycle": "active",
        "record_kept": True,
        "deleted": False,
        "event": "item.destroyed",
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _row(conn) == (
        ITEM,
        "owner",
        "destroyed",
        "active",
        "owner_request",
        "",
        "",
        "destroyed",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_item_governance").fetchone()[0] == 1
    kept = _private()
    _suspend(kept)
    burned = _destroy(
        kept,
        actor_role="owner",
        reason="owner_request",
        lifecycle="suspended",
    )
    assert burned["record_kept"] is True
    assert burned["deleted"] is False
    assert burned["lifecycle"] == "suspended"
    assert _row(kept) == (
        ITEM,
        "owner",
        "destroyed",
        "suspended",
        "owner_request",
        "",
        "owner",
        "destroyed",
    )


def test_a_refused_destroy_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, _destroy, "bad_reason", reason="timeout")
    _refuses(conn, _destroy, "destroy_denied", actor_role="node_operator")
    _refuses(conn, _destroy, "id_missing", item_id="")
    assert _tables(conn) == []

    _suspend(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        _destroy,
        "destroy_denied",
        actor_role="node_operator",
        reason="owner_request",
        lifecycle="suspended",
    )
    _refuses(
        conn,
        _destroy,
        "destroy_denied",
        actor_role="node_operator",
        reason="quarantine_void",
        lifecycle="suspended",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == "suspended"
    assert _row(conn)[7] == "open"


def test_a_second_destroy_is_status_mismatch() -> None:
    conn = _private()
    _destroy(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, _destroy, "status_mismatch", reason="timeout")
    _refuses(
        conn,
        _destroy,
        "status_mismatch",
        actor_role="registry",
        reason="bridge_burn",
        lifecycle="active",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[7] == "destroyed"
    assert conn.execute("SELECT COUNT(*) FROM live_item_governance").fetchone()[0] == 1


def test_a_lifecycle_mismatch_wins_over_a_false_quarantine_void() -> None:
    conn = _private()
    _suspend(conn)
    _clear(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        _destroy,
        "lifecycle_mismatch",
        actor_role="node_operator",
        reason="quarantine_void",
        lifecycle="quarantined",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == "active"
    assert _row(conn)[7] == "open"


def test_a_quarantine_void_keeps_the_prior_lifecycle() -> None:
    conn = _private()
    _quarantine(conn)
    voided = _destroy(
        conn,
        actor_role="node_operator",
        reason="quarantine_void",
        lifecycle="quarantined",
    )
    assert voided["record_kept"] is True
    assert voided["deleted"] is False
    assert voided["event"] == "item.destroyed"
    assert voided["holds_sol"] is False
    assert voided["writes_balance"] is False
    assert _row(conn) == (
        ITEM,
        "node_operator",
        "destroyed",
        "quarantined",
        "quarantine_void",
        "auth-1",
        "node_operator",
        "destroyed",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_item_governance").fetchone()[0] == 1
    _refuses(conn, _quarantine, "status_mismatch")
    _refuses(conn, _suspend, "status_mismatch")
    assert _row(conn)[2] == "destroyed"
    assert _row(conn)[3] == "quarantined"


def test_a_new_suspension_clears_the_old_quarantine_reason() -> None:
    conn = _private()
    _suspend(conn)
    _quarantine(conn)
    _clear(
        conn,
        from_lifecycle="quarantined",
        to_lifecycle="active",
        imposer_role="node_operator",
        actor_role="registry",
    )
    assert _row(conn)[2] == "active"
    assert _row(conn)[4] == "contraband"
    again = _suspend(conn, actor_role="registry")
    assert again["lifecycle"] == "suspended"
    assert again["writes_balance"] is False
    assert _row(conn) == (
        ITEM,
        "registry",
        "suspended",
        "",
        "",
        "",
        "registry",
        "open",
    )


def test_store_calls_are_keyword_only() -> None:
    conn = _private()
    try:
        live.store_suspend(conn, ITEM, "owner", "inspect")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("suspend")
    try:
        live.store_quarantine(conn, ITEM, "node_operator", "contraband", "auth-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("quarantine")
    try:
        live.store_clear(conn, ITEM, "suspended", "active", "owner", "owner", False)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("clear")
    try:
        live.store_destroy(conn, ITEM, "owner", "owner_request", "active")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("destroy")
    assert _tables(conn) == []


def test_the_store_does_not_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_item_governance.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
