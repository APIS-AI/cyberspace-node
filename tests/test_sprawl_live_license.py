from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_license as licenses  # noqa: E402
import sprawl_live_attached_good as good  # noqa: E402
import sprawl_live_license as live  # noqa: E402


COLUMNS = [
    "license_id",
    "attached_good_id",
    "licensor_subject_id",
    "licensee_subject_id",
    "scopes",
    "transfer_behavior",
    "license_state",
    "attached",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-license-")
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


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "license_id": "lic-1",
        "attached_good_id": "good-1",
        "licensor_subject_id": "licensor-1",
        "licensee_subject_id": "licensee-1",
        "scopes": ["execute"],
        "transfer_behavior": "bound_to_owner",
        "license_state": "active",
        "attached": False,
        "is_attachment": False,
        "is_control_grant": False,
        "is_ownership": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    body.update(overrides)
    return live.store_license(conn, **body)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT license_id, attached_good_id, licensor_subject_id,
                   licensee_subject_id, scopes, transfer_behavior,
                   license_state, attached
            FROM live_license
            ORDER BY license_id
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except licenses.LicenseError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_an_execute_license_stores_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created["kind"] == "license"
    assert created["event"] == "license.recorded"
    assert created["license_id"] == "lic-1"
    assert created["attached_good_id"] == "good-1"
    assert created["licensor_subject_id"] == "licensor-1"
    assert created["licensee_subject_id"] == "licensee-1"
    assert created["scopes"] == ["execute"]
    assert created["detach_allowed"] is False
    assert created["transfer_behavior"] == "bound_to_owner"
    assert created["license_state"] == "active"
    assert created["attached"] is False
    assert created["readable"] is True
    assert created["item_deleted"] is False
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert _tables(conn) == ["live_license"]
    assert "live_attached_good" not in _tables(conn)
    assert "live_attachment" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_license)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _rows(conn) == [
        (
            "lic-1",
            "good-1",
            "licensor-1",
            "licensee-1",
            '["execute"]',
            "bound_to_owner",
            "active",
            0,
        ),
    ]
    assert json.loads(_rows(conn)[0][4]) == ["execute"]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    assert again == created
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_license").fetchone()[0] == 1


def test_a_refused_license_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"license_id": ""}),
        ("id_missing", {"attached_good_id": ""}),
        ("id_missing", {"licensor_subject_id": ""}),
        ("id_missing", {"licensee_subject_id": ""}),
        ("bad_scope", {"scopes": []}),
        ("bad_scope", {"scopes": ["execute", "execute"]}),
        ("bad_scope", {"scopes": ["nope"]}),
        ("bad_transfer", {"transfer_behavior": "free"}),
        ("bad_state", {"license_state": "deleted"}),
        ("not_an_attachment", {"is_attachment": True}),
        ("not_a_control_grant", {"is_control_grant": True}),
        ("not_ownership", {"is_ownership": True}),
        ("bad_attached", {"attached": None}),
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "server_balance", writes_balance=True)
    _refuses(conn, "not_an_attachment", is_attachment=True)
    _refuses(conn, "not_ownership", is_ownership=True)
    _refuses(conn, "bad_scope", scopes=[])
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_license").fetchone()[0] == 0


def test_a_different_record_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", attached_good_id="good-2")
    _refuses(conn, "history_rewrite", licensor_subject_id="licensor-2")
    _refuses(conn, "history_rewrite", licensee_subject_id="licensee-2")
    _refuses(conn, "history_rewrite", scopes=["display", "execute"])
    _refuses(conn, "history_rewrite", scopes=["execute", "detach"])
    _refuses(conn, "history_rewrite", transfer_behavior="non_transferable")
    _refuses(conn, "history_rewrite", license_state="expired")
    _refuses(conn, "history_rewrite", attached=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(
        conn,
        license_id="lic-2",
        scopes=["display"],
        transfer_behavior="requires_relicense",
        license_state="suspended",
        attached=True,
    )
    assert other["license_id"] == "lic-2"
    assert other["detach_allowed"] is False
    assert other["attached"] is True
    assert other["readable"] is True
    assert json.loads(_rows(conn)[0][4]) == ["execute"]
    assert _rows(conn)[0][7] == 0
    assert json.loads(_rows(conn)[1][4]) == ["display"]
    assert _rows(conn)[1][6] == "suspended"
    assert _rows(conn)[1][7] == 1


def test_execute_does_not_imply_detach() -> None:
    conn = _private()
    execute = _store(conn, scopes=["execute"])
    both = _store(
        conn,
        license_id="lic-detach",
        scopes=["execute", "detach"],
        attached=True,
    )
    assert execute["scopes"] == ["execute"]
    assert execute["detach_allowed"] is False
    assert both["scopes"] == ["execute", "detach"]
    assert both["detach_allowed"] is True
    assert both["item_deleted"] is False
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", scopes=["detach", "execute"])
    _refuses(
        conn,
        "history_rewrite",
        license_id="lic-detach",
        scopes=["execute"],
        attached=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert [json.loads(row[4]) for row in _rows(conn)] == [
        ["execute"],
        ["execute", "detach"],
    ]


def test_an_inactive_license_stays_readable() -> None:
    conn = _private()
    good.store_attached_good(
        conn,
        attached_good_id="good-1",
        attached_good_type="document",
        issuer_subject_id="issuer-1",
        payload_ref="payload-1",
        good_state="active",
    )
    goods_before = conn.execute(
        """
        SELECT attached_good_id, good_state
        FROM live_attached_good
        ORDER BY attached_good_id
        """
    ).fetchall()
    stored = []
    for state in ("expired", "revoked", "suspended"):
        record = _store(
            conn,
            license_id=f"lic-{state}",
            license_state=state,
            scopes=["display"],
            attached=False,
        )
        assert record["license_state"] == state
        assert record["readable"] is True
        assert record["detach_allowed"] is False
        assert record["attached"] is False
        assert record["item_deleted"] is False
        assert record["holds_sol"] is False
        assert record["writes_balance"] is False
        assert record["routes_sol"] is False
        stored.append(record)
        again = _store(
            conn,
            license_id=f"lic-{state}",
            license_state=state,
            scopes=["display"],
            attached=False,
        )
        assert again == record
    assert conn.execute(
        """
        SELECT attached_good_id, good_state
        FROM live_attached_good
        ORDER BY attached_good_id
        """
    ).fetchall() == goods_before
    assert [row[0] for row in _rows(conn)] == [
        "lic-expired",
        "lic-revoked",
        "lic-suspended",
    ]
    assert [row[6] for row in _rows(conn)] == ["expired", "revoked", "suspended"]
    before = _rows(conn)
    for sql in (
        "UPDATE live_license SET license_state = 'active'",
        "UPDATE live_license SET scopes = '[\"execute\",\"detach\"]'",
        "UPDATE live_license SET attached = 1",
        "DELETE FROM live_license",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == before


def test_store_license_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_license(  # type: ignore[misc]
            conn,
            "lic-1",
            "good-1",
            "licensor-1",
            "licensee-1",
            ["execute"],
            "bound_to_owner",
            "active",
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("license")
    assert _tables(conn) == []


def test_the_store_does_not_call_solana_or_delete_the_good() -> None:
    source = (NODE / "src" / "sprawl_live_license.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "live_attached_good" not in source
    assert "live_attachment" not in source
    assert "DELETE FROM" not in source
