"""A relay hop is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_relay_transport as live  # noqa: E402
import sprawl_relay_transport as transport  # noqa: E402


COLUMNS = [
    "hop",
    "can_forward",
    "can_interpret",
    "readable",
]

CLIENT = ("client_relay", 1, 0, 1)
NODE = ("relay_node", 1, 0, 1)

_FIELDS = {
    "hop": "client_relay",
    "hop_secured": True,
    "inner_encrypted": True,
    "relay_can_forward": True,
    "relay_can_decrypt": False,
    "relay_can_interpret": False,
    "plaintext_on_relay": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-relay-transport-")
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
    return live.store_relay_transport(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT hop, can_forward, can_interpret, readable
            FROM live_relay_transport
            ORDER BY hop
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except transport.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], hop: str = "client_relay") -> None:
    assert result == {
        "kind": "relay_transport",
        "readable": True,
        "stored": False,
        "hop": hop,
        "can_forward": True,
        "can_interpret": False,
    }
    rendered = repr(result)
    assert "leaked-plain" not in rendered
    assert "leaked-inner" not in rendered
    assert "relay_relay" not in rendered


def _stays_off(dumped: str) -> None:
    assert "relay_relay" not in dumped
    assert "leaked-plain" not in dumped
    assert "leaked-inner" not in dumped
    assert "plaintext" not in dumped
    assert "hop_secured" not in dumped
    assert "inner_encrypted" not in dumped
    assert "relay_can_decrypt" not in dumped
    assert "relay_can_interpret" not in dumped
    assert "plaintext_on_relay" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_relay_outer" not in dumped
    assert "participant_positions" not in dumped


def test_a_hop_records_the_boundary_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_relay_transport"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_relay_transport)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "plain" not in lowered
        assert "decrypt" not in lowered
        assert "nonce" not in lowered
        assert "signature" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    node_hop = _store(conn, hop="relay_node")
    _quiet(node_hop, "relay_node")
    before = _dump(conn)
    changes = conn.total_changes
    node_again = _store(conn, hop="relay_node")
    _quiet(node_again, "relay_node")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "deferred_hop", hop="relay_relay")
    _refuses(conn, "deferred_hop", hop="")
    _refuses(conn, "deferred_hop", hop=None)
    _refuses(conn, "deferred_hop", hop="client_node")
    _refuses(conn, "hop_open", hop_secured=False)
    _refuses(conn, "hop_open", hop_secured=None)
    _refuses(conn, "inner_open", inner_encrypted=False)
    _refuses(conn, "cannot_forward", relay_can_forward=False)
    _refuses(conn, "can_interpret", relay_can_decrypt=True)
    _refuses(conn, "can_interpret", relay_can_interpret=True)
    _refuses(conn, "plaintext", plaintext_on_relay=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CLIENT, NODE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "client_relay" in dumped
    assert "relay_node" in dumped
    assert "live_relay_transport" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("deferred_hop", {"hop": "relay_relay"}),
        ("deferred_hop", {"hop": ""}),
        ("deferred_hop", {"hop": None}),
        ("deferred_hop", {"hop": "client_node"}),
        ("hop_open", {"hop_secured": False}),
        ("inner_open", {"inner_encrypted": False}),
        ("cannot_forward", {"relay_can_forward": False}),
        ("can_interpret", {"relay_can_decrypt": True}),
        ("can_interpret", {"relay_can_interpret": True}),
        ("plaintext", {"plaintext_on_relay": True}),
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
    _refuses(conn, "deferred_hop", hop="relay_relay")
    _refuses(conn, "plaintext", plaintext_on_relay=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_relay_transport").fetchone()[0]
    assert count == 0
    assert "relay_relay" not in before


def test_a_result_that_is_not_a_hop_writes_nothing() -> None:
    original = live.check_relay_transport
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "transport"
        return result

    live.check_relay_transport = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_relay_transport = original
    assert created["kind"] == "transport"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_relay_transport
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_relay_transport = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_transport = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_relay_transport
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_relay_transport = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_transport = original
    assert _tables(conn) == []


def test_a_hop_that_cannot_forward_is_history_rewrite() -> None:
    original = live.check_relay_transport
    conn = _private()

    def stuck(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["can_forward"] = False
        return result

    live.check_relay_transport = stuck
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_transport = original
    assert _tables(conn) == []


def test_a_hop_that_can_interpret_is_history_rewrite() -> None:
    original = live.check_relay_transport
    conn = _private()

    def open_inner(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["can_interpret"] = True
        return result

    live.check_relay_transport = open_inner
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_transport = original
    assert _tables(conn) == []


def test_a_hop_outside_the_two_is_history_rewrite() -> None:
    original = live.check_relay_transport
    conn = _private()

    def deferred(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["hop"] = "relay_relay"
        return result

    live.check_relay_transport = deferred
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_transport = original
    assert _tables(conn) == []
    assert "relay_relay" not in _dump(conn)


def test_a_missing_hop_is_history_rewrite() -> None:
    original = live.check_relay_transport
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["hop"]
        return result

    live.check_relay_transport = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_transport = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_relay_transport
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["can_forward"] = "yes"
        return result

    live.check_relay_transport = noisy
    try:
        created = _store(conn)
    finally:
        live.check_relay_transport = original
    assert created["can_forward"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_transport
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_relay_transport = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_transport = original
    assert _tables(conn) == []


def test_plaintext_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_transport
    conn = _private()

    def plain(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["plaintext_on_relay"] = True
        return result

    live.check_relay_transport = plain
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_transport = original
    assert _tables(conn) == []


def test_a_decrypt_flag_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_transport
    conn = _private()

    def decrypts(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["relay_can_decrypt"] = True
        return result

    live.check_relay_transport = decrypts
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_transport = original
    assert _tables(conn) == []


def test_a_different_forward_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_transport (
            hop, can_forward, can_interpret, readable
        ) VALUES ('client_relay', 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("client_relay", 0, 0, 1)]


def test_a_different_interpret_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_transport (
            hop, can_forward, can_interpret, readable
        ) VALUES ('client_relay', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("client_relay", 1, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_transport (
            hop, can_forward, can_interpret, readable
        ) VALUES ('relay_node', 1, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", hop="relay_node")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("relay_node", 1, 0, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_relay_transport
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["plaintext"] = "leaked-plain"
        result["inner"] = "leaked-inner"
        result["can_interpret"] = False
        return result

    live.check_relay_transport = leaked
    try:
        created = _store(conn)
    finally:
        live.check_relay_transport = original
    assert created["kind"] == "relay_transport"
    assert _rows(conn) == [CLIENT]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_relay_transport SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_relay_transport")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CLIENT]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_relay_transport(conn, "client_relay")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
