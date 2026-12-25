from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_unwrap as unwrap
import sprawl_item_wrap as wrap
import sprawl_live_item_wrap as live


OWNER = "owner-1"
BRIDGE = "bridge-1"


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-item-wrap-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _wrap(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "wrap_id": "wrap-1",
        "item_id": "item-1",
        "owner_subject_id": OWNER,
        "bridge_subject_id": BRIDGE,
        "from_phase": "wrap_pending_chain",
        "to_phase": "wrap_completed",
        "custody_subject_id": BRIDGE,
        "lifecycle": "wrapped_external",
        "ordinary_transfer_blocked": True,
        "external_active": True,
        "item_deleted": False,
        "writes_balance": False,
        "holds_sol": False,
    }
    payload.update(overrides)
    return payload


def _unwrap(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "unwrap_id": "unwrap-1",
        "item_id": "item-1",
        "owner_subject_id": OWNER,
        "bridge_subject_id": BRIDGE,
        "from_status": "",
        "to_status": "unwrap_requested",
        "custody_subject_id": BRIDGE,
        "lifecycle": "wrapped_external",
        "ordinary_transfer_blocked": True,
        "external_active": True,
        "native_active": False,
        "item_deleted": False,
        "writes_balance": False,
        "holds_sol": False,
    }
    payload.update(overrides)
    return payload


def _row(conn: sqlite3.Connection, wrap_id: str = "wrap-1") -> tuple:
    found = conn.execute(
        """
        SELECT wrap_id, item_id, owner_subject_id, bridge_subject_id, phase,
               custody_subject_id, lifecycle, ordinary_transfer_blocked,
               external_active, event, unwrap_id, unwrap_status,
               unwrap_custody_subject_id, unwrap_lifecycle,
               unwrap_transfer_blocked, unwrap_external_active,
               unwrap_native_active, unwrap_event
        FROM live_item_wrap
        WHERE wrap_id = ?
        """,
        (wrap_id,),
    ).fetchone()
    assert found is not None
    return found


def test_accepted_wrap_stores_the_open_row() -> None:
    conn = _private()
    accepted = live.store_wrap(conn, **_wrap())
    assert accepted["kind"] == "wrap_transition"
    assert accepted["to_phase"] == "wrap_completed"
    assert accepted["owner_subject_id"] == OWNER
    assert accepted["bridge_subject_id"] == BRIDGE
    assert accepted["custody_subject_id"] == BRIDGE
    assert accepted["owner_subject_id"] != accepted["bridge_subject_id"]
    assert accepted["event"] == "bridge.wrap_completed"
    assert accepted["item_deleted"] is False
    assert accepted["holds_sol"] is False
    assert accepted["writes_balance"] is False
    assert _row(conn) == (
        "wrap-1",
        "item-1",
        OWNER,
        BRIDGE,
        "wrap_completed",
        BRIDGE,
        "wrapped_external",
        1,
        1,
        "bridge.wrap_completed",
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )
    tables = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]
    assert tables == ["live_item_wrap"]
    columns = [info[1] for info in conn.execute("PRAGMA table_info(live_item_wrap)")]
    joined = " ".join(columns)
    for banned in ("lamport", "balance", "fee"):
        assert banned not in joined
    source = (NODE / "src" / "sprawl_live_item_wrap.py").read_text(encoding="utf-8")
    runtime = (NODE / "src" / "sprawl_node_runtime.py").read_text(encoding="utf-8")
    api = (NODE / "src" / "sprawl_node_api.py").read_text(encoding="utf-8")
    assert "check_wrap_transition" in source
    assert "check_unwrap_transition" in source
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "from solana" not in lowered
    assert "sprawl_live_item_wrap" not in runtime
    assert "sprawl_live_item_wrap" not in api
    assert "live_item_wrap" not in runtime
    assert "live_item_wrap" not in api


def test_refused_wrap_writes_nothing() -> None:
    conn = _private()
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    for code, overrides in (
        ("item_deleted", {"item_deleted": True}),
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("bad_transition", {"from_phase": "", "to_phase": "wrap_completed"}),
    ):
        try:
            live.store_wrap(conn, **_wrap(**overrides))
        except wrap.ItemWrapError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_item_wrap").fetchone()[0] == 0
    tables = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]
    assert tables == ["live_item_wrap"]


def test_refused_unwrap_leaves_the_open_wrap() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    open_wrap = _row(conn)
    before = _dump(conn)
    changes = conn.total_changes
    for code, overrides in (
        ("item_deleted", {"item_deleted": True}),
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("bad_transition", {"from_status": "", "to_status": "unwrap_completed"}),
        ("two_active", {"external_active": True, "native_active": True}),
    ):
        try:
            live.store_unwrap(conn, **_unwrap(**overrides))
        except unwrap.ItemUnwrapError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _row(conn) == open_wrap
    assert open_wrap[0] == "wrap-1"
    assert open_wrap[1] == "item-1"
    assert open_wrap[2] == OWNER
    assert open_wrap[3] == BRIDGE
    assert open_wrap[4] == "wrap_completed"
    assert open_wrap[10] is None


def test_unwrap_stores_on_the_open_wrap() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    accepted = live.store_unwrap(conn, **_unwrap())
    assert accepted["status"] == "unwrap_requested"
    assert accepted["item_deleted"] is False
    assert accepted["holds_sol"] is False
    row = _row(conn)
    assert row[10] == "unwrap-1"
    assert row[11] == "unwrap_requested"
    assert row[2] == OWNER
    assert row[4] == "wrap_completed"


def test_unwrap_without_one_open_wrap_writes_nothing() -> None:
    conn = _private()
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.store_unwrap(conn, **_unwrap())
    except live.LiveItemWrapError as exc:
        assert exc.code == "wrap_missing"
    else:
        raise AssertionError("wrap_missing")
    assert _dump(conn) == before
    assert conn.total_changes == changes

    live.store_wrap(conn, **_wrap())
    conn.execute(
        """
        INSERT INTO live_item_wrap (
            wrap_id, item_id, owner_subject_id, bridge_subject_id, phase,
            custody_subject_id, lifecycle, ordinary_transfer_blocked,
            external_active, event, unwrap_id, unwrap_status,
            unwrap_custody_subject_id, unwrap_lifecycle,
            unwrap_transfer_blocked, unwrap_external_active,
            unwrap_native_active, unwrap_event
        )
        SELECT 'wrap-2', item_id, owner_subject_id, bridge_subject_id, phase,
               custody_subject_id, lifecycle, ordinary_transfer_blocked,
               external_active, event, unwrap_id, unwrap_status,
               unwrap_custody_subject_id, unwrap_lifecycle,
               unwrap_transfer_blocked, unwrap_external_active,
               unwrap_native_active, unwrap_event
        FROM live_item_wrap
        WHERE wrap_id = 'wrap-1'
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.store_unwrap(conn, **_unwrap())
    except live.LiveItemWrapError as exc:
        assert exc.code == "wrap_missing"
    else:
        raise AssertionError("wrap_missing")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_second_active_wrap_writes_nothing() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.store_wrap(conn, **_wrap(wrap_id="wrap-2"))
    except wrap.ItemWrapError as exc:
        assert exc.code == "two_wraps"
    else:
        raise AssertionError("two_wraps")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_item_wrap").fetchone()[0] == 1


def test_a_failed_wrap_leaves_room_for_the_next() -> None:
    conn = _private()
    failed = live.store_wrap(
        conn,
        **_wrap(
            to_phase="wrap_failed",
            external_active=False,
        ),
    )
    assert failed["event"] == "bridge.wrap_failed"
    assert failed["external_active"] is False
    opened = live.store_wrap(conn, **_wrap(wrap_id="wrap-2"))
    assert opened["to_phase"] == "wrap_completed"
    assert opened["external_active"] is True
    assert conn.execute("SELECT COUNT(*) FROM live_item_wrap").fetchone()[0] == 2


def test_an_open_unwrap_keeps_the_external_wrap_active() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    live.store_unwrap(conn, **_unwrap())
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.store_wrap(conn, **_wrap(wrap_id="wrap-2"))
    except wrap.ItemWrapError as exc:
        assert exc.code == "two_wraps"
    else:
        raise AssertionError("two_wraps")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_retired_external_wrap_leaves_room_for_the_next() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    live.store_unwrap(conn, **_unwrap())
    conn.execute(
        """
        UPDATE live_item_wrap
        SET unwrap_external_active = 0
        WHERE wrap_id = 'wrap-1'
        """
    )
    opened = live.store_wrap(conn, **_wrap(wrap_id="wrap-2"))
    assert opened["wrap_id"] == "wrap-2"
    assert opened["external_active"] is True
    assert conn.execute("SELECT COUNT(*) FROM live_item_wrap").fetchone()[0] == 2


def test_an_unwrap_for_other_parties_leaves_the_wrap() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.store_unwrap(conn, **_unwrap(owner_subject_id="owner-2"))
    except live.LiveItemWrapError as exc:
        assert exc.code == "wrap_mismatch"
    else:
        raise AssertionError("wrap_mismatch")
    try:
        live.store_unwrap(
            conn,
            **_unwrap(bridge_subject_id="bridge-2", custody_subject_id="bridge-2"),
        )
    except live.LiveItemWrapError as exc:
        assert exc.code == "wrap_mismatch"
    else:
        raise AssertionError("wrap_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[10] is None


_LATER = (
    (
        "unwrap_requested",
        "unwrap_pending_chain",
        BRIDGE,
        "wrapped_external",
        True,
        True,
        False,
        "",
    ),
    (
        "unwrap_pending_chain",
        "unwrap_custody_released",
        OWNER,
        "wrapped_external",
        True,
        False,
        False,
        "",
    ),
    (
        "unwrap_custody_released",
        "unwrap_completed",
        OWNER,
        "active",
        False,
        False,
        True,
        "bridge.unwrap_completed",
    ),
)


def _later(from_status: str, to_status: str, custody: str, life: str, blocked: bool, external: bool, native: bool) -> dict[str, object]:
    return _unwrap(
        from_status=from_status,
        to_status=to_status,
        custody_subject_id=custody,
        lifecycle=life,
        ordinary_transfer_blocked=blocked,
        external_active=external,
        native_active=native,
    )


def test_later_unwrap_steps_stay_on_the_same_row() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    live.store_unwrap(conn, **_unwrap())
    for from_status, to_status, custody, life, blocked, external, native, event in _LATER:
        accepted = live.store_unwrap(
            conn,
            **_later(from_status, to_status, custody, life, blocked, external, native),
        )
        assert accepted["unwrap_id"] == "unwrap-1"
        assert accepted["from_status"] == from_status
        assert accepted["status"] == to_status
        assert accepted["event"] == event
        assert accepted["holds_sol"] is False
        assert accepted["writes_balance"] is False
        row = _row(conn)
        assert row[0] == "wrap-1"
        assert row[2] == OWNER
        assert row[3] == BRIDGE
        assert row[4] == "wrap_completed"
        assert row[10] == "unwrap-1"
        assert row[11] == to_status
        assert row[12] == custody
        assert row[13] == life
        assert row[14] == int(blocked)
        assert row[15] == int(external)
        assert row[16] == int(native)
        assert row[17] == event
    assert conn.execute("SELECT COUNT(*) FROM live_item_wrap").fetchone()[0] == 1
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.store_unwrap(
            conn,
            **_later(
                "unwrap_custody_released",
                "unwrap_completed",
                OWNER,
                "active",
                False,
                False,
                True,
            ),
        )
    except live.LiveItemWrapError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        live.store_unwrap(
            conn,
            **_unwrap(
                from_status="unwrap_completed",
                to_status="unwrap_completed",
                custody_subject_id=OWNER,
                lifecycle="active",
                ordinary_transfer_blocked=False,
                external_active=False,
                native_active=True,
            ),
        )
    except unwrap.ItemUnwrapError as exc:
        assert exc.code == "bad_transition"
    else:
        raise AssertionError("bad_transition")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_mismatched_later_step_leaves_the_row() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    live.store_unwrap(conn, **_unwrap())
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.store_unwrap(conn, **_unwrap())
    except live.LiveItemWrapError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        live.store_unwrap(
            conn,
            **_unwrap(
                unwrap_id="unwrap-2",
                from_status="unwrap_requested",
                to_status="unwrap_pending_chain",
            ),
        )
    except live.LiveItemWrapError as exc:
        assert exc.code == "wrap_missing"
    else:
        raise AssertionError("wrap_missing")
    try:
        live.store_unwrap(
            conn,
            **_later(
                "unwrap_requested",
                "unwrap_pending_chain",
                BRIDGE,
                "wrapped_external",
                True,
                True,
                False,
            )
            | {"owner_subject_id": "owner-2"},
        )
    except live.LiveItemWrapError as exc:
        assert exc.code == "wrap_mismatch"
    else:
        raise AssertionError("wrap_mismatch")
    try:
        live.store_unwrap(
            conn,
            **_later(
                "unwrap_requested",
                "unwrap_pending_chain",
                BRIDGE,
                "wrapped_external",
                True,
                True,
                False,
            )
            | {"holds_sol": True},
        )
    except unwrap.ItemUnwrapError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[11] == "unwrap_requested"


def test_a_failed_unwrap_keeps_the_external_wrap() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    live.store_unwrap(conn, **_unwrap())
    failed = live.store_unwrap(
        conn,
        **_unwrap(
            from_status="unwrap_requested",
            to_status="unwrap_failed",
            custody_subject_id=BRIDGE,
            lifecycle="wrapped_external",
            ordinary_transfer_blocked=True,
            external_active=True,
            native_active=False,
        ),
    )
    assert failed["status"] == "unwrap_failed"
    assert failed["event"] == "bridge.unwrap_failed"
    assert failed["external_active"] is True
    assert failed["native_active"] is False
    row = _row(conn)
    assert row[4] == "wrap_completed"
    assert row[11] == "unwrap_failed"
    assert row[15] == 1
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.store_wrap(conn, **_wrap(wrap_id="wrap-2"))
    except wrap.ItemWrapError as exc:
        assert exc.code == "two_wraps"
    else:
        raise AssertionError("two_wraps")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_custody_release_leaves_room_for_the_next_wrap() -> None:
    conn = _private()
    live.store_wrap(conn, **_wrap())
    live.store_unwrap(conn, **_unwrap())
    pending = live.store_unwrap(
        conn,
        **_later(
            "unwrap_requested",
            "unwrap_pending_chain",
            BRIDGE,
            "wrapped_external",
            True,
            True,
            False,
        ),
    )
    assert pending["status"] == "unwrap_pending_chain"
    released = live.store_unwrap(
        conn,
        **_later(
            "unwrap_pending_chain",
            "unwrap_custody_released",
            OWNER,
            "wrapped_external",
            True,
            False,
            False,
        ),
    )
    assert released["status"] == "unwrap_custody_released"
    assert released["external_active"] is False
    assert released["native_active"] is False
    opened = live.store_wrap(conn, **_wrap(wrap_id="wrap-2"))
    assert opened["wrap_id"] == "wrap-2"
    assert opened["external_active"] is True
    assert conn.execute("SELECT COUNT(*) FROM live_item_wrap").fetchone()[0] == 2
