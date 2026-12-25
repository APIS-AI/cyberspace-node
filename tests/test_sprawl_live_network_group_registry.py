"""A network-group registry claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_network_group_registry as live  # noqa: E402
import sprawl_network_group_registry as group_check  # noqa: E402


COLUMNS = [
    "kind",
    "registered",
    "governs_roles",
    "readable",
]

CLAIM = ("network_group_registry", 0, 0, 1)

_FIELDS = {
    "group_id": "group-registry-secret",
    "group_key": "key-registry-secret",
    "display_name": "name-registry-secret",
    "owner_identity_id": "owner-registry-secret",
    "visibility": "visibility-registry-secret",
    "metadata": {"note": "meta-registry-secret"},
    "cross_node_membership": False,
    "role_governance": False,
    "includes_private_key": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-network-group-")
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
    return live.store_network_group_registry(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, registered, governs_roles, readable
            FROM live_network_group_registry
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except group_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    group_id: str = "group-registry-secret",
) -> None:
    assert result == {
        "kind": "network_group_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "governs_roles": False,
        "group_id": group_id,
    }
    assert "group_key" not in result
    assert "display_name" not in result
    assert "owner_identity_id" not in result
    assert "visibility" not in result
    assert "metadata" not in result
    assert "cross_node_membership" not in result
    assert "role_governance" not in result
    rendered = repr(result)
    assert "key-registry-secret" not in rendered
    assert "name-registry-secret" not in rendered
    assert "owner-registry-secret" not in rendered
    assert "visibility-registry-secret" not in rendered
    assert "meta-registry-secret" not in rendered
    assert "key-registry-again" not in rendered
    assert "name-registry-again" not in rendered
    assert "owner-registry-again" not in rendered
    assert "visibility-registry-again" not in rendered
    assert "meta-registry-again" not in rendered
    assert "deferred-group-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "group-registry-secret" not in dumped
    assert "key-registry-secret" not in dumped
    assert "name-registry-secret" not in dumped
    assert "owner-registry-secret" not in dumped
    assert "visibility-registry-secret" not in dumped
    assert "meta-registry-secret" not in dumped
    assert "group-registry-again" not in dumped
    assert "key-registry-again" not in dumped
    assert "name-registry-again" not in dumped
    assert "owner-registry-again" not in dumped
    assert "visibility-registry-again" not in dumped
    assert "meta-registry-again" not in dumped
    assert "deferred-group-secret" not in dumped
    assert "group_id" not in dumped
    assert "group_key" not in dumped
    assert "display_name" not in dumped
    assert "owner_identity_id" not in dumped
    assert "visibility" not in dumped
    assert "metadata" not in dumped
    assert "cross_node_membership" not in dumped
    assert "role_governance" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_node_registry" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_policy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_network_group_registry"]
    names = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(live_network_group_registry)"
        )
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "group" not in lowered
        assert "key" not in lowered
        assert "name" not in lowered
        assert "owner" not in lowered
        assert "visibility" not in lowered
        assert "metadata" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        group_id="group-registry-again",
        group_key="key-registry-again",
        display_name="name-registry-again",
        owner_identity_id="owner-registry-again",
        visibility="visibility-registry-again",
        metadata={"note": "meta-registry-again"},
    )
    _quiet(again, group_id="group-registry-again")
    spaced = _store(conn, group_id="   ")
    _quiet(spaced, group_id="   ")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_group", group_id="")
    _refuses(conn, "bad_group", group_id=None)
    _refuses(conn, "bad_group", group_id=1)
    _refuses(conn, "bad_group_key", group_key="")
    _refuses(conn, "bad_group_key", group_key=None)
    _refuses(conn, "bad_name", display_name="")
    _refuses(conn, "bad_name", display_name=1)
    _refuses(conn, "bad_owner", owner_identity_id="")
    _refuses(conn, "bad_owner", owner_identity_id=None)
    _refuses(conn, "bad_visibility", visibility="")
    _refuses(conn, "bad_visibility", visibility=None)
    _refuses(conn, "bad_metadata", metadata=[])
    _refuses(conn, "bad_metadata", metadata=None)
    _refuses(conn, "bad_metadata", metadata="meta-registry-secret")
    _refuses(conn, "deferred", cross_node_membership=True)
    _refuses(conn, "deferred", role_governance=True)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", cross_node_membership="deferred-group-secret")
    _refuses(conn, "dishonest_claim", role_governance=1)
    _refuses(conn, "dishonest_claim", includes_private_key=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CLAIM]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_network_group_registry" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_group", {"group_id": ""}),
        ("bad_group", {"group_id": None}),
        ("bad_group", {"group_id": 1}),
        ("bad_group_key", {"group_key": ""}),
        ("bad_group_key", {"group_key": None}),
        ("bad_name", {"display_name": ""}),
        ("bad_name", {"display_name": 1}),
        ("bad_owner", {"owner_identity_id": ""}),
        ("bad_owner", {"owner_identity_id": None}),
        ("bad_visibility", {"visibility": ""}),
        ("bad_visibility", {"visibility": None}),
        ("bad_metadata", {"metadata": []}),
        ("bad_metadata", {"metadata": None}),
        ("bad_metadata", {"metadata": "meta-registry-secret"}),
        ("deferred", {"cross_node_membership": True}),
        ("deferred", {"role_governance": True}),
        ("private_key", {"includes_private_key": True}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 0}),
        ("dishonest_claim", {"routes_sol": "no"}),
        ("dishonest_claim", {"cross_node_membership": "deferred-group-secret"}),
        ("dishonest_claim", {"role_governance": 1}),
        ("dishonest_claim", {"includes_private_key": None}),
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
    _refuses(conn, "bad_group", group_id="")
    _refuses(conn, "deferred", cross_node_membership=True)
    _refuses(conn, "deferred", role_governance=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_network_group_registry"
    ).fetchone()[0]
    assert count == 0
    assert "group-registry-secret" not in before
    assert "deferred-group-secret" not in before


def test_a_result_that_is_not_the_group_writes_nothing() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "group"
        return result

    live.check_network_group_registry = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_network_group_registry = original
    assert created["kind"] == "group"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_network_group_registry = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_network_group_registry = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_network_group_registry = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_network_group_registry = original
    assert _tables(conn) == []


def test_a_missing_registered_bit_writes_nothing() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["registered"]
        return result

    live.check_network_group_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_network_group_registry = original
    assert "registered" not in created
    assert _tables(conn) == []


def test_a_registered_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def registered(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = True
        return result

    live.check_network_group_registry = registered
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_network_group_registry = original
    assert _tables(conn) == []


def test_a_registered_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = "yes"
        return result

    live.check_network_group_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_network_group_registry = original
    assert created["registered"] == "yes"
    assert _tables(conn) == []


def test_a_missing_governs_roles_bit_writes_nothing() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["governs_roles"]
        return result

    live.check_network_group_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_network_group_registry = original
    assert "governs_roles" not in created
    assert _tables(conn) == []


def test_a_governs_roles_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def governs(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["governs_roles"] = True
        return result

    live.check_network_group_registry = governs
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_network_group_registry = original
    assert _tables(conn) == []


def test_a_governs_roles_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["governs_roles"] = "yes"
        return result

    live.check_network_group_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_network_group_registry = original
    assert created["governs_roles"] == "yes"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_network_group_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_network_group_registry = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_network_group_registry = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_network_group_registry = original
    assert _tables(conn) == []


def test_a_different_registered_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_network_group_registry (
            kind, registered, governs_roles, readable
        ) VALUES ('network_group_registry', 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("network_group_registry", 1, 0, 1)]


def test_a_different_governs_roles_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_network_group_registry (
            kind, registered, governs_roles, readable
        ) VALUES ('network_group_registry', 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("network_group_registry", 0, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_network_group_registry (
            kind, registered, governs_roles, readable
        ) VALUES ('network_group_registry', 0, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("network_group_registry", 0, 0, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_network_group_registry
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["group_key"] = "key-registry-secret"
        result["display_name"] = "name-registry-secret"
        result["owner_identity_id"] = "owner-registry-secret"
        result["visibility"] = "visibility-registry-secret"
        result["metadata"] = {"note": "meta-registry-secret"}
        result["cross_node_membership"] = "deferred-group-secret"
        return result

    live.check_network_group_registry = leaked
    try:
        created = _store(conn)
    finally:
        live.check_network_group_registry = original
    assert created["kind"] == "network_group_registry"
    assert created["group_id"] == "group-registry-secret"
    assert created["registered"] is False
    assert created["governs_roles"] is False
    assert _rows(conn) == [CLAIM]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute(
            "UPDATE live_network_group_registry SET readable = 0"
        )
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_network_group_registry")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CLAIM]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_network_group_registry(conn, "group-registry-secret")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
