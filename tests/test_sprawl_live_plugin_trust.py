"""A plugin-trust claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_trust as live  # noqa: E402
import sprawl_plugin_trust as trust_check  # noqa: E402


COLUMNS = [
    "kind",
    "plugin_id",
    "tier",
    "escalated",
    "default",
    "local_only",
    "readable",
]

ROW = ("plugin_trust", "plugin-1", "local_dev", 0, 1, 1, 1)
EXECUTABLE = ("plugin_trust", "plugin-1", "local_dev", 1, 0, 1, 1)
SELF_HOSTED = ("plugin_trust", "plugin-1", "self_hosted", 0, 1, 1, 1)
DISTRIBUTABLE = ("plugin_trust", "plugin-1", "distributable", 1, 0, 1, 1)

_PLUGINS = ("plugin-2",)

_INPUT = {
    "plugin_id": "plugin-1",
    "trust_tier": "local_dev",
    "execution_class": "manifest_only",
    "signed": False,
    "marked_untrusted": True,
    "cross_node_governance": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-trust-")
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
    return live.store_plugin_trust(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, plugin_id, tier, escalated, "default", local_only,
                   readable
            FROM live_plugin_trust
            ORDER BY plugin_id, tier, escalated
            """
        )
    ]


def _row(
    plugin_id: str = "plugin-1",
    tier: str = "local_dev",
    escalated: bool = False,
) -> tuple[object, ...]:
    return (
        "plugin_trust",
        plugin_id,
        tier,
        1 if escalated else 0,
        0 if escalated else 1,
        1,
        1,
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except trust_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    plugin_id: str = "plugin-1",
    *,
    tier: str = "local_dev",
    escalated: bool = False,
) -> None:
    assert result == {
        "kind": "plugin_trust",
        "readable": True,
        "stored": False,
        "default": not escalated,
        "escalated": escalated,
        "local_only": True,
        "tier": tier,
        "plugin_id": plugin_id,
    }
    assert "signed" not in result
    assert "marked_untrusted" not in result
    assert "cross_node_governance" not in result
    assert "execution_class" not in result
    assert "trust_tier" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "trust-secret" not in rendered
    assert "tier-unstored" not in rendered
    assert "class-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "trust-secret" not in dumped
    assert "tier-unstored" not in dumped
    assert "class-unstored" not in dumped
    assert "signed" not in dumped
    assert "marked_untrusted" not in dumped
    assert "cross_node_governance" not in dumped
    assert "execution_class" not in dumped
    assert "trust_tier" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_plugin", plugin_id="")
    _refuses(conn, "bad_plugin", plugin_id=None)
    _refuses(conn, "bad_plugin", plugin_id=1)
    _refuses(
        conn,
        "bad_plugin",
        plugin_id="",
        trust_tier="public",
        execution_class="sandbox",
        signed="yes",
    )
    _refuses(conn, "bad_tier", trust_tier="public")
    _refuses(conn, "bad_tier", trust_tier="")
    _refuses(conn, "bad_tier", trust_tier=None)
    _refuses(conn, "bad_tier", trust_tier="Local_dev")
    _refuses(conn, "bad_tier", trust_tier="tier-unstored")
    _refuses(conn, "bad_tier", trust_tier=1)
    _refuses(conn, "bad_class", execution_class="sandbox")
    _refuses(conn, "bad_class", execution_class="")
    _refuses(conn, "bad_class", execution_class=None)
    _refuses(conn, "bad_class", execution_class="Manifest_only")
    _refuses(conn, "bad_class", execution_class="class-unstored")
    _refuses(conn, "bad_class", execution_class=1)
    _refuses(conn, "dishonest_claim", signed="yes")
    _refuses(conn, "dishonest_claim", signed=1)
    _refuses(conn, "dishonest_claim", signed=None)
    _refuses(conn, "dishonest_claim", marked_untrusted=1)
    _refuses(conn, "dishonest_claim", marked_untrusted=None)
    _refuses(conn, "dishonest_claim", marked_untrusted="yes")
    _refuses(conn, "dishonest_claim", signed="yes", marked_untrusted=False)
    _refuses(
        conn,
        "dishonest_claim",
        trust_tier="self_hosted",
        signed=False,
        marked_untrusted="yes",
    )
    _refuses(conn, "unmarked", marked_untrusted=False)
    _refuses(conn, "unmarked", signed=True, marked_untrusted=False)
    _refuses(conn, "unsigned", trust_tier="self_hosted", signed=False)
    _refuses(
        conn,
        "unsigned",
        trust_tier="distributable",
        signed=False,
        marked_untrusted=False,
    )
    _refuses(
        conn,
        "unsigned",
        trust_tier="self_hosted",
        signed=False,
        cross_node_governance=True,
    )
    _refuses(conn, "deferred", cross_node_governance=True)
    _refuses(conn, "deferred", cross_node_governance=True, holds_sol=True)
    _refuses(conn, "dishonest_claim", cross_node_governance="yes")
    _refuses(conn, "dishonest_claim", cross_node_governance=1)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", holds_sol="trust-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_trust"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_trust)")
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
        assert "signed" not in lowered
        assert "marked" not in lowered
        assert "governance" not in lowered
        assert "class" not in lowered
        assert "execution" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        signed=False,
        marked_untrusted=True,
        cross_node_governance=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    signed = _store(conn, signed=True, marked_untrusted=True)
    _quiet(signed)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    executable = _store(conn, execution_class="executable")
    _quiet(executable, escalated=True)
    hosted = _store(
        conn,
        trust_tier="self_hosted",
        signed=True,
        marked_untrusted=False,
    )
    _quiet(hosted, tier="self_hosted")
    hosted_before = _dump(conn)
    hosted_changes = conn.total_changes
    marked = _store(
        conn,
        trust_tier="self_hosted",
        signed=True,
        marked_untrusted=True,
    )
    _quiet(marked, tier="self_hosted")
    assert _dump(conn) == hosted_before
    assert conn.total_changes == hosted_changes
    far = _store(
        conn,
        trust_tier="distributable",
        execution_class="executable",
        signed=True,
        marked_untrusted=False,
    )
    _quiet(far, tier="distributable", escalated=True)
    for plugin_id in _PLUGINS:
        seen = _store(conn, plugin_id=plugin_id)
        _quiet(seen, plugin_id)
        repeat = _store(conn, plugin_id=plugin_id)
        _quiet(repeat, plugin_id)
    _refuse_all(conn)
    expected = [DISTRIBUTABLE, EXECUTABLE, ROW, SELF_HOSTED]
    expected.extend(_row(plugin_id) for plugin_id in _PLUGINS)
    expected.sort(key=lambda row: (str(row[1]), str(row[2]), int(row[3])))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_trust" in dumped
    assert "plugin_trust" in dumped
    assert "plugin-1" in dumped
    assert "plugin-2" in dumped
    assert "local_dev" in dumped
    assert "self_hosted" in dumped
    assert "distributable" in dumped
    assert "escalated" in dumped
    assert "local_only" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_plugin", plugin_id="")
    _refuses(conn, "bad_tier", trust_tier="tier-unstored")
    _refuses(conn, "bad_class", execution_class="class-unstored")
    _refuses(conn, "unmarked", marked_untrusted=False)
    _refuses(conn, "unsigned", trust_tier="self_hosted")
    _refuses(conn, "unsigned", trust_tier="distributable")
    _refuses(conn, "deferred", cross_node_governance=True)
    _refuses(conn, "dishonest_claim", signed="trust-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_trust"
    ).fetchone()[0]
    assert count == 0
    assert "trust-secret" not in before
    assert "tier-unstored" not in before
    assert "class-unstored" not in before
    assert "local_dev" not in before


def test_a_result_that_is_not_plugin_trust_writes_nothing() -> None:
    original = live.check_plugin_trust
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "trust"
        return result

    live.check_plugin_trust = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_trust = original
    assert created["kind"] == "trust"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_trust
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_trust = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_trust = original
    assert "kind" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_trust

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_trust = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_trust = original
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


def test_a_missing_plugin_id_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["plugin_id"]

    _swap(conn, missing)


def test_a_plugin_id_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("plugin-1",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["plugin_id"] = value

        _swap(conn, noisy)


def test_an_empty_plugin_id_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["plugin_id"] = ""

    _swap(conn, empty)


def test_a_missing_tier_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["tier"]

    _swap(conn, missing)


def test_a_tier_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("local_dev",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["tier"] = value

        _swap(conn, noisy)


def test_a_tier_outside_the_three_is_history_rewrite() -> None:
    for bad in ("", "public", "Local_dev", "tier-unstored"):
        conn = _private()

        def outside(result: dict[str, object], value: str = bad) -> None:
            result["tier"] = value

        _swap(conn, outside)


def test_a_missing_escalated_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["escalated"]

    _swap(conn, missing)


def test_an_escalated_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["escalated"] = value

        _swap(conn, noisy)


def test_a_default_bit_that_matches_the_escalated_bit_is_history_rewrite() -> None:
    conn = _private()

    def both_true(result: dict[str, object]) -> None:
        result["default"] = True
        result["escalated"] = True

    _swap(conn, both_true)
    conn = _private()

    def both_false(result: dict[str, object]) -> None:
        result["default"] = False
        result["escalated"] = False

    _swap(conn, both_false)


def test_a_missing_default_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["default"]

    _swap(conn, missing)


def test_a_default_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["default"] = value

        _swap(conn, noisy)


def test_a_missing_local_only_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["local_only"]

    _swap(conn, missing)


def test_a_false_local_only_bit_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["local_only"] = False

    _swap(conn, closed)


def test_a_local_only_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["local_only"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_trust
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_plugin_trust = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_trust = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_trust
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_plugin_trust = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_trust = original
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
        ("signed", True),
        ("marked_untrusted", True),
        ("cross_node_governance", True),
        ("execution_class", "executable"),
        ("trust_tier", "local_dev"),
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
        result["signed"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_trust (
            kind, plugin_id, tier, escalated, "default", local_only, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(conn, signed=True, marked_untrusted=True)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "trust-secret" not in before
    assert "signed" not in before


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_trust", "plugin-1", "local_dev", 0, 1, 1, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_default_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_trust", "plugin-1", "local_dev", 0, 0, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_local_only_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_trust", "plugin-1", "local_dev", 0, 1, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_tier_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(
        conn,
        trust_tier="self_hosted",
        signed=True,
        marked_untrusted=False,
    )
    _quiet(created, tier="self_hosted")
    marked = _store(
        conn,
        trust_tier="self_hosted",
        signed=True,
        marked_untrusted=True,
    )
    _quiet(marked, tier="self_hosted")
    assert _rows(conn) == [ROW, SELF_HOSTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "self_hosted" in dumped
    assert "signed" not in dumped


def test_an_executable_class_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, execution_class="executable")
    _quiet(created, escalated=True)
    assert _rows(conn) == [ROW, EXECUTABLE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "execution_class" not in dumped


def test_a_different_plugin_id_is_another_row() -> None:
    conn = _private()
    planted = ("plugin_trust", "kept", "local_dev", 0, 1, 1, 1)
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [planted, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "kept" in dumped
    assert "execution_class" not in dumped


def test_a_returned_plugin_id_is_the_row() -> None:
    original = live.check_plugin_trust
    conn = _private()
    pending = {"plugin_id": "plugin-2"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["plugin_id"] = pending["plugin_id"]
        return result

    live.check_plugin_trust = marked
    try:
        for plugin_id in ("plugin-2", "plugin-3"):
            pending["plugin_id"] = plugin_id
            seen = _store(conn)
            _quiet(seen, plugin_id)
    finally:
        live.check_plugin_trust = original
    assert _rows(conn) == [_row("plugin-2"), _row("plugin-3")]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin-1" not in dumped


def test_a_returned_tier_is_the_row() -> None:
    original = live.check_plugin_trust
    conn = _private()
    pending = {"tier": "self_hosted"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["tier"] = pending["tier"]
        return result

    live.check_plugin_trust = marked
    try:
        for tier in ("self_hosted", "distributable"):
            pending["tier"] = tier
            seen = _store(conn)
            _quiet(seen, tier=tier)
    finally:
        live.check_plugin_trust = original
    assert _rows(conn) == [
        _row(tier="distributable"),
        _row(tier="self_hosted"),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "local_dev" not in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_trust
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "trust-secret"
        result["note"] = "tier-unstored"
        result["signed"] = False
        result["marked_untrusted"] = False
        result["cross_node_governance"] = False
        result["execution_class"] = False
        result["trust_tier"] = False
        result["holds_sol"] = False
        return result

    live.check_plugin_trust = leaked
    try:
        created = _store(conn)
        other = _store(conn, plugin_id="plugin-2")
    finally:
        live.check_plugin_trust = original
    assert created["kind"] == "plugin_trust"
    assert created["plugin_id"] == "plugin-1"
    assert created["tier"] == "local_dev"
    assert created["escalated"] is False
    assert created["default"] is True
    assert created["local_only"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["plugin_id"] == "plugin-2"
    assert other["stored"] is False
    assert _rows(conn) == [ROW, _row("plugin-2")]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_trust" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_trust SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_trust")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_trust(  # type: ignore[misc]
            conn,
            "plugin-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_trust(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
