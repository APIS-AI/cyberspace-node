from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_authoritative_state as facts  # noqa: E402
import sprawl_live_authoritative_state as live  # noqa: E402


COLUMNS = [
    "fact_kind",
    "subject_id",
    "delayed",
    "readable",
    "authoritative",
    "ghost",
]

_KINDS = (
    "ownership",
    "object_lock",
    "machine_telemetry",
    "committed_position",
    "device_sensor",
)

OWNED = ("ownership", "item-1", 0, 1, 1, 0)
DELAYED = ("machine_telemetry", "rover-1", 1, 1, 1, 0)
LOCKED = ("object_lock", "item-1", 0, 1, 1, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-authoritative-state-")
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
    body: dict[str, object] = {
        "fact_kind": "ownership",
        "subject_id": "item-1",
        "committed": True,
        "integrity_protected": True,
        "replay_safe": True,
        "delayed": False,
        "ghost": False,
        "rewrites_hard": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_authoritative_state(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT fact_kind, subject_id, delayed, readable, authoritative, ghost
            FROM live_authoritative_state
            ORDER BY fact_kind, subject_id, delayed
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except facts.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "authoritative_state"
    assert result["readable"] is True
    assert result["authoritative"] is True
    assert result["ghost"] is False
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "committed" not in result
    assert "integrity_protected" not in result
    assert "replay_safe" not in result
    assert "rewrites_hard" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "integrity_protected" not in dumped
    assert "replay_safe" not in dumped
    assert "rewrites_hard" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_scene_card" not in dumped
    assert "participant_positions" not in dumped


def test_a_fact_records_the_subject_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["fact_kind"] == "ownership"
    assert created["subject_id"] == "item-1"
    assert created["delayed"] is False
    assert _tables(conn) == ["live_authoritative_state"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_authoritative_state)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "committed" not in lowered
        assert "integrity" not in lowered
        assert "replay" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, committed=True, integrity_protected=True, replay_safe=True)
    _quiet(again)
    assert again["fact_kind"] == "ownership"
    assert again["subject_id"] == "item-1"
    assert again["delayed"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "server_balance", fact_kind="balance")
    _refuses(conn, "bad_kind", fact_kind="prediction")
    _refuses(conn, "bad_kind", fact_kind="")
    _refuses(conn, "bad_kind", fact_kind=None)
    _refuses(conn, "id_missing", subject_id="")
    _refuses(conn, "id_missing", subject_id=None)
    _refuses(conn, "id_missing", subject_id=1)
    _refuses(conn, "not_committed", committed=False)
    _refuses(conn, "not_committed", committed=None)
    _refuses(conn, "integrity_missing", integrity_protected=False)
    _refuses(conn, "replay_unsafe", replay_safe=False)
    _refuses(conn, "ghost_as_truth", ghost=True)
    _refuses(conn, "hard_rewrite", rewrites_hard=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    for name in _KINDS:
        quiet = _store(conn, fact_kind=name, subject_id="subj-1")
        _quiet(quiet)
        assert quiet["fact_kind"] == name
        assert quiet["subject_id"] == "subj-1"
        assert quiet["delayed"] is False
    delayed = _store(
        conn,
        fact_kind="machine_telemetry",
        subject_id="rover-1",
        delayed=True,
    )
    _quiet(delayed)
    assert delayed["fact_kind"] == "machine_telemetry"
    assert delayed["subject_id"] == "rover-1"
    assert delayed["delayed"] is True
    prompt = _store(conn, fact_kind="object_lock", subject_id="item-1", delayed=False)
    _quiet(prompt)
    assert prompt["fact_kind"] == "object_lock"
    assert prompt["delayed"] is False
    assert _rows(conn) == [
        ("committed_position", "subj-1", 0, 1, 1, 0),
        ("device_sensor", "subj-1", 0, 1, 1, 0),
        DELAYED,
        ("machine_telemetry", "subj-1", 0, 1, 1, 0),
        LOCKED,
        ("object_lock", "subj-1", 0, 1, 1, 0),
        OWNED,
        ("ownership", "subj-1", 0, 1, 1, 0),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "item-1" in dumped
    assert "rover-1" in dumped


def test_a_delay_that_is_not_a_bool_writes_nothing() -> None:
    conn = _private()
    text = _store(conn, delayed="yes")
    assert text["delayed"] == "yes"
    assert text["fact_kind"] == "ownership"
    assert text["stored"] is False
    assert _tables(conn) == []
    number = _store(conn, delayed=1)
    assert number["delayed"] == 1
    assert number["stored"] is False
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "item-1" not in dumped
    _stays_off(dumped)


def test_a_refused_fact_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("server_balance", {"fact_kind": "balance"}),
        ("bad_kind", {"fact_kind": "prediction"}),
        ("bad_kind", {"fact_kind": "balances"}),
        ("bad_kind", {"fact_kind": ""}),
        ("bad_kind", {"fact_kind": None}),
        ("bad_kind", {"fact_kind": 1}),
        ("id_missing", {"subject_id": ""}),
        ("id_missing", {"subject_id": None}),
        ("id_missing", {"subject_id": 1}),
        ("not_committed", {"committed": False}),
        ("not_committed", {"committed": None}),
        ("not_committed", {"committed": 1}),
        ("integrity_missing", {"integrity_protected": False}),
        ("integrity_missing", {"integrity_protected": None}),
        ("replay_unsafe", {"replay_safe": False}),
        ("replay_unsafe", {"replay_safe": None}),
        ("ghost_as_truth", {"ghost": True}),
        ("hard_rewrite", {"rewrites_hard": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "item-1" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "server_balance", fact_kind="balance")
    _refuses(conn, "ghost_as_truth", ghost=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_authoritative_state").fetchone()[0] == 0


def test_a_result_that_is_not_a_fact_writes_nothing() -> None:
    original = live.check_authoritative_state
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "ghost_state"
        return result

    live.check_authoritative_state = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_authoritative_state = original
    assert created["kind"] == "ghost_state"
    assert _tables(conn) == []

    def other_fact(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["fact_kind"] = 7
        return result

    live.check_authoritative_state = other_fact
    try:
        created = _store(conn)
    finally:
        live.check_authoritative_state = original
    assert created["fact_kind"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []

    def other_subject(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_id"] = None
        return result

    live.check_authoritative_state = other_subject
    try:
        created = _store(conn)
    finally:
        live.check_authoritative_state = original
    assert created["subject_id"] is None
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "item-1" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_authoritative_state
    for field in ("readable", "stored", "delayed"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_authoritative_state = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_authoritative_state = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "item-1" not in dumped
        _stays_off(dumped)


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_authoritative_state

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_authoritative_state = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_authoritative_state = original

    def claimed_balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_authoritative_state = claimed_balance
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_authoritative_state = original

    def loose(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["authoritative"] = False
        return result

    live.check_authoritative_state = loose
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_authoritative_state = original

    def ghosted(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ghost"] = True
        return result

    live.check_authoritative_state = ghosted
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_authoritative_state = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_authoritative_state = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OWNED]
    finally:
        live.check_authoritative_state = original


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_authoritative_state (
            fact_kind, subject_id, delayed, readable, authoritative, ghost
        ) VALUES ('ownership', 'item-1', 0, 0, 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("ownership", "item-1", 0, 0, 1, 0)]
    other = _store(conn, fact_kind="object_lock")
    _quiet(other)
    assert _rows(conn) == [
        LOCKED,
        ("ownership", "item-1", 0, 0, 1, 0),
    ]


def test_a_different_subject_keeps_its_own_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_authoritative_state (
            fact_kind, subject_id, delayed, readable, authoritative, ghost
        ) VALUES ('ownership', 'item-9', 0, 1, 1, 0)
        """
    )
    created = _store(conn)
    _quiet(created)
    assert created["subject_id"] == "item-1"
    assert created["delayed"] is False
    assert _rows(conn) == [
        OWNED,
        ("ownership", "item-9", 0, 1, 1, 0),
    ]
    again = _store(conn, delayed=False)
    _quiet(again)
    assert _rows(conn) == [
        OWNED,
        ("ownership", "item-9", 0, 1, 1, 0),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "server_balance", fact_kind="balance")
    assert "live_authoritative_state" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [OWNED]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_authoritative_state SET ghost = 1",
        "DELETE FROM live_authoritative_state",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_authoritative_state_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_authoritative_state(conn, "ownership")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("fact")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_authoritative_state.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, delayed=False)
    _quiet(again)
    assert again["fact_kind"] == "ownership"
    assert again["subject_id"] == "item-1"
    assert again["delayed"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    delayed = _store(conn, delayed=True)
    _quiet(delayed)
    assert delayed["delayed"] is True
    assert _rows(conn) == [
        ("ownership", "item-1", 0, 1, 1, 0),
        ("ownership", "item-1", 1, 1, 1, 0),
    ]
