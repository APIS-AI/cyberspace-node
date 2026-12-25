"""A relay privacy claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_relay_privacy as live  # noqa: E402
import sprawl_relay_privacy as privacy  # noqa: E402


COLUMNS = [
    "mode",
    "privacy_from_node",
    "anonymity_from_relay",
    "readable",
]

DIRECT = ("direct", 0, 0, 1)
SINGLE = ("single_hop", 1, 0, 1)
BLIND = ("blind_single_hop", 1, 0, 1)

_DIRECT = {
    "mode": "direct",
    "node_sees_client_ip": True,
    "node_sees_relay_ip": False,
    "relay_sees_client_ip": False,
    "relay_sees_destination": False,
    "relay_sees_plaintext": False,
    "relay_sees_identity_id": False,
    "claims_anonymity_from_relay": False,
    "token_in_hot_path": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_SINGLE = {
    "mode": "single_hop",
    "node_sees_client_ip": False,
    "node_sees_relay_ip": True,
    "relay_sees_client_ip": True,
    "relay_sees_destination": True,
    "relay_sees_plaintext": False,
    "relay_sees_identity_id": False,
    "claims_anonymity_from_relay": False,
    "token_in_hot_path": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_BLIND = {
    "mode": "blind_single_hop",
    "node_sees_client_ip": False,
    "node_sees_relay_ip": True,
    "relay_sees_client_ip": True,
    "relay_sees_destination": True,
    "relay_sees_plaintext": False,
    "relay_sees_identity_id": False,
    "relay_sees_session_id": True,
    "claims_anonymity_from_relay": False,
    "token_in_hot_path": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_CLAIMS = {
    "direct": _DIRECT,
    "single_hop": _SINGLE,
    "blind_single_hop": _BLIND,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-relay-privacy-")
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
    mode = overrides.get("mode", "direct")
    if type(mode) is not str or mode not in _CLAIMS:
        fields = dict(_DIRECT)
    else:
        fields = dict(_CLAIMS[mode])
    fields.update(overrides)
    return live.store_relay_privacy(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT mode, privacy_from_node, anonymity_from_relay, readable
            FROM live_relay_privacy
            ORDER BY mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except privacy.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], mode: str = "direct") -> None:
    privacy_from_node = mode != "direct"
    assert result["kind"] == "relay_privacy"
    assert result["mode"] == mode
    assert result["privacy_from_node"] is privacy_from_node
    assert result["anonymity_from_relay"] is False
    assert result["readable"] is True
    assert result["stored"] is False
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "node_sees_client_ip" not in result
    assert "node_sees_relay_ip" not in result
    assert "relay_sees_client_ip" not in result
    assert "relay_sees_destination" not in result
    assert "relay_sees_plaintext" not in result
    assert "relay_sees_identity_id" not in result
    assert "relay_sees_session_id" not in result
    assert "claims_anonymity_from_relay" not in result
    assert "token_in_hot_path" not in result
    assert "signature" not in result
    assert "balance" not in result
    rendered = repr(result)
    assert "session-privacy-secret" not in rendered
    assert "client-address-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "session-privacy-secret" not in dumped
    assert "client-address-secret" not in dumped
    assert "identity-privacy-secret" not in dumped
    assert "graph_hiding" not in dumped
    assert "node_sees_client_ip" not in dumped
    assert "relay_sees_client_ip" not in dumped
    assert "relay_sees_identity_id" not in dumped
    assert "relay_sees_session_id" not in dumped
    assert "claims_anonymity_from_relay" not in dumped
    assert "token_in_hot_path" not in dumped
    assert "plaintext" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_envelope_delta" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_mode_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_relay_privacy"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_relay_privacy)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "session" not in lowered
        assert "identity" not in lowered
        assert "plaintext" not in lowered
        assert "token" not in lowered
        assert "client" not in lowered
        assert "destination" not in lowered
        assert "ip" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, relay_sees_session_id=True)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    hidden = _store(conn, mode="single_hop")
    _quiet(hidden, "single_hop")
    before = _dump(conn)
    changes = conn.total_changes
    seen = _store(
        conn,
        mode="single_hop",
        relay_sees_identity_id=True,
        relay_sees_session_id=False,
    )
    _quiet(seen, "single_hop")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    blind = _store(conn, mode="blind_single_hop")
    _quiet(blind, "blind_single_hop")
    before = _dump(conn)
    changes = conn.total_changes
    blind_again = _store(conn, mode="blind_single_hop")
    _quiet(blind_again, "blind_single_hop")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_mode", mode=None)
    _refuses(conn, "bad_mode", mode="")
    _refuses(conn, "bad_mode", mode="   ")
    _refuses(conn, "deferred_mode", mode="graph_hiding")
    _refuses(conn, "deferred_mode", mode="multi_hop")
    _refuses(conn, "plaintext", relay_sees_plaintext=True)
    _refuses(conn, "token_hot_path", token_in_hot_path=True)
    _refuses(conn, "dishonest_claim", claims_anonymity_from_relay=True)
    _refuses(conn, "dishonest_claim", relay_sees_session_id="session-privacy-secret")
    _refuses(conn, "dishonest_claim", mode="single_hop", relay_sees_identity_id=1)
    _refuses(
        conn,
        "dishonest_claim",
        mode="blind_single_hop",
        relay_sees_identity_id=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [BLIND, DIRECT, SINGLE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_relay_privacy" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_mode", {"mode": None}),
        ("bad_mode", {"mode": ""}),
        ("bad_mode", {"mode": "\n"}),
        ("deferred_mode", {"mode": "onion"}),
        ("deferred_mode", {"mode": "mixnet"}),
        ("plaintext", {"relay_sees_plaintext": True}),
        ("token_hot_path", {"token_in_hot_path": True}),
        ("dishonest_claim", {"node_sees_client_ip": False}),
        ("dishonest_claim", {"claims_anonymity_from_relay": True}),
        ("dishonest_claim", {"relay_sees_session_id": "session-privacy-secret"}),
        ("dishonest_claim", {"token_in_hot_path": 1}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
        (
            "dishonest_claim",
            {"mode": "single_hop", "node_sees_client_ip": True},
        ),
        (
            "dishonest_claim",
            {"mode": "blind_single_hop", "relay_sees_session_id": False},
        ),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "plaintext", mode="single_hop", relay_sees_plaintext=True)
    _refuses(conn, "deferred_mode", mode="graph_hiding")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_relay_privacy").fetchone()[0]
    assert count == 0
    assert "session-privacy-secret" not in before
    assert "graph_hiding" not in before


def test_a_result_that_is_not_privacy_writes_nothing() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "relay"
        return result

    live.check_relay_privacy = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_relay_privacy = original
    assert created["kind"] == "relay"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_relay_privacy = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_privacy = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_relay_privacy = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_privacy = original
    assert _tables(conn) == []


def test_an_anonymity_bit_is_history_rewrite() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def anonymous(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["anonymity_from_relay"] = True
        return result

    live.check_relay_privacy = anonymous
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_privacy = original
    assert _tables(conn) == []


def test_a_privacy_bit_that_does_not_match_the_mode_is_history_rewrite() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def private_direct(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["privacy_from_node"] = True
        return result

    live.check_relay_privacy = private_direct
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_privacy = original
    assert _tables(conn) == []


def test_a_non_bool_privacy_bit_is_history_rewrite() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["privacy_from_node"] = "yes"
        return result

    live.check_relay_privacy = named
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_privacy = original
    assert _tables(conn) == []


def test_a_mode_outside_the_three_is_history_rewrite() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def deferred(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["mode"] = "graph_hiding"
        return result

    live.check_relay_privacy = deferred
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_privacy = original
    assert _tables(conn) == []
    assert "graph_hiding" not in _dump(conn)


def test_a_missing_mode_is_history_rewrite() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["mode"]
        return result

    live.check_relay_privacy = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_privacy = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_relay_privacy = noisy
    try:
        created = _store(conn)
    finally:
        live.check_relay_privacy = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_relay_privacy = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_privacy = original
    assert _tables(conn) == []


def test_a_different_privacy_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_privacy (
            mode, privacy_from_node, anonymity_from_relay, readable
        ) VALUES ('direct', 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("direct", 1, 0, 1)]


def test_a_different_anonymity_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_privacy (
            mode, privacy_from_node, anonymity_from_relay, readable
        ) VALUES ('single_hop', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", mode="single_hop")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("single_hop", 1, 1, 1)]


def test_a_leaked_claim_stays_off_the_row() -> None:
    original = live.check_relay_privacy
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_sees_client_ip"] = True
        result["relay_sees_identity_id"] = False
        result["relay_sees_session_id"] = "session-privacy-secret"
        result["client_address"] = "client-address-secret"
        result["identity_id"] = "identity-privacy-secret"
        result["token_in_hot_path"] = False
        return result

    live.check_relay_privacy = leaked
    try:
        created = _store(conn)
    finally:
        live.check_relay_privacy = original
    assert created["kind"] == "relay_privacy"
    assert created["mode"] == "direct"
    assert created["privacy_from_node"] is False
    assert created["anonymity_from_relay"] is False
    assert created["stored"] is False
    assert _rows(conn) == [DIRECT]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "node_sees_client_ip" not in dumped
    assert "relay_sees_identity_id" not in dumped


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "bad_mode", mode="")
    assert "live_relay_privacy" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [DIRECT]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_relay_privacy SET readable = 0",
        "DELETE FROM live_relay_privacy",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_relay_privacy_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_relay_privacy(conn, "direct")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("relay_privacy")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_claim_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_relay_privacy.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "mode text not null" in schema
    assert "privacy_from_node integer not null" in schema
    assert "anonymity_from_relay integer not null" in schema
    assert "readable integer not null" in schema
    assert "session" not in schema
    assert "identity" not in schema
    assert "plaintext" not in schema
    assert "token" not in schema
    assert "client" not in schema
    assert "lamport" not in schema
    assert "balance" not in schema
    assert "signature" not in schema
    assert "fee" not in schema


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, relay_sees_session_id=False)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DIRECT]
    seen = _store(conn, mode="single_hop", relay_sees_identity_id=True)
    _quiet(seen, "single_hop")
    before = _dump(conn)
    changes = conn.total_changes
    seen_again = _store(
        conn,
        mode="single_hop",
        relay_sees_identity_id=False,
        relay_sees_session_id=True,
    )
    _quiet(seen_again, "single_hop")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DIRECT, SINGLE]
