"""A subscription-gate claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_subscription_gate as gate_check  # noqa: E402
import sprawl_live_subscription_gate as live  # noqa: E402


COLUMNS = [
    "kind",
    "delivers",
    "readable",
]

_PERMITTED = (
    "room_presence",
    "room_messages",
    "artifacts",
    "objects",
    "positions",
    "commerce",
    "plugin",
)

_FIELDS = {
    "permitted": _PERMITTED,
    "subscribed": ("room_presence",),
    "hidden_only": False,
    "balance_feed": False,
    "kernel_dm": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _encoded(channels: tuple[str, ...]) -> str:
    return "".join(f"{len(name)}:{name}" for name in channels)


def _row(channels: tuple[str, ...]) -> tuple[object, ...]:
    return ("subscription_gate", _encoded(channels), 1)


ACCEPTED = _row(("room_presence",))


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-subscription-gate-")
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
    return live.store_subscription_gate(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, delivers, readable
            FROM live_subscription_gate
            ORDER BY delivers
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except gate_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    channels: tuple[str, ...] = ("room_presence",),
) -> None:
    assert result == {
        "kind": "subscription_gate",
        "readable": True,
        "stored": False,
        "delivers": channels,
    }
    assert "permitted" not in result
    assert "subscribed" not in result
    assert "hidden_only" not in result
    assert "balance_feed" not in result
    assert "kernel_dm" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "subscription-gate-secret" not in rendered
    assert "direct_messages" not in rendered


def _stays_off(dumped: str) -> None:
    assert "permitted" not in dumped
    assert "subscribed" not in dumped
    assert "hidden_only" not in dumped
    assert "balance_feed" not in dumped
    assert "kernel_dm" not in dumped
    assert "direct_messages" not in dumped
    assert "voice" not in dumped
    assert "subscription-gate-secret" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_feature_manifest" not in dumped
    assert "live_presence_gate" not in dumped
    assert "live_light_client_role" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "hidden_only", hidden_only=True)
    _refuses(conn, "balance_feed", balance_feed=True)
    _refuses(
        conn,
        "balance_feed",
        permitted=("commerce",),
        subscribed=("commerce",),
        balance_feed=True,
    )
    _refuses(conn, "kernel_dm", kernel_dm=True)
    _refuses(conn, "kernel_dm", subscribed=("direct_messages",))
    _refuses(
        conn,
        "kernel_dm",
        subscribed=("room_presence", "direct_messages"),
    )
    _refuses(
        conn,
        "unauthorized",
        permitted=("room_presence",),
        subscribed=("room_messages",),
    )
    _refuses(
        conn,
        "unauthorized",
        permitted=("room_presence",),
        subscribed=("artifacts",),
        hidden_only=True,
    )
    _refuses(conn, "bad_channels", subscribed=["room_presence"])
    _refuses(conn, "bad_channels", permitted="room_presence")
    _refuses(conn, "bad_channels", subscribed=("",))
    _refuses(
        conn,
        "bad_channels",
        subscribed=("room_presence", "room_presence"),
    )
    _refuses(conn, "bad_channels", subscribed=("voice",))
    _refuses(conn, "bad_channels", subscribed=("voice_chat",))
    _refuses(conn, "bad_channels", permitted=("direct_messages",))
    _refuses(conn, "bad_channels", subscribed=("room_presence", None))
    _refuses(conn, "bad_channels", permitted=None)
    _refuses(conn, "bad_channels", subscribed=None)
    _refuses(conn, "bad_channels", subscribed=("subscription-gate-secret",))
    _refuses(conn, "dishonest_claim", hidden_only=1)
    _refuses(conn, "dishonest_claim", balance_feed="yes")
    _refuses(conn, "dishonest_claim", kernel_dm=0)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_subscription_gate"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_subscription_gate)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "permit" not in lowered
        assert "subscrib" not in lowered
        assert "hidden" not in lowered
        assert "kernel" not in lowered
        assert "direct" not in lowered
        assert "feed" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    wider = _store(
        conn,
        permitted=("artifacts", "room_presence", "room_messages"),
    )
    _quiet(wider)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    deliveries = [
        ("artifacts", "room_messages"),
        ("room_messages", "artifacts"),
        (),
        ("commerce",),
        ("positions", "artifacts", "room_messages"),
        ("plugin",),
        ("objects",),
        (
            "room_presence",
            "room_messages",
            "artifacts",
            "objects",
            "positions",
            "commerce",
            "plugin",
        ),
    ]
    for channels in deliveries:
        seen = _store(conn, subscribed=channels)
        _quiet(seen, channels)
        repeat = _store(conn, subscribed=channels)
        _quiet(repeat, channels)
    commerce = _store(
        conn,
        permitted=("commerce",),
        subscribed=("commerce",),
    )
    _quiet(commerce, ("commerce",))
    _refuse_all(conn)
    expected = [ACCEPTED]
    expected.extend(_row(channels) for channels in deliveries)
    expected.sort(key=lambda row: str(row[1]))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_subscription_gate" in dumped
    assert "subscription_gate" in dumped
    assert "room_presence" in dumped
    assert "8:commerce" in dumped
    assert "commerce_accounts" not in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "hidden_only", hidden_only=True)
    _refuses(conn, "balance_feed", balance_feed=True)
    _refuses(conn, "kernel_dm", subscribed=("direct_messages",))
    _refuses(
        conn,
        "unauthorized",
        permitted=("room_presence",),
        subscribed=("room_messages",),
    )
    _refuses(conn, "bad_channels", subscribed=["room_presence"])
    _refuses(conn, "dishonest_claim", hidden_only="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_subscription_gate"
    ).fetchone()[0]
    assert count == 0
    assert "room_presence" not in before
    assert "direct_messages" not in before
    assert "subscription-gate-secret" not in before


def test_a_result_that_is_not_a_subscription_gate_writes_nothing() -> None:
    original = live.check_subscription_gate
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "gate"
        return result

    live.check_subscription_gate = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_subscription_gate = original
    assert created["kind"] == "gate"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_subscription_gate

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_subscription_gate = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_subscription_gate = original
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


def test_a_missing_delivery_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["delivers"]

    _swap(conn, missing)


def test_a_delivery_list_is_history_rewrite() -> None:
    conn = _private()

    def listed(result: dict[str, object]) -> None:
        result["delivers"] = ["room_presence"]

    _swap(conn, listed)


def test_a_delivery_string_is_history_rewrite() -> None:
    conn = _private()

    def text(result: dict[str, object]) -> None:
        result["delivers"] = "room_presence"

    _swap(conn, text)


def test_an_empty_delivered_name_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["delivers"] = ("",)

    _swap(conn, empty)


def test_a_non_string_delivered_name_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["delivers"] = ("room_presence", None)

    _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_subscription_gate
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_subscription_gate = noisy
    try:
        created = _store(conn)
    finally:
        live.check_subscription_gate = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_subscription_gate
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_subscription_gate = noisy
    try:
        created = _store(conn)
    finally:
        live.check_subscription_gate = original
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
        ("permitted", _PERMITTED),
        ("subscribed", ("room_presence",)),
        ("hidden_only", True),
        ("balance_feed", True),
        ("kernel_dm", True),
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
        result["hidden_only"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_subscription_gate (
            kind, delivers, readable
        ) VALUES (?, ?, ?)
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
    wider = _store(
        conn,
        permitted=("artifacts", "room_presence", "room_messages"),
    )
    _quiet(wider)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("subscription_gate", _encoded(("room_presence",)), 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_delivery_is_another_row() -> None:
    conn = _private()
    planted = ("subscription_gate", "4:kept", 1)
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [ACCEPTED, planted]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "4:kept" in dumped
    assert "direct_messages" not in dumped


def test_a_returned_name_with_a_colon_stays_one_name() -> None:
    original = live.check_subscription_gate
    conn = _private()
    pending = {"channels": ("a:b",)}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["delivers"] = pending["channels"]
        return result

    sequences = (("a:b",), (":",), ("a", "b"), ("a1:b",))
    live.check_subscription_gate = marked
    try:
        for channels in sequences:
            pending["channels"] = channels
            seen = _store(conn)
            assert seen["delivers"] == channels
            assert seen["stored"] is False
    finally:
        live.check_subscription_gate = original
    expected = [_row(channels) for channels in sequences]
    expected.sort(key=lambda row: str(row[1]))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    assert _encoded(("a:b",)) in dumped
    assert _encoded((":",)) in dumped
    assert _encoded(("a", "b")) in dumped
    assert _encoded(("a1:b",)) in dumped
    assert "direct_messages" not in dumped
    assert "subscription-gate-secret" not in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_subscription_gate
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "subscription-gate-secret"
        result["note"] = "direct_messages"
        result["permitted"] = False
        result["subscribed"] = False
        result["hidden_only"] = False
        result["balance_feed"] = False
        result["kernel_dm"] = False
        result["holds_sol"] = False
        return result

    live.check_subscription_gate = leaked
    try:
        created = _store(conn)
        empty = _store(conn, subscribed=())
    finally:
        live.check_subscription_gate = original
    assert created["kind"] == "subscription_gate"
    assert created["delivers"] == ("room_presence",)
    assert created["readable"] is True
    assert created["stored"] is False
    assert empty["delivers"] == ()
    assert empty["stored"] is False
    assert _rows(conn) == [_row(()), ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "subscription_gate" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_subscription_gate SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_subscription_gate")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCEPTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_subscription_gate(  # type: ignore[misc]
            conn,
            _PERMITTED,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_subscription_gate(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
