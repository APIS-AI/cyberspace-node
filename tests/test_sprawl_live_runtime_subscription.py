"""A runtime subscription claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_subscription as live  # noqa: E402
import sprawl_runtime_subscription as runtime_subscription  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


class _Bit(int):
    pass


COLUMNS = [
    "kind",
    "channel",
    "subscribed",
    "accepted",
    "readable",
]

VOICE = (
    "runtime_subscription",
    "voice_chat",
    1,
    1,
    1,
)

OBJECTS = (
    "runtime_subscription",
    "objects",
    0,
    1,
    1,
)

PLUGIN = (
    "runtime_subscription",
    "plugin",
    1,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-subscription-")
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
        "channel": "voice_chat",
        "subscribed": True,
        "pushed": False,
        "relayed": False,
        "mirrored": False,
    }
    fields.update(overrides)
    return fields


def _objects(**overrides: object) -> dict[str, object]:
    fields = _fields(channel="objects", subscribed=False)
    fields.update(overrides)
    return fields


def _plugin(**overrides: object) -> dict[str, object]:
    fields = _fields(channel="plugin", subscribed=True)
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_subscription(conn, **_fields(**overrides))


def _store_objects(
    conn: sqlite3.Connection,
    **overrides: object,
) -> dict[str, object]:
    return live.store_runtime_subscription(conn, **_objects(**overrides))


def _store_plugin(
    conn: sqlite3.Connection,
    **overrides: object,
) -> dict[str, object]:
    return live.store_runtime_subscription(conn, **_plugin(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, channel, subscribed, accepted, readable
            FROM live_runtime_subscription
            ORDER BY channel
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except runtime_subscription.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    channel: str = "voice_chat",
    subscribed: bool = True,
) -> None:
    assert result["accepted"] is True
    assert result["channel"] == channel
    assert result["subscribed"] is subscribed
    assert result["stored"] is False
    assert type(result["channel"]) is str
    assert type(result["subscribed"]) is bool
    assert type(result["stored"]) is bool
    assert type(result["accepted"]) is bool
    assert "kind" not in result
    assert "readable" not in result
    assert "pushed" not in result
    assert "relayed" not in result
    assert "mirrored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "subscription-secret" not in rendered
    assert "subscription-unstored" not in rendered
    assert "subscription-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "subscription-secret" not in dumped
    assert "subscription-unstored" not in dumped
    assert "subscription-subclass-print" not in dumped
    assert "channel_missing" not in dumped
    assert "channel_unknown" not in dumped
    assert "dishonest_claim" not in dumped
    assert "unsubscribed_delivery" not in dumped
    assert "pushed" not in dumped
    assert "relayed" not in dumped
    assert "mirrored" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "stored" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "channel_missing", channel="")
    _refuses(conn, "channel_missing", channel=_Text(""))
    _refuses(conn, "channel_missing", channel=None)
    _refuses(conn, "channel_missing", channel=0)
    _refuses(conn, "channel_missing", channel=True)
    _refuses(conn, "channel_missing", channel=b"voice_chat")
    _refuses(
        conn,
        "channel_missing",
        channel="",
        subscribed=_Bit(1),
        pushed=_Bit(1),
        relayed=_Bit(1),
        mirrored=_Bit(1),
    )
    _refuses(conn, "channel_missing", channel=_Text("voice_chat"))
    _refuses(conn, "channel_missing", channel=_Text("objects"))
    _refuses(conn, "channel_missing", channel=_Text("plugin"))
    _refuses(
        conn,
        "dishonest_claim",
        channel="room_messages",
        subscribed=_Bit(1),
        pushed=_Bit(1),
        relayed=_Bit(1),
        mirrored=_Bit(1),
    )
    _refuses(
        conn,
        "dishonest_claim",
        channel="room_messages",
        subscribed=False,
        pushed=_Bit(1),
        relayed=_Bit(1),
        mirrored=_Bit(1),
    )
    _refuses(
        conn,
        "dishonest_claim",
        channel="room_messages",
        subscribed=False,
        pushed=False,
        relayed=_Bit(1),
        mirrored=_Bit(1),
    )
    _refuses(
        conn,
        "dishonest_claim",
        channel="voice_chat",
        subscribed=False,
        pushed=False,
        relayed=False,
        mirrored=_Bit(0),
    )
    _refuses(
        conn,
        "channel_unknown",
        channel="room_messages",
        subscribed=False,
        pushed=True,
        relayed=False,
        mirrored=False,
    )
    _refuses(conn, "channel_unknown", channel="Voice_chat")
    _refuses(conn, "channel_unknown", channel="voice_chat ")
    _refuses(conn, "channel_unknown", channel=" ")
    for channel in ("voice_chat", "objects", "plugin"):
        _refuses(
            conn,
            "unsubscribed_delivery",
            channel=channel,
            subscribed=False,
            pushed=True,
            relayed=False,
            mirrored=False,
        )
        _refuses(
            conn,
            "unsubscribed_delivery",
            channel=channel,
            subscribed=False,
            pushed=False,
            relayed=True,
            mirrored=False,
        )
        _refuses(
            conn,
            "unsubscribed_delivery",
            channel=channel,
            subscribed=False,
            pushed=False,
            relayed=False,
            mirrored=True,
        )


def test_a_channel_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [VOICE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [VOICE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_subscription)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_subscription"]


def test_three_channels_are_three_rows() -> None:
    conn = _private()
    created = _store(conn, pushed=True, relayed=True, mirrored=True)
    _claim(created)
    quiet = _store_objects(conn)
    _claim(quiet, "objects", False)
    placed = _store_plugin(conn)
    _claim(placed, "plugin", True)
    assert _rows(conn) == [OBJECTS, PLUGIN, VOICE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, pushed=False, relayed=False, mirrored=False)
    again_objects = _store_objects(conn)
    again_plugin = _store_plugin(conn, pushed=True, relayed=True, mirrored=True)
    _claim(again)
    _claim(again_objects, "objects", False)
    _claim(again_plugin, "plugin", True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OBJECTS, PLUGIN, VOICE]


def test_subscribed_true_keeps_one_row_for_every_delivery_mix() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    for pushed in (False, True):
        for relayed in (False, True):
            for mirrored in (False, True):
                again = _store(
                    conn,
                    pushed=pushed,
                    relayed=relayed,
                    mirrored=mirrored,
                )
                _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [VOICE]


def test_a_different_subscribed_bit_is_history_rewrite() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", subscribed=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [VOICE]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_string_subclass_of_an_accepted_channel_is_channel_missing() -> None:
    conn = _private()
    _refuses(conn, "channel_missing", channel=_Text("voice_chat"))
    assert _tables(conn) == []


def test_each_channel_subclass_is_channel_missing() -> None:
    conn = _private()
    for channel in ("voice_chat", "objects", "plugin"):
        _refuses(conn, "channel_missing", channel=_Text(channel))
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_subscription_writes_nothing() -> None:
    original = live.check_runtime_subscription
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_subscription = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert created["kind"] == "runtime_login"
    assert created["channel"] == "voice_chat"
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_subscription
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 7
        return result

    live.check_runtime_subscription = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert created["kind"] == 7
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [VOICE]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_subscription
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_subscription"
        return result

    live.check_runtime_subscription = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert created["kind"] == "runtime_subscription"
    assert type(created["kind"]) is str
    assert created["channel"] == "voice_chat"
    assert created["subscribed"] is True
    assert created["stored"] is False
    assert again["channel"] == "voice_chat"
    assert _rows(conn) == [VOICE]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_subscription

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_subscription = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_subscription = original
    assert _tables(conn) == []


def test_a_kind_subclass_of_runtime_subscription_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_subscription")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_subscription
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_subscription = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_runtime_subscription
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_runtime_subscription = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert "stored" not in created
    assert _rows(conn) == [VOICE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_subscription)")
    ]
    assert "stored" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert created["stored"] is False
    assert created["channel"] == "voice_chat"
    assert _rows(conn) == [VOICE]
    assert "stored" not in _dump(conn)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_subscription
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_subscription = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_subscription
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_subscription = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert created["stored"] == 0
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


def test_a_missing_channel_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("channel", None)

    _swap(conn, missing)


def test_an_empty_channel_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["channel"] = ""

    _swap(conn, empty)


def test_a_channel_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["channel"] = 1

    _swap(conn, other)


def test_a_returned_channel_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["channel"] = _Text("voice_chat")

    _swap(conn, named)


def test_a_returned_channel_outside_the_three_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["channel"] = "room_messages"

    _swap(conn, other)


def test_changing_the_channel_to_runtime_subscription_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["channel"] = "runtime_subscription"

    _swap(conn, other)


def test_a_missing_subscribed_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("subscribed")

    _swap(conn, missing)


def test_a_subscribed_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["subscribed"] = 1

    _swap(conn, noisy)


def test_a_subscribed_bit_subclass_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["subscribed"] = _Bit(1)

    _swap(conn, noisy)


def test_subscribed_false_is_a_first_row() -> None:
    conn = _private()
    created = _store_objects(conn)
    _claim(created, "objects", False)
    assert _rows(conn) == [OBJECTS]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store_objects(conn)
    _claim(again, "objects", False)
    assert _dump(conn) == before
    assert conn.total_changes == changes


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
        result["balance"] = "subscription-secret"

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
        result["balance"] = _Text("subscription-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_subscription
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

    live.check_runtime_subscription = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["channel"] == "voice_chat"
    assert created["subscribed"] is True
    assert created["stored"] is False
    assert _rows(conn) == [VOICE]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped


def test_delivery_bits_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_subscription
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["pushed"] = True
        result["relayed"] = False
        result["mirrored"] = True
        return result

    live.check_runtime_subscription = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert created["pushed"] is True
    assert created["relayed"] is False
    assert created["mirrored"] is True
    assert created["channel"] == "voice_chat"
    assert created["subscribed"] is True
    assert _rows(conn) == [VOICE]
    dumped = _dump(conn)
    assert "pushed" not in dumped
    assert "relayed" not in dumped
    assert "mirrored" not in dumped


def test_extra_fields_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_subscription
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "subscription-secret"
        result["note"] = "subscription-unstored"
        return result

    live.check_runtime_subscription = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_subscription = original
    assert created["channel"] == "voice_chat"
    assert created["secret"] == "subscription-secret"
    assert _rows(conn) == [VOICE]
    dumped = _dump(conn)
    assert "subscription-secret" not in dumped
    assert "subscription-unstored" not in dumped
    assert "voice_chat" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_subscription (
            kind, channel, subscribed, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_channel_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, VOICE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, pushed=True, relayed=True, mirrored=True)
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
    _planted_differs(conn, ("runtime_subscription", "voice_chat", 1, 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_subscription", "voice_chat", 1, 1, 0))


def test_a_planted_subscribed_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_subscription", "voice_chat", 0, 1, 1))


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_subscription
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "subscription-secret"
        return result

    live.check_runtime_subscription = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_subscription = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [VOICE]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_subscription SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_subscription")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [VOICE]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_subscription(  # type: ignore[call-arg]
            conn,
            **_fields(body="subscription-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_subscription(  # type: ignore[call-arg]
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
        live.store_runtime_subscription(  # type: ignore[misc]
            conn,
            "voice_chat",
            True,
            False,
            False,
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_subscription(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
