"""A private-transport claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_private_transport as live  # noqa: E402
import sprawl_private_transport as transport_check  # noqa: E402


COLUMNS = [
    "kind",
    "traffic",
    "carries_private",
    "readable",
]

ROW = ("private_transport", "public_chat", 0, 1)

_TRAFFIC = (
    "presence",
    "movement",
    "membership",
    "public_object",
)

_INPUT = {
    "traffic": "public_chat",
    "kernel_dm": False,
    "hold_mail": False,
    "frozen_surface": False,
    "picked_format": False,
    "plaintext_wrap": False,
    "mark_consumed": False,
    "plugin_starts_process": False,
    "core_dm_tool": False,
    "default_dm_sub": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-private-transport-")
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
    return live.store_private_transport(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, traffic, carries_private, readable
            FROM live_private_transport
            ORDER BY traffic
            """
        )
    ]


def _row(traffic: str) -> tuple[object, ...]:
    return ("private_transport", traffic, 0, 1)


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except transport_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], traffic: str = "public_chat") -> None:
    assert result == {
        "kind": "private_transport",
        "readable": True,
        "stored": False,
        "carries_private": False,
        "traffic": traffic,
    }
    assert "kernel_dm" not in result
    assert "hold_mail" not in result
    assert "frozen_surface" not in result
    assert "picked_format" not in result
    assert "plaintext_wrap" not in result
    assert "mark_consumed" not in result
    assert "plugin_starts_process" not in result
    assert "core_dm_tool" not in result
    assert "default_dm_sub" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "private-transport-secret" not in rendered
    assert "dm-traffic-unstored" not in rendered
    assert "direct_message" not in rendered


def _stays_off(dumped: str) -> None:
    assert "private-transport-secret" not in dumped
    assert "dm-traffic-unstored" not in dumped
    assert "direct_message" not in dumped
    assert "whisper" not in dumped
    assert "private_mail" not in dumped
    assert "private_media" not in dumped
    assert "hold_mail" not in dumped
    assert "frozen_surface" not in dumped
    assert "picked_format" not in dumped
    assert "plaintext_wrap" not in dumped
    assert "mark_consumed" not in dumped
    assert "plugin_starts_process" not in dumped
    assert "core_dm_tool" not in dumped
    assert "default_dm_sub" not in dumped
    assert "kernel_dm" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_inbox_collect" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "kernel_dm", traffic="direct_message")
    _refuses(conn, "kernel_dm", traffic="whisper")
    _refuses(conn, "kernel_dm", traffic="private_mail")
    _refuses(conn, "kernel_dm", traffic="private_media")
    _refuses(conn, "kernel_dm", traffic="discord")
    _refuses(conn, "kernel_dm", traffic="")
    _refuses(conn, "kernel_dm", traffic=None)
    _refuses(conn, "kernel_dm", traffic=True)
    _refuses(conn, "kernel_dm", traffic="dm-traffic-unstored")
    _refuses(conn, "kernel_dm", kernel_dm=True)
    _refuses(conn, "hold_mail", hold_mail=True)
    _refuses(conn, "frozen_surface", frozen_surface=True)
    _refuses(conn, "picked_format", picked_format=True)
    _refuses(conn, "plaintext_wrap", plaintext_wrap=True)
    _refuses(conn, "mark_consumed_unscoped", mark_consumed=True)
    _refuses(conn, "plugin_starts_process", plugin_starts_process=True)
    _refuses(conn, "core_dm_tool", core_dm_tool=True)
    _refuses(conn, "default_dm_sub", default_dm_sub=True)
    _refuses(conn, "dishonest_claim", kernel_dm="private-transport-secret")
    _refuses(conn, "dishonest_claim", hold_mail=None)
    _refuses(conn, "dishonest_claim", frozen_surface=1)
    _refuses(conn, "dishonest_claim", picked_format=0)
    _refuses(conn, "dishonest_claim", plaintext_wrap="yes")
    _refuses(conn, "dishonest_claim", mark_consumed=1)
    _refuses(conn, "dishonest_claim", plugin_starts_process=None)
    _refuses(conn, "dishonest_claim", core_dm_tool=0)
    _refuses(conn, "dishonest_claim", default_dm_sub="yes")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_private_transport"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_private_transport)")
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
        assert "kernel" not in lowered
        assert "mail" not in lowered
        assert "format" not in lowered
        assert "plaintext" not in lowered
        assert "consumed" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        kernel_dm=False,
        hold_mail=False,
        frozen_surface=False,
        picked_format=False,
        plaintext_wrap=False,
        mark_consumed=False,
        plugin_starts_process=False,
        core_dm_tool=False,
        default_dm_sub=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    for traffic in _TRAFFIC:
        seen = _store(conn, traffic=traffic)
        _quiet(seen, traffic)
        repeat = _store(conn, traffic=traffic)
        _quiet(repeat, traffic)
    _refuse_all(conn)
    expected = [ROW]
    expected.extend(_row(traffic) for traffic in _TRAFFIC)
    expected.sort(key=lambda row: str(row[1]))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_private_transport" in dumped
    assert "private_transport" in dumped
    assert "public_chat" in dumped
    assert "public_object" in dumped
    assert "carries_private" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "kernel_dm", traffic="direct_message")
    _refuses(conn, "kernel_dm", traffic="dm-traffic-unstored")
    _refuses(conn, "kernel_dm", kernel_dm=True)
    _refuses(conn, "hold_mail", hold_mail=True)
    _refuses(conn, "frozen_surface", frozen_surface=True)
    _refuses(conn, "picked_format", picked_format=True)
    _refuses(conn, "plaintext_wrap", plaintext_wrap=True)
    _refuses(conn, "mark_consumed_unscoped", mark_consumed=True)
    _refuses(conn, "plugin_starts_process", plugin_starts_process=True)
    _refuses(conn, "core_dm_tool", core_dm_tool=True)
    _refuses(conn, "default_dm_sub", default_dm_sub=True)
    _refuses(conn, "dishonest_claim", kernel_dm="private-transport-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_private_transport"
    ).fetchone()[0]
    assert count == 0
    assert "private-transport-secret" not in before
    assert "dm-traffic-unstored" not in before
    assert "direct_message" not in before


def test_a_result_that_is_not_private_transport_writes_nothing() -> None:
    original = live.check_private_transport
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "transport"
        return result

    live.check_private_transport = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_private_transport = original
    assert created["kind"] == "transport"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_private_transport
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_private_transport = missing
    try:
        created = _store(conn)
    finally:
        live.check_private_transport = original
    assert "kind" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_private_transport

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_private_transport = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_private_transport = original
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


def test_a_missing_traffic_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["traffic"]

    _swap(conn, missing)


def test_a_traffic_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("public_chat",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["traffic"] = value

        _swap(conn, noisy)


def test_an_empty_traffic_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["traffic"] = ""

    _swap(conn, empty)


def test_a_traffic_outside_the_public_set_is_history_rewrite() -> None:
    for bad in (
        "direct_message",
        "whisper",
        "private_mail",
        "private_media",
        "discord",
        "dm-traffic-unstored",
        "public_chat ",
    ):
        conn = _private()

        def outside(result: dict[str, object], value: str = bad) -> None:
            result["traffic"] = value

        _swap(conn, outside)


def test_a_missing_carry_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["carries_private"]

    _swap(conn, missing)


def test_a_true_carry_is_history_rewrite() -> None:
    conn = _private()

    def carried(result: dict[str, object]) -> None:
        result["carries_private"] = True

    _swap(conn, carried)


def test_a_carry_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, "no", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["carries_private"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_private_transport
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_private_transport = noisy
    try:
        created = _store(conn)
    finally:
        live.check_private_transport = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_private_transport
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_private_transport = noisy
    try:
        created = _store(conn)
    finally:
        live.check_private_transport = original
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
        ("kernel_dm", True),
        ("hold_mail", True),
        ("frozen_surface", True),
        ("picked_format", True),
        ("plaintext_wrap", True),
        ("mark_consumed", True),
        ("plugin_starts_process", True),
        ("core_dm_tool", True),
        ("default_dm_sub", True),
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
        result["hold_mail"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_private_transport (
            kind, traffic, carries_private, readable
        ) VALUES (?, ?, ?, ?)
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
    explicit = _store(
        conn,
        kernel_dm=False,
        hold_mail=False,
        mark_consumed=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "private-transport-secret" not in before
    assert "direct_message" not in before


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("private_transport", "public_chat", 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_carry_is_history_rewrite() -> None:
    conn = _private()
    planted = ("private_transport", "public_chat", 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_traffic_is_another_row() -> None:
    conn = _private()
    planted = ("private_transport", "kept", 0, 1)
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [planted, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "kept" in dumped
    assert "direct_message" not in dumped


def test_a_returned_traffic_is_the_row() -> None:
    original = live.check_private_transport
    conn = _private()
    pending = {"traffic": "presence"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["traffic"] = pending["traffic"]
        return result

    live.check_private_transport = marked
    try:
        for traffic in ("presence", "movement", "membership", "public_object"):
            pending["traffic"] = traffic
            seen = _store(conn)
            _quiet(seen, traffic)
    finally:
        live.check_private_transport = original
    expected = [_row(traffic) for traffic in _TRAFFIC]
    expected.sort(key=lambda row: str(row[1]))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "public_chat" not in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_private_transport
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "private-transport-secret"
        result["note"] = "direct_message"
        result["kernel_dm"] = False
        result["hold_mail"] = False
        result["frozen_surface"] = False
        result["picked_format"] = False
        result["plaintext_wrap"] = False
        result["mark_consumed"] = False
        result["plugin_starts_process"] = False
        result["core_dm_tool"] = False
        result["default_dm_sub"] = False
        result["holds_sol"] = False
        return result

    live.check_private_transport = leaked
    try:
        created = _store(conn)
        other = _store(conn, traffic="presence")
    finally:
        live.check_private_transport = original
    assert created["kind"] == "private_transport"
    assert created["traffic"] == "public_chat"
    assert created["carries_private"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["traffic"] == "presence"
    assert other["stored"] is False
    assert _rows(conn) == [_row("presence"), ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "private_transport" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_private_transport SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_private_transport")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_private_transport(  # type: ignore[misc]
            conn,
            "public_chat",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_private_transport(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
