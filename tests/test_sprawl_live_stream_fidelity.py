"""A stream fidelity is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_fidelity as live  # noqa: E402
import sprawl_stream_fidelity as fidelity  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    family: str = "feature_channel",
    name: str = "room_messages",
    stream_fidelity: str = "recover",
    folded: int = 0,
    derivative: int = 0,
    predicted: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_fidelity",
        family,
        name,
        stream_fidelity,
        folded,
        derivative,
        predicted,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, family, name, fidelity, folded, derivative, predicted, accepted,
    readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "family": "feature_channel",
        "name": "room_messages",
    }
    fields.update(overrides)
    return live.store_stream_fidelity(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_fidelity'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_fidelity
            """
        )
    ]
    return sorted(found_rows)


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_stream_fidelity

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_fidelity = wrapped
    try:
        with pytest.raises(fidelity.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_fidelity = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_fidelity

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_fidelity = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_fidelity = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_stream_fidelity)")
    ]


def test_a_fidelity_keeps_the_maximum_readable() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_fidelity"
    assert created["family"] == "feature_channel"
    assert created["name"] == "room_messages"
    assert created["fidelity"] == "recover"
    assert created["readable"] is True
    assert created["folded"] is False
    assert created["derivative"] is False
    assert created["predicted"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert created["stored"] is False
    assert "accepted" not in created
    assert "joins" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "family",
        "name",
        "fidelity",
        "folded",
        "derivative",
        "predicted",
        "accepted",
        "readable",
    ]
    for name in _names(conn):
        assert "balance" not in name
        assert "lamport" not in name
        assert "fee" not in name
    for name in (
        "joins",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "stored",
        "balance",
        "fee",
        "ghost",
        "requested",
        "wake_interval",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_stream_fidelity"]
    source = inspect.getsource(live)
    assert "check_room_interior(" not in source
    assert "store_room_interior(" not in source
    assert "import sprawl_live_stream_pull" not in source
    assert "import sprawl_live_room_interior" not in source
    assert "FEATURE_CHANNELS" not in source
    assert "PLUGIN_SIGNALS" not in source
    assert "class ObservationError" not in source
    assert "sprawl_node_runtime" not in source
    assert "check_sound_reach(" not in source


def test_a_different_stream_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, family="feature_channel", name="positions")
    _save(conn, family="plugin_signal", name="room.on_message")
    _save(conn, family="plugin_signal", name="object.on_position_change")
    _save(conn, family="plugin_signal", name="resident.wake")
    _save(conn, family="user_datastream", name="voice")
    _save(
        conn,
        family="feature_channel",
        name="plugin:motion",
        fidelity="latest",
    )
    assert _rows(conn) == sorted(
        [
            ON,
            _row(
                family="feature_channel",
                name="positions",
                stream_fidelity="latest",
                folded=1,
                derivative=1,
            ),
            _row(
                family="plugin_signal",
                name="room.on_message",
            ),
            _row(
                family="plugin_signal",
                name="object.on_position_change",
                stream_fidelity="latest",
                folded=1,
                derivative=1,
            ),
            _row(
                family="plugin_signal",
                name="resident.wake",
                stream_fidelity="latest",
                folded=1,
            ),
            _row(family="user_datastream", name="voice"),
            _row(
                family="feature_channel",
                name="plugin:motion",
                stream_fidelity="latest",
                folded=1,
            ),
        ]
    )


def test_a_whitespace_name_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, family="feature_channel", name=" ")
    assert created["name"] == " "
    assert created["fidelity"] == "recover"
    assert created["folded"] is False
    assert created["derivative"] is False
    assert _rows(conn) == [_row(name=" ")]


def test_a_whitespace_name_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["name"] = " "

    created = _with(conn, named)
    assert created["name"] == " "
    assert _rows(conn) == sorted([ON, _row(name=" ")])


def test_a_plain_string_outside_the_catalog_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["family"] = "other"
        result["name"] = "not-listed"
        result["fidelity"] = "custom"

    created = _with(conn, named)
    assert created["family"] == "other"
    assert created["name"] == "not-listed"
    assert created["fidelity"] == "custom"
    assert created["folded"] is False
    assert _rows(conn) == sorted(
        [ON, _row(family="other", name="not-listed", stream_fidelity="custom")]
    )


def test_a_normalized_user_name_is_the_same_row() -> None:
    conn = _private()
    created = _save(conn, family="user_datastream", name=" Voice ")
    assert created["name"] == "voice"
    assert created["fidelity"] == "recover"
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, family="user_datastream", name="voice")
    assert again["name"] == "voice"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [_row(family="user_datastream", name="voice")]


def test_refusals_do_not_write() -> None:
    cases = (
        ({"family": "nope"}, "bad_family"),
        ({"family": " "}, "bad_family"),
        ({"family": None}, "bad_family"),
        ({"family": "read"}, "not_a_stream"),
        ({"family": "act"}, "not_a_stream"),
        ({"family": "login"}, "not_a_stream"),
        ({"name": ""}, "bad_stream"),
        ({"name": None}, "bad_stream"),
        (
            {"family": "plugin_signal", "name": _Text("stream-secret")},
            "bad_stream",
        ),
        ({"family": "plugin_signal", "name": "nope"}, "bad_stream"),
        ({"family": "user_datastream", "name": " "}, "bad_stream"),
        ({"family": "user_datastream", "name": ""}, "bad_stream"),
        ({"fidelity": "latest"}, "fidelity_mismatch"),
        ({"requested": "latest"}, "fidelity_refused"),
        (
            {
                "family": "user_datastream",
                "name": "custom.bytes",
                "fidelity": "latest",
            },
            "fidelity_refused",
        ),
        ({"ghost": True}, "ghost_not_fidelity"),
        ({"ghost": 1}, "dishonest_claim"),
        ({"predicted": True}, "prediction_not_delivered"),
        ({"wake_interval": 1}, "wake_interval_not_a_field"),
        ({"holds_sol": True}, "holds_sol"),
        ({"holds_sol": 1}, "dishonest_claim"),
        ({"writes_balance": True}, "writes_balance"),
        ({"writes_balance": 1}, "dishonest_claim"),
        ({"routes_sol": True}, "routes_sol"),
        ({"routes_sol": 1}, "dishonest_claim"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(fidelity.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "stream-secret" not in repr(_rows(conn))


def test_a_string_subclass_the_check_returns_is_history_rewrite() -> None:
    conn = _private()
    with pytest.raises(fidelity.ObservationError) as family_name:
        _save(
            conn,
            family=_Text("plugin_signal"),
            name="room.on_message",
        )
    assert family_name.value.code == "history_rewrite"
    assert _tables(conn) == []
    with pytest.raises(fidelity.ObservationError) as signal_name:
        _save(conn, family="plugin_signal", name=_Text("room.on_message"))
    assert signal_name.value.code == "history_rewrite"
    assert _tables(conn) == []
    with pytest.raises(fidelity.ObservationError) as declared:
        _save(
            conn,
            family="feature_channel",
            name="plugin:motion",
            fidelity=_Text("latest"),
        )
    assert declared.value.code == "history_rewrite"
    assert _tables(conn) == []


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(fidelity.ObservationError) as caught:
        live.store_stream_fidelity(
            None,
            family="feature_channel",
            name="room_messages",
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("kind", None)

    created = _with(conn, named)
    assert "kind" not in created
    assert _rows(conn) == [ON]


def test_a_missing_predicted_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["predicted"]

    created = _with(conn, named)
    assert "predicted" not in created
    assert _rows(conn) == [ON]
    assert "predicted" in _names(conn)


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, named)
    assert "readable" not in created
    assert _rows(conn) == [ON]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "accepted" not in created
    assert _rows(conn) == [ON]


def test_a_missing_money_flag_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["holds_sol"]
        del result["writes_balance"]
        del result["routes_sol"]

    created = _with(conn, named)
    assert "holds_sol" not in created
    assert "writes_balance" not in created
    assert "routes_sol" not in created
    assert _rows(conn) == [ON]
    for name in ("holds_sol", "writes_balance", "routes_sol"):
        assert name not in _names(conn)


def test_a_missing_key_on_the_return_is_history_rewrite() -> None:
    for field in ("family", "name", "fidelity", "folded", "derivative"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_key_on_the_return_is_history_rewrite() -> None:
    for field in ("family", "name", "fidelity"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in ("family", "name", "fidelity", "kind"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            if chosen not in result:
                result[chosen] = _Text("stream_fidelity")
            else:
                result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_key_whose_type_is_not_str_is_history_rewrite() -> None:
    for field in ("family", "name", "fidelity"):
        for planted in (None, 1, True, False):
            conn = _private()

            def named(
                result: dict[str, object],
                chosen: str = field,
                value: object = planted,
            ) -> None:
                result[chosen] = value

            _mutate(conn, named)
            assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_pull"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_choice_that_is_not_a_bool_is_history_rewrite() -> None:
    for field in ("folded", "derivative"):
        for planted in (None, 0, 1, "false"):
            conn = _private()

            def named(
                result: dict[str, object],
                chosen: str = field,
                value: object = planted,
            ) -> None:
                result[chosen] = value

            _mutate(conn, named)
            assert _tables(conn) == []


def test_a_true_predicted_is_history_rewrite() -> None:
    for planted in (True, 0, 1, None, "false"):
        conn = _private()

        def named(result: dict[str, object], value: object = planted) -> None:
            result["predicted"] = value

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_readable_that_is_not_true_is_history_rewrite() -> None:
    for planted in (False, 1, None):
        conn = _private()

        def named(result: dict[str, object], value: object = planted) -> None:
            result["readable"] = value

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_true_balance_flag_is_history_rewrite() -> None:
    for name in ("holds_sol", "writes_balance", "routes_sol"):
        conn = _private()

        def named(result: dict[str, object], planted: str = name) -> None:
            result[planted] = True

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_ghost_that_is_not_false_is_history_rewrite() -> None:
    for value in (True, 0, None, 1):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["ghost"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_false_ghost_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["ghost"] = False
        result["requested"] = False
        result["wake_interval"] = False

    created = _with(conn, named)
    assert created["ghost"] is False
    assert created["requested"] is False
    assert created["wake_interval"] is False
    assert _rows(conn) == [ON]
    assert "ghost" not in _names(conn)
    assert "requested" not in _names(conn)
    assert "wake_interval" not in _names(conn)


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    for value in (True, 0, None):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["joins"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_false_joins_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = False

    created = _with(conn, named)
    assert created["joins"] is False
    assert _rows(conn) == [ON]
    assert "joins" not in _names(conn)


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = 0

    created = _with(conn, named)
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = False

    created = _with(conn, named)
    assert created["closed"] is False
    assert _rows(conn) == [ON]
    assert "closed" not in _names(conn)


def test_a_true_stores_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_stores_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = False

    created = _with(conn, named)
    assert created["stores"] is False
    assert _rows(conn) == [ON]
    assert "stores" not in _names(conn)


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_fidelity ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_folded_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[4] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_derivative_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[5] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_predicted_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[6] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_three_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["kind"] == "stream_fidelity"
    assert again["family"] == "feature_channel"
    assert again["name"] == "room_messages"
    assert again["fidelity"] == "recover"
    assert again["folded"] is False
    assert again["derivative"] is False
    assert again["predicted"] is False
    assert again["stored"] is False
    assert again["holds_sol"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_fidelity SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_fidelity")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
