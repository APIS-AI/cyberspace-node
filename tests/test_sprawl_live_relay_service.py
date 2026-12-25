"""A relay service is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_relay_service as live  # noqa: E402
import sprawl_relay_service as service  # noqa: E402


COLUMNS = [
    "relay_id",
    "qualification_mode",
    "qualified",
    "public_listing",
    "readable",
]

OFFICIAL = ("relay-service-1", "official", 1, 1, 1)
COMMUNITY = ("relay-service-1", "community", 1, 1, 1)
PRIVATE = ("relay-service-1", "private", 0, 0, 1)
DELISTED = ("relay-service-1", "delisted", 0, 0, 1)
OTHER = ("relay-service-2", "official", 1, 1, 1)

_FIELDS = {
    "relay_id": "relay-service-1",
    "relay_name": "name-service-secret",
    "relay_key_id": "key-service-secret",
    "public_key": "pk-service-secret",
    "status": "status-service-secret",
    "geographic_region": "region-service-secret",
    "software_version": "version-service-secret",
    "health_url": "https://health-service-secret.example/health",
    "operator_contact": "contact-service-secret",
    "created_at": "created-service-secret",
    "updated_at": "updated-service-secret",
    "qualification_mode": "official",
    "requires_social_identity": False,
    "service_identity_is_social": False,
    "issues_identity": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
    "stores_key": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-relay-service-")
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
    return live.store_relay_service(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT relay_id, qualification_mode, qualified, public_listing, readable
            FROM live_relay_service
            ORDER BY relay_id, qualification_mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except service.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    mode: str = "official",
    relay_id: str = "relay-service-1",
) -> None:
    public = mode in ("official", "community")
    assert result == {
        "kind": "relay_service",
        "readable": True,
        "stored": False,
        "qualified": public,
        "public_listing": public,
        "relay_id": relay_id,
        "qualification_mode": mode,
    }
    rendered = repr(result)
    assert "pk-service-secret" not in rendered
    assert "pk-service-again" not in rendered
    assert "name-service-secret" not in rendered
    assert "name-service-again" not in rendered
    assert "key-service-secret" not in rendered
    assert "health-service-secret" not in rendered
    assert "contact-service-secret" not in rendered
    assert "contact-service-again" not in rendered
    assert "created-service-secret" not in rendered
    assert "updated-service-secret" not in rendered
    assert "region-service-secret" not in rendered
    assert "version-service-secret" not in rendered
    assert "status-service-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "pk-service-secret" not in dumped
    assert "pk-service-again" not in dumped
    assert "name-service-secret" not in dumped
    assert "name-service-again" not in dumped
    assert "key-service-secret" not in dumped
    assert "key-service-again" not in dumped
    assert "health-service-secret" not in dumped
    assert "health-service-again" not in dumped
    assert "contact-service-secret" not in dumped
    assert "contact-service-again" not in dumped
    assert "created-service-secret" not in dumped
    assert "created-service-again" not in dumped
    assert "updated-service-secret" not in dumped
    assert "updated-service-again" not in dumped
    assert "region-service-secret" not in dumped
    assert "region-service-again" not in dumped
    assert "version-service-secret" not in dumped
    assert "status-service-secret" not in dumped
    assert "status-service-again" not in dumped
    assert "leaked-public-key" not in dumped
    assert "leaked-name" not in dumped
    assert "leaked-contact" not in dumped
    assert "plugin" not in dumped
    assert "public_key" not in dumped
    assert "relay_name" not in dumped
    assert "relay_key_id" not in dumped
    assert "health_url" not in dumped
    assert "operator_contact" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_relay_privacy" not in dumped
    assert "participant_positions" not in dumped


def test_a_service_records_the_relay_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_relay_service"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_relay_service)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "name" not in lowered
        assert "key" not in lowered
        assert "health" not in lowered
        assert "contact" not in lowered
        assert "region" not in lowered
        assert "version" not in lowered
        assert "status" not in lowered
        assert "url" not in lowered
        assert "time" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        relay_name="name-service-again",
        relay_key_id="key-service-again",
        public_key="pk-service-again",
        status="status-service-again",
        geographic_region="region-service-again",
        health_url="https://health-service-again.example/health",
        operator_contact="contact-service-again",
        created_at="created-service-again",
        updated_at="updated-service-again",
        stores_key=1,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    community = _store(conn, qualification_mode="community")
    _quiet(community, "community")
    before = _dump(conn)
    changes = conn.total_changes
    community_again = _store(
        conn,
        qualification_mode="community",
        public_key="pk-service-again",
    )
    _quiet(community_again, "community")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    private = _store(conn, qualification_mode="private")
    _quiet(private, "private")
    delisted = _store(conn, qualification_mode="delisted")
    _quiet(delisted, "delisted")
    other = _store(conn, relay_id="relay-service-2")
    _quiet(other, "official", "relay-service-2")
    before = _dump(conn)
    changes = conn.total_changes
    other_again = _store(
        conn,
        relay_id="relay-service-2",
        relay_name="name-service-again",
    )
    _quiet(other_again, "official", "relay-service-2")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "field_missing", relay_id="")
    _refuses(conn, "field_missing", public_key="")
    _refuses(conn, "field_missing", relay_name=None)
    _refuses(conn, "bad_qualification", qualification_mode="")
    _refuses(conn, "bad_qualification", qualification_mode="plugin")
    _refuses(conn, "bad_qualification", qualification_mode="Official")
    _refuses(conn, "social_identity", requires_social_identity=True)
    _refuses(conn, "social_identity", service_identity_is_social=True)
    _refuses(conn, "issues_identity", issues_identity=True)
    _refuses(conn, "stores_key", stores_key=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [COMMUNITY, DELISTED, OFFICIAL, PRIVATE, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_relay_service" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("field_missing", {"relay_id": ""}),
        ("field_missing", {"relay_id": None}),
        ("field_missing", {"relay_name": ""}),
        ("field_missing", {"relay_key_id": ""}),
        ("field_missing", {"public_key": ""}),
        ("field_missing", {"status": ""}),
        ("field_missing", {"geographic_region": ""}),
        ("field_missing", {"software_version": ""}),
        ("field_missing", {"health_url": ""}),
        ("field_missing", {"operator_contact": ""}),
        ("field_missing", {"created_at": ""}),
        ("field_missing", {"updated_at": None}),
        ("bad_qualification", {"qualification_mode": ""}),
        ("bad_qualification", {"qualification_mode": None}),
        ("bad_qualification", {"qualification_mode": "plugin"}),
        ("bad_qualification", {"qualification_mode": " "}),
        ("social_identity", {"requires_social_identity": True}),
        ("social_identity", {"service_identity_is_social": True}),
        ("issues_identity", {"issues_identity": True}),
        ("stores_key", {"stores_key": True}),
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
    _refuses(conn, "field_missing", public_key=None)
    _refuses(conn, "bad_qualification", qualification_mode="plugin")
    _refuses(conn, "stores_key", stores_key=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_relay_service").fetchone()[0]
    assert count == 0
    assert "pk-service-secret" not in before
    assert "plugin" not in before


def test_a_result_that_is_not_a_service_writes_nothing() -> None:
    original = live.check_relay_service
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "relay"
        return result

    live.check_relay_service = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_relay_service = original
    assert created["kind"] == "relay"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_relay_service = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_relay_service = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []


def test_a_qualified_bit_that_does_not_match_the_mode_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def unqualified(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["qualified"] = False
        return result

    live.check_relay_service = unqualified
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []


def test_a_listing_bit_that_does_not_match_the_mode_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def hidden(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["public_listing"] = False
        return result

    live.check_relay_service = hidden
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []


def test_a_private_listing_marked_public_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def published(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["public_listing"] = True
        return result

    live.check_relay_service = published
    try:
        _refuses(conn, "history_rewrite", qualification_mode="private")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []


def test_a_non_bool_qualified_bit_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["qualified"] = "yes"
        return result

    live.check_relay_service = named
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []


def test_a_mode_outside_the_four_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def deferred(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["qualification_mode"] = "plugin"
        result["qualified"] = False
        result["public_listing"] = False
        return result

    live.check_relay_service = deferred
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []
    assert "plugin" not in _dump(conn)


def test_a_missing_relay_id_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["relay_id"]
        return result

    live.check_relay_service = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_relay_service
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_relay_service = noisy
    try:
        created = _store(conn)
    finally:
        live.check_relay_service = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_relay_service = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []


def test_a_stored_key_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_service
    conn = _private()

    def keyed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stores_key"] = True
        return result

    live.check_relay_service = keyed
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_service = original
    assert _tables(conn) == []


def test_a_different_qualified_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_service (
            relay_id, qualification_mode, qualified, public_listing, readable
        ) VALUES ('relay-service-1', 'official', 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("relay-service-1", "official", 0, 1, 1)]


def test_a_different_listing_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_service (
            relay_id, qualification_mode, qualified, public_listing, readable
        ) VALUES ('relay-service-1', 'private', 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", qualification_mode="private")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("relay-service-1", "private", 0, 1, 1)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_relay_service
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["public_key"] = "leaked-public-key"
        result["relay_name"] = "leaked-name"
        result["operator_contact"] = "leaked-contact"
        result["health_url"] = "https://health-service-secret.example/health"
        result["stores_key"] = False
        return result

    live.check_relay_service = leaked
    try:
        created = _store(conn)
    finally:
        live.check_relay_service = original
    assert created["kind"] == "relay_service"
    assert created["relay_id"] == "relay-service-1"
    assert created["qualification_mode"] == "official"
    assert created["qualified"] is True
    assert created["public_listing"] is True
    assert created["stored"] is False
    assert _rows(conn) == [OFFICIAL]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "public_key" not in dumped
    assert "relay_name" not in dumped


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "field_missing", relay_id="")
    assert "live_relay_service" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [OFFICIAL]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_relay_service SET readable = 0",
        "DELETE FROM live_relay_service",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_relay_service_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_relay_service(conn, "relay-service-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("relay_service")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_key_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_relay_service.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "relay_id text not null" in schema
    assert "qualification_mode text not null" in schema
    assert "qualified integer not null" in schema
    assert "public_listing integer not null" in schema
    assert "readable integer not null" in schema
    assert "public_key" not in schema
    assert "relay_name" not in schema
    assert "relay_key" not in schema
    assert "health" not in schema
    assert "contact" not in schema
    assert "region" not in schema
    assert "version" not in schema
    assert "status" not in schema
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
    again = _store(conn, public_key="pk-service-again", relay_name="name-service-again")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OFFICIAL]
    seen = _store(conn, qualification_mode="community")
    _quiet(seen, "community")
    before = _dump(conn)
    changes = conn.total_changes
    seen_again = _store(
        conn,
        qualification_mode="community",
        operator_contact="contact-service-again",
    )
    _quiet(seen_again, "community")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [COMMUNITY, OFFICIAL]
