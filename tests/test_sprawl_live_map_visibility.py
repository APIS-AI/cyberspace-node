"""A map visibility is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_map_visibility as live  # noqa: E402
import sprawl_map_visibility as visibility_check  # noqa: E402


class _NodeName(str):
    pass


class _ScopeName(str):
    pass


class _GroupName(str):
    pass


COLUMNS = [
    "kind",
    "node_id",
    "scope",
    "readable",
]

PAIR = (
    "map_visibility",
    "node-1",
    "all",
    1,
)
GROUP = (
    "map_visibility",
    "node-1",
    "group",
    1,
)
OWNER = (
    "map_visibility",
    "node-1",
    "owner",
    1,
)
BLANK = (
    "map_visibility",
    " ",
    "all",
    1,
)
LEAD = (
    "map_visibility",
    " node-1",
    "all",
    1,
)
OTHER = (
    "map_visibility",
    "node-2",
    "all",
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "scope": "all",
        "group_id": None,
        "owner_id": None,
        "core_renders": False,
        "fog_of_war": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-map-visibility-")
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
    fields = _input(**overrides)
    return live.store_map_visibility(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, node_id, scope, readable
            FROM live_map_visibility
            ORDER BY node_id, scope
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except visibility_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    node_id: str = "node-1",
    scope: str = "all",
) -> None:
    assert result == {
        "kind": "map_visibility",
        "readable": True,
        "stored": False,
        "renderer": False,
        "fog": False,
        "node_id": node_id,
        "scope": scope,
    }
    assert type(result["renderer"]) is bool
    assert type(result["fog"]) is bool
    assert "group_id" not in result
    assert "owner_id" not in result
    assert "core_renders" not in result
    assert "fog_of_war" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "visibility-secret" not in rendered
    assert "visibility-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "visibility-secret" not in dumped
    assert "visibility-unstored" not in dumped
    assert "group-9" not in dumped
    assert "owner-9" not in dumped
    assert "group_id" not in dumped
    assert "owner_id" not in dumped
    assert "core_renders" not in dumped
    assert "fog_of_war" not in dumped
    assert "renderer" not in dumped
    assert "fog" not in dumped
    assert "core_renderer" not in dumped
    assert "fog_core" not in dumped
    assert "bad_node" not in dumped
    assert "bad_scope" not in dumped
    assert "missing_group" not in dumped
    assert "missing_owner" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_node", node_id="")
    _refuses(conn, "bad_node", node_id=None)
    _refuses(conn, "bad_node", node_id=1)
    _refuses(conn, "bad_node", node_id=True)
    _refuses(conn, "bad_node", node_id=b"node-1")
    _refuses(conn, "bad_scope", scope="parcel")
    _refuses(conn, "bad_scope", scope="")
    _refuses(conn, "bad_scope", scope=None)
    _refuses(conn, "bad_scope", scope=1)
    _refuses(conn, "bad_scope", scope=True)
    _refuses(conn, "bad_scope", scope="All")
    _refuses(conn, "bad_scope", scope="GROUP")
    _refuses(conn, "bad_scope", scope="visibility-secret")
    _refuses(conn, "dishonest_claim", group_id="")
    _refuses(conn, "dishonest_claim", group_id=1)
    _refuses(conn, "dishonest_claim", group_id=True)
    _refuses(conn, "dishonest_claim", group_id=False)
    _refuses(conn, "dishonest_claim", group_id=b"group-1")
    _refuses(conn, "dishonest_claim", owner_id="")
    _refuses(conn, "dishonest_claim", owner_id=1)
    _refuses(conn, "dishonest_claim", owner_id=False)
    _refuses(conn, "missing_group", scope="group")
    _refuses(conn, "missing_owner", scope="owner")
    _refuses(conn, "core_renderer", core_renders=True)
    _refuses(conn, "fog_core", fog_of_war=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", core_renders=1)
    _refuses(conn, "dishonest_claim", core_renders=None)
    _refuses(conn, "dishonest_claim", core_renders="visibility-secret")
    _refuses(conn, "dishonest_claim", fog_of_war=0)
    _refuses(conn, "dishonest_claim", fog_of_war="no")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="visibility-unstored")
    _refuses(conn, "bad_node", node_id="", scope="parcel")
    _refuses(conn, "bad_scope", scope="parcel", group_id="")
    _refuses(conn, "dishonest_claim", scope="group", group_id="")
    _refuses(conn, "missing_group", scope="group", core_renders=True)
    _refuses(conn, "missing_owner", scope="owner", fog_of_war=True)
    _refuses(conn, "core_renderer", core_renders=True, fog_of_war=True)
    _refuses(conn, "fog_core", fog_of_war=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(
        conn,
        "missing_group",
        scope="group",
        owner_id="owner-1",
        holds_sol=True,
    )
    _refuses(
        conn,
        "missing_owner",
        scope="owner",
        group_id="group-1",
        routes_sol=True,
    )
    _refuses(conn, "history_rewrite", node_id=_NodeName("node-1"))
    _refuses(conn, "history_rewrite", scope=_ScopeName("all"))
    _refuses(conn, "dishonest_claim", group_id=_GroupName(""))
    _refuses(
        conn,
        "dishonest_claim",
        scope="group",
        group_id=_GroupName(""),
    )


def test_a_claim_records_the_visibility_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_map_visibility"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_map_visibility)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "key" not in lowered
        assert "balance" not in lowered
        assert "solana" not in lowered
        assert "session" not in lowered
        assert "sale" not in lowered
        assert "pending" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "sight" not in lowered
        assert "count" not in lowered
        assert "ids" not in lowered
        assert "home" not in lowered
        assert "presence" not in lowered
        assert "group" not in lowered
        assert "fog" not in lowered
        assert "render" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        group_id="visibility-secret",
        owner_id="visibility-unstored",
        core_renders=False,
        fog_of_war=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_map_visibility(
        conn,
        node_id="node-1",
        scope="all",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_different_group_id_does_not_write_again() -> None:
    conn = _private()
    created = _store(
        conn,
        scope="group",
        group_id="visibility-secret",
    )
    _quiet(created, scope="group")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        scope="group",
        group_id="group-9",
        core_renders=False,
        holds_sol=False,
    )
    _quiet(again, scope="group")
    spaced = _store(conn, scope="group", group_id=" ")
    _quiet(spaced, scope="group")
    named = _store(
        conn,
        scope="group",
        group_id=_GroupName("visibility-secret"),
        routes_sol=False,
    )
    _quiet(named, scope="group")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [GROUP]
    _stays_off(before)


def test_a_different_owner_id_does_not_write_again() -> None:
    conn = _private()
    created = _store(
        conn,
        scope="owner",
        owner_id="visibility-unstored",
    )
    _quiet(created, scope="owner")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        scope="owner",
        owner_id="owner-9",
        fog_of_war=False,
        writes_balance=False,
    )
    _quiet(again, scope="owner")
    spaced = _store(conn, scope="owner", owner_id=" ")
    _quiet(spaced, scope="owner")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OWNER]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        core_renders=False,
        fog_of_war=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert "core_renders" not in again
    assert "fog_of_war" not in again
    assert again["renderer"] is False
    assert again["fog"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_node_and_the_scope_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    group = _store(conn, scope="group", group_id="group-1")
    _quiet(group, scope="group")
    owner = _store(conn, scope="owner", owner_id="owner-1")
    _quiet(owner, scope="owner")
    blank = _store(conn, node_id=" ")
    _quiet(blank, node_id=" ")
    lead = _store(conn, node_id=" node-1")
    _quiet(lead, node_id=" node-1")
    other = _store(conn, node_id="node-2")
    _quiet(other, node_id="node-2")
    again = _store(
        conn,
        group_id="visibility-secret",
        owner_id="visibility-unstored",
        core_renders=False,
        fog_of_war=False,
    )
    _quiet(again)
    assert _rows(conn) == [
        BLANK,
        LEAD,
        PAIR,
        GROUP,
        OWNER,
        OTHER,
    ]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_map_visibility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_map_visibility = missing
    try:
        created = _store(conn)
    finally:
        live.check_map_visibility = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_map_visibility
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_map_visibility = noisy
    try:
        created = _store(conn)
    finally:
        live.check_map_visibility = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_map_visibility_writes_nothing() -> None:
    original = live.check_map_visibility
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "portal_asset"
        return result

    live.check_map_visibility = other
    try:
        created = _store(conn)
    finally:
        live.check_map_visibility = original
    assert created["kind"] == "portal_asset"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_map_visibility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_map_visibility = missing
    try:
        created = _store(conn)
    finally:
        live.check_map_visibility = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_map_visibility
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_map_visibility = noisy
    try:
        created = _store(conn)
    finally:
        live.check_map_visibility = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_map_visibility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_map_visibility = missing
    try:
        created = _store(conn)
    finally:
        live.check_map_visibility = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_map_visibility
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_map_visibility = noisy
    try:
        created = _store(conn)
    finally:
        live.check_map_visibility = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_map_visibility

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_map_visibility = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_map_visibility = original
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


def test_a_missing_node_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["node_id"]

    _swap(conn, missing)


def test_an_empty_node_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["node_id"] = ""

    _swap(conn, empty)


def test_a_node_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("node-1",), b"node-1", _NodeName("node-1")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["node_id"] = value

        _swap(conn, noisy)


def test_a_missing_scope_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["scope"]

    _swap(conn, missing)


def test_a_scope_that_is_not_a_member_is_history_rewrite() -> None:
    for bad in (None, 1, True, "", "parcel", "All", b"all", _ScopeName("all")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["scope"] = value

        _swap(conn, noisy)


def test_a_true_renderer_is_history_rewrite() -> None:
    conn = _private()

    def rendered(result: dict[str, object]) -> None:
        result["renderer"] = True

    _swap(conn, rendered)


def test_a_true_fog_is_history_rewrite() -> None:
    conn = _private()

    def fogged(result: dict[str, object]) -> None:
        result["fog"] = True

    _swap(conn, fogged)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "group_id",
        "owner_id",
        "core_renders",
        "fog_of_war",
        "renderer",
        "fog",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["fog_of_war"] = 0

    _swap(conn, noisy)


def test_a_missing_renderer_still_records_the_row() -> None:
    original = live.check_map_visibility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["renderer"]
        return result

    live.check_map_visibility = missing
    try:
        created = _store(conn)
    finally:
        live.check_map_visibility = original
    assert "renderer" not in created
    assert created["kind"] == "map_visibility"
    assert created["node_id"] == "node-1"
    assert created["scope"] == "all"
    assert created["fog"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "renderer" not in _dump(conn)


def test_a_missing_fog_still_records_the_row() -> None:
    original = live.check_map_visibility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["fog"]
        return result

    live.check_map_visibility = missing
    try:
        created = _store(conn)
    finally:
        live.check_map_visibility = original
    assert "fog" not in created
    assert created["renderer"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "fog" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_map_visibility (
            kind, node_id, scope, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_map_visibility(
        conn,
        node_id="node-1",
        scope="all",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        group_id="visibility-secret",
        owner_id="visibility-unstored",
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    assert "visibility-secret" not in before


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "map_visibility",
        "node-1",
        "all",
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_node_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, node_id=" ")
    _quiet(created, node_id=" ")
    again = _store(conn, node_id=" ", holds_sol=False)
    _quiet(again, node_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_node_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, node_id=" node-1")
    _quiet(created, node_id=" node-1")
    again = _store(conn, node_id=" node-1", routes_sol=False)
    _quiet(again, node_id=" node-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_node_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, node_id="node-2")
    _quiet(created, node_id="node-2")
    again = _store(
        conn,
        node_id="node-2",
        group_id="visibility-secret",
        fog_of_war=False,
    )
    _quiet(again, node_id="node-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_different_scope_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, scope="group", group_id="group-1")
    _quiet(created, scope="group")
    again = _store(
        conn,
        scope="group",
        group_id="group-9",
        core_renders=False,
    )
    _quiet(again, scope="group")
    assert _rows(conn) == [PAIR, GROUP]
    _stays_off(_dump(conn))


def test_a_returned_node_and_scope_are_the_row() -> None:
    original = live.check_map_visibility
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_id"] = "node-2"
        result["scope"] = "owner"
        return result

    live.check_map_visibility = marked
    try:
        seen = _store(conn)
        _quiet(seen, node_id="node-2", scope="owner")
    finally:
        live.check_map_visibility = original
    assert _rows(conn) == [
        (
            "map_visibility",
            "node-2",
            "owner",
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_map_visibility
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "visibility-secret"
        result["note"] = "visibility-unstored"
        result["group_id"] = False
        result["owner_id"] = False
        result["core_renders"] = False
        result["fog_of_war"] = False
        result["renderer"] = False
        result["fog"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_map_visibility = leaked
    try:
        created = _store(conn)
        other = _store(conn, node_id="node-2")
    finally:
        live.check_map_visibility = original
    assert created["kind"] == "map_visibility"
    assert created["node_id"] == "node-1"
    assert created["scope"] == "all"
    assert created["renderer"] is False
    assert created["fog"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["node_id"] == "node-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "map_visibility" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_map_visibility SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_map_visibility")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_map_visibility(  # type: ignore[call-arg]
            conn,
            node_id="node-1",
            scope="all",
            body="visibility-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_scope_is_type_error() -> None:
    conn = _private()
    try:
        live.store_map_visibility(  # type: ignore[call-arg]
            conn,
            node_id="node-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("scope")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_map_visibility(  # type: ignore[misc]
            conn,
            "node-1",
            "all",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_map_visibility(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
