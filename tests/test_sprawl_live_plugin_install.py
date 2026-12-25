"""A plugin-install claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_install as install_check  # noqa: E402
import sprawl_live_plugin_install as live  # noqa: E402


COLUMNS = [
    "kind",
    "policy",
    "installed",
    "enabled",
    "features_blocked",
    "readable",
]

_FIELDS = {
    "required": True,
    "signature_ok": True,
    "operator_enables": True,
    "policy": "refuse_connect",
    "auto_install": False,
    "silent_execute": False,
    "alters_protocol": False,
    "headless_auto": False,
    "trust_match": False,
    "sandboxed": False,
    "policy_permits_auto": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_POLICIES = ("refuse_connect", "connect_read_only", "escalate_to_operator")


def _row(policy: str, blocked: bool = False) -> tuple[object, ...]:
    return ("plugin_install", policy, 0, 0, 1 if blocked else 0, 1)


ACCEPTED = _row("refuse_connect")


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-install-")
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
    return live.store_plugin_install(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, policy, installed, enabled, features_blocked, readable
            FROM live_plugin_install
            ORDER BY policy, features_blocked
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except install_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    policy: str = "refuse_connect",
    blocked: bool = False,
) -> None:
    assert result == {
        "kind": "plugin_install",
        "readable": True,
        "stored": False,
        "installed": False,
        "enabled": False,
        "policy": policy,
        "features_blocked": blocked,
    }
    assert "required" not in result
    assert "signature_ok" not in result
    assert "operator_enables" not in result
    assert "auto_install" not in result
    assert "silent_execute" not in result
    assert "alters_protocol" not in result
    assert "headless_auto" not in result
    assert "trust_match" not in result
    assert "sandboxed" not in result
    assert "policy_permits_auto" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "plugin-install-secret" not in rendered
    assert "sidecar" not in rendered


def _stays_off(dumped: str) -> None:
    assert "auto_install" not in dumped
    assert "silent_execute" not in dumped
    assert "alters_protocol" not in dumped
    assert "headless_auto" not in dumped
    assert "trust_match" not in dumped
    assert "sandboxed" not in dumped
    assert "policy_permits_auto" not in dumped
    assert "signature_ok" not in dumped
    assert "operator_enables" not in dumped
    assert "plugin-install-secret" not in dumped
    assert "sidecar" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_subscription_gate" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "auto_install", auto_install=True)
    _refuses(conn, "silent_execute", silent_execute=True)
    _refuses(conn, "alters_protocol", alters_protocol=True)
    _refuses(conn, "bad_policy", policy="sidecar")
    _refuses(conn, "bad_policy", policy="")
    _refuses(conn, "bad_policy", policy=None)
    _refuses(conn, "auto_accept", headless_auto=True)
    _refuses(conn, "auto_accept", headless_auto=True, trust_match=True)
    _refuses(
        conn,
        "auto_accept",
        headless_auto=True,
        trust_match=True,
        sandboxed=True,
    )
    _refuses(
        conn,
        "auto_accept",
        headless_auto=True,
        sandboxed=True,
        policy_permits_auto=True,
    )
    _refuses(conn, "dishonest_claim", required="plugin-install-secret")
    _refuses(conn, "dishonest_claim", signature_ok="yes")
    _refuses(conn, "dishonest_claim", operator_enables=None)
    _refuses(conn, "dishonest_claim", auto_install=1)
    _refuses(conn, "dishonest_claim", silent_execute=0)
    _refuses(conn, "dishonest_claim", alters_protocol=None)
    _refuses(conn, "dishonest_claim", headless_auto=1)
    _refuses(conn, "dishonest_claim", trust_match=1)
    _refuses(conn, "dishonest_claim", sandboxed=None)
    _refuses(conn, "dishonest_claim", policy_permits_auto="yes")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_install"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_install)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "required" not in lowered
        assert "signature" not in lowered
        assert "operator" not in lowered
        assert "auto" not in lowered
        assert "silent" not in lowered
        assert "alter" not in lowered
        assert "headless" not in lowered
        assert "trust" not in lowered
        assert "sandbox" not in lowered
        assert "permit" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    headless = _store(
        conn,
        headless_auto=True,
        trust_match=True,
        sandboxed=True,
        policy_permits_auto=True,
    )
    _quiet(headless)
    assert headless["installed"] is False
    assert headless["enabled"] is False
    open_features = _store(
        conn,
        required=False,
        signature_ok=False,
        operator_enables=False,
    )
    _quiet(open_features)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    expected = [ACCEPTED]
    for policy in _POLICIES:
        for blocked in (False, True):
            if policy == "refuse_connect" and blocked is False:
                continue
            seen = _store(
                conn,
                policy=policy,
                signature_ok=not blocked,
            )
            _quiet(seen, policy, blocked)
            repeat = _store(
                conn,
                policy=policy,
                operator_enables=not blocked,
            )
            _quiet(repeat, policy, blocked)
            expected.append(_row(policy, blocked))
    _refuse_all(conn)
    expected.sort(key=lambda row: (str(row[1]), int(row[4])))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_install" in dumped
    assert "plugin_install" in dumped
    assert "refuse_connect" in dumped
    assert "connect_read_only" in dumped
    assert "escalate_to_operator" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "auto_install", auto_install=True)
    _refuses(conn, "silent_execute", silent_execute=True)
    _refuses(conn, "alters_protocol", alters_protocol=True)
    _refuses(conn, "bad_policy", policy="sidecar")
    _refuses(conn, "auto_accept", headless_auto=True)
    _refuses(conn, "dishonest_claim", required="plugin-install-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_install"
    ).fetchone()[0]
    assert count == 0
    assert "refuse_connect" not in before
    assert "plugin-install-secret" not in before
    assert "sidecar" not in before


def test_a_result_that_is_not_a_plugin_install_writes_nothing() -> None:
    original = live.check_plugin_install
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "install"
        return result

    live.check_plugin_install = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_install = original
    assert created["kind"] == "install"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_install

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_install = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_install = original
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


def test_an_installed_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def installed(result: dict[str, object]) -> None:
        result["installed"] = True

    _swap(conn, installed)


def test_a_missing_installed_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["installed"]

    _swap(conn, missing)


def test_an_installed_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["installed"] = 0

    _swap(conn, noisy)


def test_an_enabled_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def enabled(result: dict[str, object]) -> None:
        result["enabled"] = True

    _swap(conn, enabled)


def test_a_missing_enabled_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["enabled"]

    _swap(conn, missing)


def test_an_enabled_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["enabled"] = 0

    _swap(conn, noisy)


def test_a_missing_features_blocked_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["features_blocked"]

    _swap(conn, missing)


def test_a_features_blocked_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["features_blocked"] = 1

    _swap(conn, noisy)


def test_a_missing_policy_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["policy"]

    _swap(conn, missing)


def test_a_policy_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["policy"] = None

    _swap(conn, noisy)


def test_a_policy_outside_the_three_is_history_rewrite() -> None:
    conn = _private()

    def sidecar(result: dict[str, object]) -> None:
        result["policy"] = "sidecar"

    _swap(conn, sidecar)


def test_an_empty_policy_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["policy"] = ""

    _swap(conn, empty)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_install
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_plugin_install = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_install = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_install
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_plugin_install = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_install = original
    assert created["readable"] == "yes"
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
        ("required", True),
        ("signature_ok", True),
        ("operator_enables", True),
        ("auto_install", True),
        ("silent_execute", True),
        ("alters_protocol", True),
        ("headless_auto", True),
        ("trust_match", True),
        ("sandboxed", True),
        ("policy_permits_auto", True),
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
        result["auto_install"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_install (
            kind, policy, installed, enabled, features_blocked, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ACCEPTED)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    headless = _store(
        conn,
        headless_auto=True,
        trust_match=True,
        sandboxed=True,
        policy_permits_auto=True,
    )
    _quiet(headless)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]


def test_a_different_installed_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_install", "refuse_connect", 1, 0, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_enabled_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_install", "refuse_connect", 0, 1, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_install", "refuse_connect", 0, 0, 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_policy_is_another_row() -> None:
    conn = _private()
    planted = ("plugin_install", "kept-policy", 0, 0, 0, 1)
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [planted, ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "kept-policy" in dumped
    assert "sidecar" not in dumped


def test_a_different_features_blocked_bit_is_another_row() -> None:
    conn = _private()
    planted = _row("refuse_connect", True)
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [ACCEPTED, planted]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_install
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "plugin-install-secret"
        result["note"] = "sidecar"
        result["required"] = False
        result["signature_ok"] = False
        result["operator_enables"] = False
        result["auto_install"] = False
        result["silent_execute"] = False
        result["alters_protocol"] = False
        result["headless_auto"] = False
        result["trust_match"] = False
        result["sandboxed"] = False
        result["policy_permits_auto"] = False
        result["holds_sol"] = False
        return result

    live.check_plugin_install = leaked
    try:
        created = _store(conn)
        blocked = _store(conn, signature_ok=False)
    finally:
        live.check_plugin_install = original
    assert created["kind"] == "plugin_install"
    assert created["installed"] is False
    assert created["enabled"] is False
    assert created["features_blocked"] is False
    assert created["policy"] == "refuse_connect"
    assert created["readable"] is True
    assert created["stored"] is False
    assert blocked["features_blocked"] is True
    assert blocked["installed"] is False
    assert blocked["enabled"] is False
    assert blocked["stored"] is False
    assert _rows(conn) == [ACCEPTED, _row("refuse_connect", True)]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_install" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_install SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_install")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCEPTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_install(  # type: ignore[misc]
            conn,
            True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_install(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
