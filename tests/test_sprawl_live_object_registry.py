"""An object-registry claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_object_registry as live  # noqa: E402
import sprawl_object_registry as object_check  # noqa: E402


COLUMNS = [
    "kind",
    "registered",
    "federated",
    "interpreted",
    "envelope_opaque",
    "readable",
]

CLAIM = ("object_registry", 0, 0, 0, 1, 1)

_FIELDS = {
    "object_id": "object-registry-secret",
    "owner_identity_id": "owner-object-secret",
    "kind_label": "kind-object-secret",
    "state_envelope": "envelope-object-secret",
    "position": {"x": 41.5, "y": 2, "z": -3},
    "history_pointer": "history-object-secret",
    "interpret": False,
    "federate": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-object-registry-")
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
    return live.store_object_registry(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, registered, federated, interpreted,
                envelope_opaque, readable
            FROM live_object_registry
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except object_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "object_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "federated": False,
        "interpreted": False,
        "envelope_opaque": True,
    }
    assert "object_id" not in result
    assert "owner_identity_id" not in result
    assert "kind_label" not in result
    assert "state_envelope" not in result
    assert "position" not in result
    assert "history_pointer" not in result
    rendered = repr(result)
    assert "object-registry-secret" not in rendered
    assert "owner-object-secret" not in rendered
    assert "kind-object-secret" not in rendered
    assert "envelope-object-secret" not in rendered
    assert "history-object-secret" not in rendered
    assert "object-registry-again" not in rendered
    assert "owner-object-again" not in rendered
    assert "kind-object-again" not in rendered
    assert "envelope-object-again" not in rendered
    assert "history-object-again" not in rendered
    assert "41.5" not in rendered


def _stays_off(dumped: str) -> None:
    assert "object-registry-secret" not in dumped
    assert "owner-object-secret" not in dumped
    assert "kind-object-secret" not in dumped
    assert "envelope-object-secret" not in dumped
    assert "history-object-secret" not in dumped
    assert "object-registry-again" not in dumped
    assert "owner-object-again" not in dumped
    assert "kind-object-again" not in dumped
    assert "envelope-object-again" not in dumped
    assert "history-object-again" not in dumped
    assert "41.5" not in dumped
    assert "object_id" not in dumped
    assert "owner_identity_id" not in dumped
    assert "kind_label" not in dumped
    assert "state_envelope" not in dumped
    assert "history_pointer" not in dumped
    assert "external_interpretation" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_network_group_registry" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_policy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_object_registry"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_object_registry)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "object_id" not in lowered
        assert "owner" not in lowered
        assert "label" not in lowered
        assert "state" not in lowered
        assert "position" not in lowered
        assert "history" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        object_id="object-registry-again",
        owner_identity_id="owner-object-again",
        kind_label="kind-object-again",
        state_envelope="envelope-object-again",
        position={"x": 9, "y": 8, "z": 7},
        history_pointer="history-object-again",
    )
    _quiet(again)
    spaced = _store(conn, object_id="   ", position=None, history_pointer=None)
    _quiet(spaced)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_object", object_id="")
    _refuses(conn, "bad_object", object_id=None)
    _refuses(conn, "bad_object", object_id=1)
    _refuses(conn, "bad_owner", owner_identity_id="")
    _refuses(conn, "bad_owner", owner_identity_id=None)
    _refuses(conn, "bad_kind", kind_label="")
    _refuses(conn, "bad_kind", kind_label=1)
    _refuses(conn, "bad_envelope", state_envelope="")
    _refuses(conn, "bad_envelope", state_envelope=None)
    _refuses(conn, "bad_position", position=[])
    _refuses(conn, "bad_position", position={"x": 1, "y": 2})
    _refuses(conn, "bad_position", position={"x": True, "y": 2, "z": 3})
    _refuses(conn, "bad_position", position={"x": "1", "y": 2, "z": 3})
    _refuses(conn, "bad_history", history_pointer="")
    _refuses(conn, "bad_history", history_pointer=1)
    _refuses(conn, "external_interpretation", interpret=True)
    _refuses(conn, "deferred", federate=True)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", interpret=1)
    _refuses(conn, "dishonest_claim", federate="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CLAIM]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_object_registry" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_object", {"object_id": ""}),
        ("bad_object", {"object_id": None}),
        ("bad_object", {"object_id": 1}),
        ("bad_owner", {"owner_identity_id": ""}),
        ("bad_owner", {"owner_identity_id": None}),
        ("bad_kind", {"kind_label": ""}),
        ("bad_kind", {"kind_label": 1}),
        ("bad_envelope", {"state_envelope": ""}),
        ("bad_envelope", {"state_envelope": None}),
        ("bad_position", {"position": []}),
        ("bad_position", {"position": {"x": 1, "y": 2}}),
        ("bad_position", {"position": {"x": True, "y": 2, "z": 3}}),
        ("bad_position", {"position": {"x": "1", "y": 2, "z": 3}}),
        ("bad_history", {"history_pointer": ""}),
        ("bad_history", {"history_pointer": 1}),
        ("external_interpretation", {"interpret": True}),
        ("deferred", {"federate": True}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 0}),
        ("dishonest_claim", {"routes_sol": "no"}),
        ("dishonest_claim", {"interpret": 1}),
        ("dishonest_claim", {"federate": "yes"}),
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
    _refuses(conn, "bad_object", object_id="")
    _refuses(conn, "external_interpretation", interpret=True)
    _refuses(conn, "deferred", federate=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_object_registry"
    ).fetchone()[0]
    assert count == 0
    assert "object-registry-secret" not in before
    assert "envelope-object-secret" not in before


def test_a_result_that_is_not_the_object_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "object"
        return result

    live.check_object_registry = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert created["kind"] == "object"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_object_registry
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_object_registry = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_object_registry = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_object_registry
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_object_registry = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_object_registry = original
    assert _tables(conn) == []


def test_a_missing_registered_bit_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["registered"]
        return result

    live.check_object_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert "registered" not in created
    assert _tables(conn) == []


def test_a_registered_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_object_registry
    conn = _private()

    def registered(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = True
        return result

    live.check_object_registry = registered
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_object_registry = original
    assert _tables(conn) == []


def test_a_registered_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = "yes"
        return result

    live.check_object_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert created["registered"] == "yes"
    assert _tables(conn) == []


def test_a_missing_federated_bit_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["federated"]
        return result

    live.check_object_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert "federated" not in created
    assert _tables(conn) == []


def test_a_federated_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_object_registry
    conn = _private()

    def federated(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["federated"] = True
        return result

    live.check_object_registry = federated
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_object_registry = original
    assert _tables(conn) == []


def test_a_federated_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["federated"] = "yes"
        return result

    live.check_object_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert created["federated"] == "yes"
    assert _tables(conn) == []


def test_a_missing_interpreted_bit_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["interpreted"]
        return result

    live.check_object_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert "interpreted" not in created
    assert _tables(conn) == []


def test_an_interpreted_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_object_registry
    conn = _private()

    def interpreted(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["interpreted"] = True
        return result

    live.check_object_registry = interpreted
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_object_registry = original
    assert _tables(conn) == []


def test_an_interpreted_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["interpreted"] = "yes"
        return result

    live.check_object_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert created["interpreted"] == "yes"
    assert _tables(conn) == []


def test_a_missing_opaque_bit_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["envelope_opaque"]
        return result

    live.check_object_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert "envelope_opaque" not in created
    assert _tables(conn) == []


def test_an_opaque_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_object_registry
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["envelope_opaque"] = False
        return result

    live.check_object_registry = clear
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_object_registry = original
    assert _tables(conn) == []


def test_an_opaque_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["envelope_opaque"] = "yes"
        return result

    live.check_object_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert created["envelope_opaque"] == "yes"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_object_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_object_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_object_registry
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_object_registry = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_object_registry = original
    assert _tables(conn) == []


def test_a_different_registered_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_object_registry (
            kind, registered, federated, interpreted,
            envelope_opaque, readable
        ) VALUES ('object_registry', 1, 0, 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("object_registry", 1, 0, 0, 1, 1)]


def test_a_different_federated_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_object_registry (
            kind, registered, federated, interpreted,
            envelope_opaque, readable
        ) VALUES ('object_registry', 0, 1, 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("object_registry", 0, 1, 0, 1, 1)]


def test_a_different_interpreted_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_object_registry (
            kind, registered, federated, interpreted,
            envelope_opaque, readable
        ) VALUES ('object_registry', 0, 0, 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("object_registry", 0, 0, 1, 1, 1)]


def test_a_different_opaque_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_object_registry (
            kind, registered, federated, interpreted,
            envelope_opaque, readable
        ) VALUES ('object_registry', 0, 0, 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("object_registry", 0, 0, 0, 0, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_object_registry (
            kind, registered, federated, interpreted,
            envelope_opaque, readable
        ) VALUES ('object_registry', 0, 0, 0, 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("object_registry", 0, 0, 0, 1, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_object_registry
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["object_id"] = "object-registry-secret"
        result["owner_identity_id"] = "owner-object-secret"
        result["kind_label"] = "kind-object-secret"
        result["state_envelope"] = "envelope-object-secret"
        result["position"] = {"x": 41.5, "y": 2, "z": -3}
        result["history_pointer"] = "history-object-secret"
        return result

    live.check_object_registry = leaked
    try:
        created = _store(conn)
    finally:
        live.check_object_registry = original
    assert created["kind"] == "object_registry"
    assert created["registered"] is False
    assert created["federated"] is False
    assert created["interpreted"] is False
    assert created["envelope_opaque"] is True
    assert _rows(conn) == [CLAIM]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_object_registry SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_object_registry")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CLAIM]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_object_registry(  # type: ignore[misc]
            conn,
            "object-registry-secret",
            "owner-object-secret",
            "kind-object-secret",
            "envelope-object-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
