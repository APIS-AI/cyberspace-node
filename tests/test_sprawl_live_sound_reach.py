"""A sound reach is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_chat_reach as chat  # noqa: E402
import sprawl_live_sound_reach as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    source: str = "voice",
    mode: str = "say",
    reason: str = "same_parcel",
    hears: int = 1,
    same_parcel: int = 1,
) -> tuple[object, ...]:
    return (
        "sound",
        source,
        mode,
        reason,
        hears,
        same_parcel,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, source, mode, reason, hears, same_parcel, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "source": "voice",
        "mode": "say",
        "speaker_parcel": "parcel-1",
        "listener_parcel": "parcel-1",
        "speaker_position": [0, 0, 0],
        "listener_position": [1, 0, 0],
    }
    fields.update(overrides)
    return live.store_sound_reach(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_sound_reach'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_sound_reach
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
    original = live.check_sound_reach

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_sound_reach = wrapped
    try:
        with pytest.raises(chat.ChatReachError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_sound_reach = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_sound_reach

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_sound_reach = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_sound_reach = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_sound_reach)")
    ]


def test_a_voice_say_keeps_the_reach_readable() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "sound"
    assert created["source"] == "voice"
    assert created["mode"] == "say"
    assert created["reason"] == "same_parcel"
    assert created["hears"] is True
    assert created["same_parcel"] is True
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert created["stored"] is False
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "speaker_parcel" not in created
    assert "listener_parcel" not in created
    assert "speaker_position" not in created
    assert "listener_position" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "source",
        "mode",
        "reason",
        "hears",
        "same_parcel",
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
        "speaker_parcel",
        "listener_parcel",
        "speaker_position",
        "listener_position",
        "speaker_emits_public",
        "listener_receives_outside",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_sound_reach"]
    source = inspect.getsource(live)
    assert "check_stream_fidelity(" not in source
    assert "store_stream_fidelity(" not in source
    assert "import sprawl_live_stream_fidelity" not in source
    assert "ObservationError" not in source
    assert "SOUND_SOURCES" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_one_of_the_five_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, source="stream")
    _save(conn, mode="whisper")
    _save(
        conn,
        speaker_parcel="parcel-1",
        listener_parcel="parcel-2",
    )
    _save(conn, listener_position=[100, 0, 0])
    _save(conn, listener_position=None)
    assert _rows(conn) == sorted(
        [
            ON,
            _row(source="stream"),
            _row(mode="whisper"),
            _row(reason="in_range", same_parcel=0),
            _row(reason="out_of_range", hears=0),
            _row(reason="position_missing", hears=0),
        ]
    )


def test_a_whitespace_field_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)
    for field in ("source", "mode", "reason"):

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = " "

        created = _with(conn, named)
        assert created[field] == " "
    assert _rows(conn) == sorted(
        [
            ON,
            _row(source=" "),
            _row(mode=" "),
            _row(reason=" "),
        ]
    )


def test_a_plain_string_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["source"] = "other"
        result["mode"] = "yell"
        result["reason"] = "custom"

    created = _with(conn, named)
    assert created["source"] == "other"
    assert created["mode"] == "yell"
    assert created["reason"] == "custom"
    assert _rows(conn) == sorted([ON, _row(source="other", mode="yell", reason="custom")])


def test_the_store_does_not_recompute_the_bits() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["hears"] = False
        result["same_parcel"] = False

    created = _with(conn, named)
    assert created["hears"] is False
    assert created["same_parcel"] is False
    assert created["source"] == "voice"
    assert _rows(conn) == [_row(hears=0, same_parcel=0)]


def test_refusals_do_not_write() -> None:
    cases = (
        ({"source": _Text("sound-secret")}, "bad_sound_source"),
        ({"source": ""}, "bad_sound_source"),
        ({"source": None}, "bad_sound_source"),
        ({"source": "nope"}, "bad_sound_source"),
        ({"mode": "yell"}, "invalid_chat_mode"),
        ({"mode": _Text("yell")}, "invalid_chat_mode"),
        ({"speaker_emits_public": 1}, "invalid_chat_privacy"),
        ({"listener_receives_outside": "yes"}, "invalid_chat_privacy"),
        ({"speaker_position": "here"}, "position_invalid"),
        ({"listener_position": [0, 0]}, "position_invalid"),
        ({"speaker_position": [float("inf"), 0, 0]}, "position_invalid"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(chat.ChatReachError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "sound-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(chat.ChatReachError) as caught:
        live.store_sound_reach(
            None,
            source="voice",
            mode="say",
            speaker_parcel="parcel-1",
            listener_parcel="parcel-1",
            speaker_position=[0, 0, 0],
            listener_position=[1, 0, 0],
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("kind", None)

    created = _with(conn, named)
    assert "kind" not in created
    assert _rows(conn) == [ON]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "accepted" not in created
    assert _rows(conn) == [ON]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "readable" not in created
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


def test_a_missing_text_on_the_return_is_history_rewrite() -> None:
    for field in ("source", "mode", "reason"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_text_on_the_return_is_history_rewrite() -> None:
    for field in ("source", "mode", "reason"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in ("source", "mode", "reason", "kind"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            if chosen not in result:
                result[chosen] = _Text("sound")
            else:
                result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_text_whose_type_is_not_str_is_history_rewrite() -> None:
    for field in ("source", "mode", "reason"):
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


def test_a_missing_bit_is_history_rewrite() -> None:
    for field in ("hears", "same_parcel"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_bit_whose_type_is_not_bool_is_history_rewrite() -> None:
    for field in ("hears", "same_parcel"):
        for planted in (None, 0, 1, "true"):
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
        result["kind"] = "chat"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_true_balance_flag_is_history_rewrite() -> None:
    for name in ("holds_sol", "writes_balance", "routes_sol"):
        conn = _private()

        def named(result: dict[str, object], planted: str = name) -> None:
            result[planted] = True

        _mutate(conn, named)
        assert _tables(conn) == []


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
        INSERT INTO live_sound_reach ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_kind_for_the_same_five_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[0] = "chat"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_five_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["source"] == "voice"
    assert again["mode"] == "say"
    assert again["reason"] == "same_parcel"
    assert again["hears"] is True
    assert again["same_parcel"] is True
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
        conn.execute("UPDATE live_sound_reach SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_sound_reach")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
