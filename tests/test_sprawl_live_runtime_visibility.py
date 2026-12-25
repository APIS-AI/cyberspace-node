"""A runtime visibility claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_visibility as live  # noqa: E402
import sprawl_runtime_visibility as runtime_visibility  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "viewer",
    "scope",
    "accepted",
    "readable",
]

PAIRS = (
    ("owner", "room"),
    ("owner", "node"),
    ("moderator", "room"),
    ("moderator", "node"),
    ("participant", "room"),
)

OWNER_ROOM = (
    "runtime_visibility",
    "owner",
    "room",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-visibility-")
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


def _fields(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "viewer": "owner",
        "scope": "room",
        "visible": True,
        "advertised": "permitted",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_visibility(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, viewer, scope, accepted, readable
            FROM live_runtime_visibility
            ORDER BY viewer, scope
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except runtime_visibility.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    viewer: str = "owner",
    scope: str = "room",
) -> None:
    assert result == {
        "accepted": True,
        "viewer": viewer,
        "scope": scope,
        "stored": False,
    }
    assert type(result["viewer"]) is str
    assert type(result["scope"]) is str
    assert type(result["accepted"]) is bool
    assert type(result["stored"]) is bool
    assert result["accepted"] is True
    assert result["stored"] is False
    assert "kind" not in result
    assert "readable" not in result
    assert "visible" not in result
    assert "advertised" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "visibility-secret" not in rendered
    assert "visibility-unstored" not in rendered
    assert "visibility-subclass-print" not in rendered


def _row(viewer: str, scope: str) -> tuple[object, ...]:
    return (
        "runtime_visibility",
        viewer,
        scope,
        1,
        1,
    )


def _stays_off(dumped: str) -> None:
    assert "visibility-secret" not in dumped
    assert "visibility-unstored" not in dumped
    assert "visibility-subclass-print" not in dumped
    assert "viewer_missing" not in dumped
    assert "scope_missing" not in dumped
    assert "advertised_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "viewer_unknown" not in dumped
    assert "scope_unknown" not in dumped
    assert "advertised_unknown" not in dumped
    assert "anonymous_observation" not in dumped
    assert "not_advertised" not in dumped
    assert "moderator_hidden" not in dumped
    assert "room_limited" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "visible" not in dumped
    assert "advertised" not in dumped
    assert "permitted" not in dumped
    assert "anonymous" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "viewer_missing", viewer="", scope="room")
    _refuses(conn, "viewer_missing", viewer=_Text(""), scope="nope")
    _refuses(conn, "viewer_missing", viewer="", scope="", advertised="")
    _refuses(conn, "viewer_missing", viewer=None, scope="room")
    _refuses(conn, "viewer_missing", viewer=None, visible=1)
    _refuses(conn, "viewer_missing", viewer=0, scope="room")
    _refuses(conn, "viewer_missing", viewer=True, scope="room")
    _refuses(conn, "viewer_missing", viewer=b"owner", scope="room")
    _refuses(conn, "scope_missing", viewer="owner", scope="")
    _refuses(conn, "scope_missing", viewer="owner", scope=_Text(""))
    _refuses(conn, "scope_missing", viewer="owner", scope=None)
    _refuses(conn, "scope_missing", viewer="owner", scope="", visible=1)
    _refuses(conn, "advertised_missing", viewer="owner", advertised="")
    _refuses(conn, "advertised_missing", advertised=_Text(""))
    _refuses(conn, "advertised_missing", advertised=None)
    _refuses(conn, "advertised_missing", advertised="", visible=1)
    _refuses(conn, "dishonest_claim", visible=1)
    _refuses(conn, "dishonest_claim", visible=0)
    _refuses(conn, "dishonest_claim", visible=None)
    _refuses(conn, "dishonest_claim", visible="true")
    _refuses(conn, "dishonest_claim", viewer="nope", visible=1)
    _refuses(conn, "dishonest_claim", viewer="anonymous", visible=1)
    _refuses(conn, "viewer_unknown", viewer="guest")
    _refuses(conn, "viewer_unknown", viewer=_Text("guest"))
    _refuses(conn, "viewer_unknown", viewer="owner ")
    _refuses(conn, "viewer_unknown", viewer=" ")
    _refuses(conn, "scope_unknown", scope="yard")
    _refuses(conn, "scope_unknown", scope=_Text("yard"))
    _refuses(conn, "scope_unknown", scope="room ")
    _refuses(conn, "advertised_unknown", advertised="public")
    _refuses(conn, "advertised_unknown", advertised=_Text("public"))
    _refuses(conn, "advertised_unknown", advertised="permitted ")
    _refuses(conn, "anonymous_observation", viewer="anonymous")
    _refuses(conn, "anonymous_observation", viewer=_Text("anonymous"))
    _refuses(
        conn,
        "anonymous_observation",
        viewer="anonymous",
        advertised="gated",
    )
    _refuses(
        conn,
        "anonymous_observation",
        viewer="anonymous",
        scope="node",
        visible=False,
        advertised="gated",
    )
    _refuses(conn, "not_advertised", advertised="gated")
    _refuses(conn, "not_advertised", advertised=_Text("gated"))
    _refuses(
        conn,
        "not_advertised",
        viewer="owner",
        visible=False,
        advertised="gated",
    )
    _refuses(
        conn,
        "not_advertised",
        viewer="participant",
        scope="node",
        advertised="gated",
    )
    _refuses(conn, "moderator_hidden", viewer="owner", visible=False)
    _refuses(conn, "moderator_hidden", viewer="moderator", visible=False)
    _refuses(
        conn,
        "moderator_hidden",
        viewer=_Text("moderator"),
        visible=False,
    )
    _refuses(conn, "room_limited", viewer="participant", scope="node")
    _refuses(
        conn,
        "room_limited",
        viewer="participant",
        scope="node",
        visible=False,
    )
    _refuses(
        conn,
        "room_limited",
        viewer=_Text("participant"),
        scope="node",
    )


def test_a_claim_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [OWNER_ROOM]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OWNER_ROOM]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_visibility)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_visibility"]


def test_each_pair_is_another_row() -> None:
    conn = _private()
    expected = []
    for viewer, scope in PAIRS:
        stored = _store(conn, viewer=viewer, scope=scope)
        _claim(stored, viewer, scope)
        expected.append(_row(viewer, scope))
    expected.sort(key=lambda row: (row[1], row[2]))
    assert _rows(conn) == expected
    assert len(expected) == 5
    before = _dump(conn)
    changes = conn.total_changes
    for viewer, scope in PAIRS:
        _store(conn, viewer=viewer, scope=scope)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == expected


def test_a_different_visible_bit_for_participant_room_is_the_same_row() -> None:
    conn = _private()
    hidden = _store(conn, viewer="participant", visible=False)
    _claim(hidden, "participant", "room")
    assert "visible" not in hidden
    before = _dump(conn)
    changes = conn.total_changes
    shown = _store(conn, viewer="participant", visible=True)
    _claim(shown, "participant", "room")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [_row("participant", "room")]


def test_the_check_returns_a_viewer_subclass_and_the_store_refuses_it() -> None:
    conn = _private()
    subclass = _Text("owner")
    seen = runtime_visibility.check_runtime_visibility(
        viewer=subclass,
        scope="room",
        visible=True,
        advertised="permitted",
    )
    assert seen["accepted"] is True
    assert seen["viewer"] == "owner"
    assert type(seen["viewer"]) is not str
    assert type(seen["scope"]) is str
    _refuses(conn, "history_rewrite", viewer=subclass)
    assert _tables(conn) == []


def test_a_scope_subclass_is_history_rewrite() -> None:
    conn = _private()
    subclass = _Text("room")
    seen = runtime_visibility.check_runtime_visibility(
        viewer="owner",
        scope=subclass,
        visible=True,
        advertised="permitted",
    )
    assert seen["accepted"] is True
    assert type(seen["scope"]) is not str
    _refuses(conn, "history_rewrite", scope=subclass)
    assert _tables(conn) == []


def test_a_permitted_subclass_is_not_returned_and_stores_the_row() -> None:
    conn = _private()
    subclass = _Text("permitted")
    seen = runtime_visibility.check_runtime_visibility(
        viewer="owner",
        scope="node",
        visible=True,
        advertised=subclass,
    )
    assert seen == {
        "accepted": True,
        "viewer": "owner",
        "scope": "node",
        "stored": False,
    }
    assert "advertised" not in seen
    stored = _store(conn, scope="node", advertised=subclass)
    _claim(stored, "owner", "node")
    assert _rows(conn) == [_row("owner", "node")]


def test_a_subclass_after_a_row_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", viewer=_Text("owner"))
    _refuses(conn, "history_rewrite", scope=_Text("room"))
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OWNER_ROOM]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OWNER_ROOM]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_runtime_visibility = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_visibility_writes_nothing() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_room"
        return result

    live.check_runtime_visibility = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert created["kind"] == "runtime_room"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [OWNER_ROOM]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_visibility"
        return result

    live.check_runtime_visibility = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert created["kind"] == "runtime_visibility"
    assert created["viewer"] == "owner"
    assert again["viewer"] == "owner"
    assert _rows(conn) == [OWNER_ROOM]


def test_a_kind_subclass_of_runtime_visibility_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_visibility")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_room")
        return result

    live.check_runtime_visibility = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert created["kind"] == "runtime_room"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_runtime_visibility = missing
    try:
        created = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert "stored" not in created
    assert created["viewer"] == "owner"
    assert created["scope"] == "room"
    assert _rows(conn) == [OWNER_ROOM]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert created["stored"] is False
    assert _rows(conn) == [OWNER_ROOM]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_visibility)")
    ]
    assert "stored" not in columns


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "readable" not in created
    assert _rows(conn) == [OWNER_ROOM]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_visibility = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_visibility = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_visibility

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_visibility = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_visibility = original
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


def test_a_missing_viewer_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("viewer", None)

    _swap(conn, missing)


def test_an_empty_viewer_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["viewer"] = ""

    _swap(conn, empty)


def test_a_viewer_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["viewer"] = 1

    _swap(conn, other)


def test_a_returned_viewer_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["viewer"] = _Text("owner")

    _swap(conn, named)


def test_a_returned_viewer_outside_the_four_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["viewer"] = "guest"

    _swap(conn, other)


def test_a_returned_anonymous_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["viewer"] = "anonymous"

    _swap(conn, other)


def test_a_missing_scope_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("scope", None)

    _swap(conn, missing)


def test_an_empty_scope_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["scope"] = ""

    _swap(conn, empty)


def test_a_scope_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["scope"] = 1

    _swap(conn, other)


def test_a_returned_scope_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["scope"] = _Text("room")

    _swap(conn, named)


def test_a_returned_scope_outside_the_two_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["scope"] = "yard"

    _swap(conn, other)


def test_participant_with_node_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["viewer"] = "participant"
        result["scope"] = "node"

    _swap(conn, other)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("accepted")

    _swap(conn, missing)


def test_an_accepted_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = "visibility-secret"

    _swap(conn, named)


def test_a_sol_hold_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, named)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, named)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, named)


def test_an_internal_economy_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["internal_economy"] = True

    _swap(conn, named)


def test_plugin_object_semantics_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_object_semantics"] = True

    _swap(conn, named)


def test_a_fee_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = True

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = _Text("visibility-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "balance",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "internal_economy",
            "plugin_object_semantics",
            "fee",
        ):
            result[name] = False
        return result

    live.check_runtime_visibility = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["viewer"] == "owner"
    assert _rows(conn) == [OWNER_ROOM]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "plugin_object_semantics" not in dumped


def test_visible_and_advertised_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["visible"] = True
        result["advertised"] = "permitted"
        return result

    live.check_runtime_visibility = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert created["visible"] is True
    assert created["advertised"] == "permitted"
    assert created["viewer"] == "owner"
    assert _rows(conn) == [OWNER_ROOM]
    dumped = _dump(conn)
    assert "visible" not in dumped
    assert "advertised" not in dumped
    assert "permitted" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_visibility (
            kind, viewer, scope, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_pair_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, OWNER_ROOM)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def _planted_differs(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    _plant(conn, row)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [row]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_visibility", "owner", "room", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_visibility", "owner", "room", 1, 0))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_runtime_visibility
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "visibility-secret"
        result["note"] = "visibility-unstored"
        result["balance"] = False
        result["holds_sol"] = False
        result["visible"] = False
        return result

    live.check_runtime_visibility = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_visibility = original
    assert created["viewer"] == "owner"
    assert _rows(conn) == [OWNER_ROOM]
    dumped = _dump(conn)
    assert "visibility-secret" not in dumped
    assert "visibility-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "visible" not in dumped
    assert "owner" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_visibility
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "visibility-secret"
        return result

    live.check_runtime_visibility = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_visibility = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OWNER_ROOM]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_visibility SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_visibility")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [OWNER_ROOM]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_visibility(  # type: ignore[call-arg]
            conn,
            **_fields(body="visibility-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_visibility(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_visibility(  # type: ignore[misc]
            conn,
            "owner",
            "room",
            True,
            "permitted",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_visibility(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
