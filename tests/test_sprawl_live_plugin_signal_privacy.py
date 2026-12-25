"""A plugin-signal-privacy claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_signal_privacy as live  # noqa: E402
import sprawl_plugin_signal_privacy as privacy_check  # noqa: E402


COLUMNS = [
    "kind",
    "classification",
    "delivered",
    "body_stored",
    "readable",
]

STRUCTURAL = ("plugin_signal_privacy", "structural", 1, 0, 1)
VISIBLE = ("plugin_signal_privacy", "identity_visible", 1, 0, 1)
HIGH = ("plugin_signal_privacy", "high_privilege", 1, 0, 1)

_OTHER = (
    ("identity_visible", "room.on_join_request", "permission-visible"),
    ("high_privilege", "permission.on_revoked", "permission-high"),
)

_SIGNALS = (
    "room.on_policy_change",
    "room.on_join_request",
    "object.on_state_change",
    "permission.on_revoked",
    "plugin.on_disable",
)

_PERMISSIONS = (
    "permission-secret",
    "permission-again",
    "room.policy_inspect",
)

_INPUT = {
    "signal": "room.on_policy_change",
    "privacy": "structural",
    "permission": "permission-secret",
    "has_permission": True,
    "dumps_private": False,
    "relaxes_baseline": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-signal-privacy-")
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
    fields = dict(_INPUT)
    fields.update(overrides)
    return live.store_plugin_signal_privacy(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, classification, delivered, body_stored, readable
            FROM live_plugin_signal_privacy
            ORDER BY classification
            """
        )
    ]


def _row(classification: str) -> tuple[object, ...]:
    return (
        "plugin_signal_privacy",
        classification,
        1,
        0,
        1,
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except privacy_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    classification: str = "structural",
) -> None:
    assert result == {
        "kind": "plugin_signal_privacy",
        "readable": True,
        "stored": False,
        "classification": classification,
        "delivered": True,
        "body_stored": False,
    }
    assert "signal" not in result
    assert "privacy" not in result
    assert "permission" not in result
    assert "has_permission" not in result
    assert "dumps_private" not in result
    assert "relaxes_baseline" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "permission-secret" not in rendered
    assert "permission-again" not in rendered
    assert "permission-visible" not in rendered
    assert "permission-high" not in rendered
    assert "privacy-unstored" not in rendered
    assert "room.on_policy_change" not in rendered
    assert "room.on_join_request" not in rendered
    assert "object.on_state_change" not in rendered
    assert "permission.on_revoked" not in rendered


def _stays_off(dumped: str) -> None:
    assert "permission-secret" not in dumped
    assert "permission-again" not in dumped
    assert "permission-visible" not in dumped
    assert "permission-high" not in dumped
    assert "privacy-unstored" not in dumped
    assert "room.on_policy_change" not in dumped
    assert "room.on_join_request" not in dumped
    assert "object.on_state_change" not in dumped
    assert "permission.on_revoked" not in dumped
    assert "plugin.on_disable" not in dumped
    assert "room.policy_inspect" not in dumped
    assert "room.join_request_inspect" not in dumped
    assert "room.message_inspect" not in dumped
    assert "dumps_private" not in dumped
    assert "relaxes_baseline" not in dumped
    assert "has_permission" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_signal", signal="")
    _refuses(conn, "bad_signal", signal=None)
    _refuses(conn, "bad_signal", signal=1)
    _refuses(conn, "bad_signal", signal="room.join")
    _refuses(conn, "bad_signal", signal="room.on_")
    _refuses(conn, "bad_signal", signal=".on_join")
    _refuses(conn, "bad_signal", signal="room.on_join-request")
    _refuses(conn, "bad_signal", signal="room.on_join1")
    _refuses(conn, "bad_signal", signal="room.on_join.extra")
    _refuses(conn, "bad_signal", signal="r\u00f6m.on_join")
    _refuses(conn, "bad_signal", signal="privacy-unstored")
    _refuses(
        conn,
        "bad_signal",
        signal="",
        privacy="secret",
        permission="",
        has_permission=False,
    )
    _refuses(conn, "bad_privacy", privacy="secret")
    _refuses(conn, "bad_privacy", privacy="")
    _refuses(conn, "bad_privacy", privacy=None)
    _refuses(conn, "bad_privacy", privacy=1)
    _refuses(conn, "bad_privacy", privacy="Structural")
    _refuses(conn, "bad_privacy", privacy="privacy-unstored")
    _refuses(conn, "bad_privacy", privacy="secret", permission="")
    _refuses(conn, "bad_permission", permission="")
    _refuses(conn, "bad_permission", permission=None)
    _refuses(conn, "bad_permission", permission=1)
    _refuses(conn, "bad_permission", permission="", has_permission=False)
    _refuses(conn, "dishonest_claim", has_permission=1)
    _refuses(conn, "dishonest_claim", has_permission=None)
    _refuses(conn, "dishonest_claim", has_permission="yes")
    _refuses(conn, "dishonest_claim", has_permission="permission-secret")
    _refuses(
        conn,
        "dishonest_claim",
        has_permission=1,
        relaxes_baseline=True,
    )
    _refuses(conn, "permission_denied", has_permission=False)
    _refuses(
        conn,
        "permission_denied",
        has_permission=False,
        dumps_private=True,
        relaxes_baseline=True,
    )
    _refuses(conn, "relaxed", relaxes_baseline=True)
    _refuses(
        conn,
        "relaxed",
        relaxes_baseline=True,
        dumps_private=True,
        holds_sol=True,
    )
    _refuses(conn, "private_dump", dumps_private=True)
    _refuses(conn, "private_dump", dumps_private=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", relaxes_baseline="yes")
    _refuses(conn, "dishonest_claim", relaxes_baseline=1)
    _refuses(conn, "dishonest_claim", relaxes_baseline=None)
    _refuses(conn, "dishonest_claim", dumps_private=None)
    _refuses(conn, "dishonest_claim", dumps_private=1)
    _refuses(conn, "dishonest_claim", dumps_private="permission-secret")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_signal_privacy"]
    names = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(live_plugin_signal_privacy)"
        )
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "key" not in lowered
        assert "signal" not in lowered
        assert "privacy" not in lowered
        assert "permission" not in lowered
        assert "dump" not in lowered
        assert "baseline" not in lowered
        assert "payload" not in lowered
        assert "scope" not in lowered
        assert "room" not in lowered
        assert "plugin" not in lowered
    assert _rows(conn) == [STRUCTURAL]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        dumps_private=False,
        relaxes_baseline=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    for signal in _SIGNALS:
        same = _store(conn, signal=signal)
        _quiet(same)
    for permission in _PERMISSIONS:
        same_permission = _store(conn, permission=permission)
        _quiet(same_permission)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    for classification, signal, permission in _OTHER:
        seen = _store(
            conn,
            privacy=classification,
            signal=signal,
            permission=permission,
        )
        _quiet(seen, classification)
        repeat = _store(
            conn,
            privacy=classification,
            signal="object.on_state_change",
            permission="permission-again",
        )
        _quiet(repeat, classification)
    _refuse_all(conn)
    assert _rows(conn) == [HIGH, VISIBLE, STRUCTURAL]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_signal_privacy" in dumped
    assert "plugin_signal_privacy" in dumped
    assert "structural" in dumped
    assert "identity_visible" in dumped
    assert "high_privilege" in dumped
    assert "delivered" in dumped
    assert "body_stored" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_signal", signal="privacy-unstored")
    _refuses(conn, "bad_privacy", privacy="privacy-unstored")
    _refuses(conn, "bad_permission", permission="")
    _refuses(conn, "permission_denied", has_permission=False)
    _refuses(conn, "relaxed", relaxes_baseline=True)
    _refuses(conn, "private_dump", dumps_private=True)
    _refuses(conn, "dishonest_claim", has_permission="permission-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_signal_privacy"
    ).fetchone()[0]
    assert count == 0
    assert "permission-secret" not in before
    assert "privacy-unstored" not in before
    assert "structural" not in before
    assert "room.on_policy_change" not in before


def test_a_result_that_is_not_privacy_writes_nothing() -> None:
    original = live.check_plugin_signal_privacy
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "signal_privacy"
        return result

    live.check_plugin_signal_privacy = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_signal_privacy = original
    assert created["kind"] == "signal_privacy"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_signal_privacy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_signal_privacy = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_signal_privacy = original
    assert "kind" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_signal_privacy

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_signal_privacy = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_signal_privacy = original
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    conn = _private()

    def unreadable(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, unreadable)


def test_a_stored_result_is_history_rewrite() -> None:
    conn = _private()

    def stored(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, stored)


def test_a_missing_classification_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["classification"]

    _swap(conn, missing)


def test_a_classification_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("structural",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["classification"] = value

        _swap(conn, noisy)


def test_an_empty_classification_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["classification"] = ""

    _swap(conn, empty)


def test_a_classification_outside_the_three_is_history_rewrite() -> None:
    conn = _private()

    def outside(result: dict[str, object]) -> None:
        result["classification"] = "privacy-unstored"

    _swap(conn, outside)


def test_a_missing_delivered_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["delivered"]

    _swap(conn, missing)


def test_a_false_delivered_bit_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["delivered"] = False

    _swap(conn, closed)


def test_a_delivered_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["delivered"] = value

        _swap(conn, noisy)


def test_a_missing_body_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["body_stored"]

    _swap(conn, missing)


def test_a_true_body_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def stored_body(result: dict[str, object]) -> None:
        result["body_stored"] = True

    _swap(conn, stored_body)


def test_a_body_stored_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["body_stored"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_signal_privacy
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_plugin_signal_privacy = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_signal_privacy = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_signal_privacy
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_plugin_signal_privacy = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_signal_privacy = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_signal_privacy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_plugin_signal_privacy = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_signal_privacy = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, funded)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def written(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, written)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def routed(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, routed)


def test_a_named_fact_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("signal", "room.on_policy_change"),
        ("privacy", "structural"),
        ("permission", "permission-secret"),
        ("has_permission", True),
        ("dumps_private", True),
        ("relaxes_baseline", True),
    )
    for name, value in leaked:
        conn = _private()

        def shown(
            result: dict[str, object],
            flag: str = name,
            bit: object = value,
        ) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["dumps_private"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_signal_privacy (
            kind, classification, delivered, body_stored, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, STRUCTURAL)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        signal="object.on_state_change",
        permission="permission-again",
        dumps_private=False,
        relaxes_baseline=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [STRUCTURAL]
    assert "permission-secret" not in before
    assert "permission-again" not in before
    assert "object.on_state_change" not in before
    assert "room.on_policy_change" not in before


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_signal_privacy", "structural", 1, 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_delivered_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_signal_privacy", "structural", 0, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_body_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_signal_privacy", "structural", 1, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_an_identity_visible_claim_is_another_row() -> None:
    conn = _private()
    _plant(conn, STRUCTURAL)
    created = _store(
        conn,
        privacy="identity_visible",
        signal="room.on_join_request",
        permission="permission-visible",
    )
    _quiet(created, "identity_visible")
    again = _store(
        conn,
        privacy="identity_visible",
        signal="object.on_state_change",
        permission="permission-again",
    )
    _quiet(again, "identity_visible")
    assert _rows(conn) == [VISIBLE, STRUCTURAL]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "identity_visible" in dumped
    assert "structural" in dumped


def test_a_high_privilege_claim_is_another_row() -> None:
    conn = _private()
    _plant(conn, VISIBLE)
    created = _store(
        conn,
        privacy="high_privilege",
        signal="permission.on_revoked",
        permission="permission-high",
    )
    _quiet(created, "high_privilege")
    again = _store(conn, privacy="high_privilege")
    _quiet(again, "high_privilege")
    assert _rows(conn) == [HIGH, VISIBLE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "high_privilege" in dumped
    assert "permission-high" not in dumped


def test_a_returned_classification_is_the_row() -> None:
    original = live.check_plugin_signal_privacy
    conn = _private()
    pending = {"classification": "identity_visible"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["classification"] = pending["classification"]
        return result

    live.check_plugin_signal_privacy = marked
    try:
        for name in ("identity_visible", "high_privilege"):
            pending["classification"] = name
            seen = _store(conn)
            _quiet(seen, name)
    finally:
        live.check_plugin_signal_privacy = original
    assert _rows(conn) == [HIGH, VISIBLE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "structural" not in dumped
    assert "room.on_policy_change" not in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_signal_privacy
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "permission-secret"
        result["note"] = "privacy-unstored"
        result["signal"] = False
        result["privacy"] = False
        result["permission"] = False
        result["has_permission"] = False
        result["dumps_private"] = False
        result["relaxes_baseline"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_plugin_signal_privacy = leaked
    try:
        created = _store(conn)
        other = _store(conn, privacy="identity_visible")
    finally:
        live.check_plugin_signal_privacy = original
    assert created["kind"] == "plugin_signal_privacy"
    assert created["classification"] == "structural"
    assert created["delivered"] is True
    assert created["body_stored"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["classification"] == "identity_visible"
    assert other["stored"] is False
    assert _rows(conn) == [VISIBLE, STRUCTURAL]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_signal_privacy" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute(
            "UPDATE live_plugin_signal_privacy SET readable = 0"
        )
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_signal_privacy")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [STRUCTURAL]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_signal_privacy(  # type: ignore[misc]
            conn,
            "room.on_policy_change",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_signal_privacy(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
