from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_attachment_binding as binding  # noqa: E402
import sprawl_live_attached_good as good  # noqa: E402
import sprawl_live_attachment_binding as live  # noqa: E402


COLUMNS = [
    "attachment_id",
    "binding_class",
    "transfer_behavior",
    "lock_authority",
    "terms_accepted",
    "custody_active",
    "action",
    "execute_before",
    "execute_after",
    "consumed",
    "attachment_remains",
    "rights_move",
    "readable",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-attachment-binding-")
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
        "attachment_id": "attachment-1",
        "binding_class": "owner_detachable",
        "transfer_behavior": "bound_to_item",
        "lock_authority": "owner_imposed",
        "terms_accepted": True,
        "custody_active": False,
        "action": "observe",
        "execute_before": True,
        "holds_sol": False,
        "writes_balance": False,
    }
    body.update(overrides)
    return live.store_attachment_binding(conn, **body)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT attachment_id, binding_class, transfer_behavior, lock_authority,
                   terms_accepted, custody_active, action, execute_before,
                   execute_after, consumed, attachment_remains, rights_move,
                   readable
            FROM live_attachment_binding
            ORDER BY attachment_id
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except binding.AttachmentBindingError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_binding_stores_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created["kind"] == "binding"
    assert created["attachment_id"] == "attachment-1"
    assert created["binding_class"] == "owner_detachable"
    assert created["transfer_behavior"] == "bound_to_item"
    assert created["lock_authority"] == "owner_imposed"
    assert created["action"] == "observe"
    assert created["consumed"] is False
    assert created["attachment_remains"] is True
    assert created["rights_move"] is False
    assert created["execute_after"] is True
    assert created["readable"] is True
    assert created["item_deleted"] is False
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert created["owner_changed"] is False
    assert _tables(conn) == ["live_attachment_binding"]
    assert "live_attached_good" not in _tables(conn)
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_attachment_binding)")
    ]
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
            "attachment-1",
            "owner_detachable",
            "bound_to_item",
            "owner_imposed",
            1,
            0,
            "observe",
            1,
            1,
            0,
            1,
            0,
            1,
        ),
    ]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    assert again == created
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_attachment_binding").fetchone()[0] == 1


def test_a_refused_binding_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"attachment_id": ""}),
        ("bad_binding", {"binding_class": "loose"}),
        ("bad_transfer", {"transfer_behavior": "free"}),
        ("bad_lock", {"lock_authority": "admin"}),
        ("silent_veto", {"lock_authority": "creator_imposed", "terms_accepted": False}),
        ("custody_block", {"custody_active": "yes"}),
        ("bad_action", {"action": "sell"}),
        ("bad_execute", {"execute_before": None}),
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("permanent", {"action": "detach", "binding_class": "permanent"}),
        (
            "custody_block",
            {
                "action": "detach",
                "binding_class": "custody_locked",
                "custody_active": True,
                "lock_authority": "custody_imposed",
            },
        ),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "server_balance", writes_balance=True)
    _refuses(conn, "permanent", action="detach", binding_class="permanent")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_attachment_binding").fetchone()[0] == 0


def test_each_class_stores_its_binding() -> None:
    conn = _private()
    classes = (
        "permanent",
        "owner_detachable",
        "creator_only_detachable",
        "freely_detachable",
        "license_gated_detachable",
        "custody_locked",
        "consumed_on_detach",
    )
    for klass in classes:
        stored = _store(
            conn,
            attachment_id="attachment-" + klass,
            binding_class=klass,
            lock_authority="creator_imposed",
            terms_accepted=True,
        )
        assert stored["binding_class"] == klass
        assert stored["readable"] is True
        assert stored["item_deleted"] is False
        assert stored["routes_sol"] is False
    assert len(_rows(conn)) == len(classes)
    assert "live_attached_good" not in _tables(conn)


def test_a_different_record_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", binding_class="freely_detachable")
    _refuses(conn, "history_rewrite", transfer_behavior="non_transferable")
    _refuses(conn, "history_rewrite", lock_authority="protocol_imposed")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "permanent", action="detach", binding_class="permanent")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(
        conn,
        attachment_id="attachment-2",
        binding_class="freely_detachable",
        transfer_behavior="requires_relicense",
        lock_authority="creator_imposed",
        terms_accepted=True,
    )
    assert other["attachment_id"] == "attachment-2"
    assert other["item_deleted"] is False
    assert other["readable"] is True
    assert _rows(conn)[0][1] == "owner_detachable"
    assert _rows(conn)[1][1] == "freely_detachable"


def test_a_detach_updates_the_observation_and_leaves_the_good() -> None:
    conn = _private()
    good.store_attached_good(
        conn,
        attached_good_id="good-1",
        attached_good_type="shard",
        issuer_subject_id="issuer-1",
        payload_ref="payload-1",
        good_state="active",
    )
    goods_before = conn.execute(
        "SELECT attached_good_id, good_state FROM live_attached_good"
    ).fetchall()
    _store(conn)
    detached = _store(conn, action="detach", execute_before=True)
    assert detached["action"] == "detach"
    assert detached["consumed"] is False
    assert detached["attachment_remains"] is False
    assert detached["execute_after"] is False
    assert detached["rights_move"] is False
    assert detached["readable"] is True
    assert detached["item_deleted"] is False
    assert detached["holds_sol"] is False
    assert detached["writes_balance"] is False
    assert detached["routes_sol"] is False
    again = _store(conn, action="detach", execute_before=True)
    assert again == detached
    assert conn.execute(
        "SELECT attached_good_id, good_state FROM live_attached_good"
    ).fetchall() == goods_before
    assert _rows(conn) == [
        (
            "attachment-1",
            "owner_detachable",
            "bound_to_item",
            "owner_imposed",
            1,
            0,
            "detach",
            1,
            0,
            0,
            0,
            0,
            1,
        ),
    ]


def test_a_consumed_detach_stays_readable() -> None:
    conn = _private()
    good.store_attached_good(
        conn,
        attached_good_id="good-gone",
        attached_good_type="document",
        issuer_subject_id="issuer-1",
        payload_ref="payload-gone",
        good_state="consumed",
    )
    consumed = _store(
        conn,
        attachment_id="attachment-gone",
        binding_class="consumed_on_detach",
        transfer_behavior="non_transferable",
        lock_authority="protocol_imposed",
        terms_accepted=False,
        action="detach",
        execute_before=True,
    )
    assert consumed["consumed"] is True
    assert consumed["attachment_remains"] is True
    assert consumed["readable"] is True
    assert consumed["item_deleted"] is False
    assert consumed["execute_after"] is False
    assert consumed["rights_move"] is False
    assert conn.execute(
        "SELECT good_state FROM live_attached_good WHERE attached_good_id = 'good-gone'"
    ).fetchone() == ("consumed",)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        attachment_id="attachment-gone",
        binding_class="consumed_on_detach",
        transfer_behavior="non_transferable",
        lock_authority="protocol_imposed",
        terms_accepted=False,
        action="detach",
        execute_before=True,
    )
    assert again == consumed
    _refuses(
        conn,
        "history_rewrite",
        attachment_id="attachment-gone",
        binding_class="owner_detachable",
        action="detach",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_transfer_keeps_the_binding() -> None:
    conn = _private()
    _store(conn, binding_class="permanent", transfer_behavior="bound_to_item")
    moved = _store(
        conn,
        binding_class="permanent",
        transfer_behavior="bound_to_item",
        action="transfer",
        execute_before=True,
    )
    assert moved["rights_move"] is True
    assert moved["attachment_remains"] is True
    assert moved["execute_after"] is True
    assert moved["consumed"] is False
    assert moved["item_deleted"] is False
    stayed = _store(
        conn,
        attachment_id="attachment-2",
        binding_class="freely_detachable",
        transfer_behavior="bound_to_owner",
        action="transfer",
        execute_before=True,
    )
    assert stayed["rights_move"] is False
    assert stayed["attachment_remains"] is True
    assert stayed["execute_after"] is False
    assert stayed["item_deleted"] is False
    assert len(_rows(conn)) == 2


def test_a_custody_release_updates_and_a_lock_leaves_the_row() -> None:
    conn = _private()
    _store(
        conn,
        binding_class="custody_locked",
        lock_authority="custody_imposed",
        custody_active=True,
        action="observe",
        execute_before=True,
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "custody_block",
        action="detach",
        binding_class="custody_locked",
        lock_authority="custody_imposed",
        custody_active=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    released = _store(
        conn,
        binding_class="custody_locked",
        lock_authority="custody_imposed",
        custody_active=False,
        action="detach",
        execute_before=True,
    )
    assert released["attachment_remains"] is False
    assert released["consumed"] is False
    assert released["item_deleted"] is False
    assert released["readable"] is True
    assert _rows(conn)[0][5] == 0
    assert _rows(conn)[0][6] == "detach"


def test_the_table_rejects_an_identity_update_and_a_delete() -> None:
    conn = _private()
    _store(conn)
    _store(
        conn,
        attachment_id="attachment-gone",
        binding_class="consumed_on_detach",
        transfer_behavior="non_transferable",
        lock_authority="protocol_imposed",
        terms_accepted=False,
        action="detach",
    )
    before = _rows(conn)
    for sql in (
        "UPDATE live_attachment_binding SET binding_class = 'permanent'",
        "UPDATE live_attachment_binding SET transfer_behavior = 'bound_to_owner'",
        "UPDATE live_attachment_binding SET lock_authority = 'protocol_imposed'",
        "DELETE FROM live_attachment_binding",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            text = str(exc)
            assert "history_rewrite" in text or "append_only" in text
        else:
            raise AssertionError(sql)
    assert _rows(conn) == before


def test_store_attachment_binding_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_attachment_binding(  # type: ignore[misc]
            conn,
            "attachment-1",
            "owner_detachable",
            "bound_to_item",
            "owner_imposed",
            True,
            False,
            "observe",
            True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("binding")
    assert _tables(conn) == []


def test_the_store_does_not_call_solana_or_delete_a_good() -> None:
    source = (NODE / "src" / "sprawl_live_attachment_binding.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "live_attached_good" not in source
    assert "DELETE FROM" not in source
