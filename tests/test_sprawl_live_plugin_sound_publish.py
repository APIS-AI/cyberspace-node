"""A plugin sound ask is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_sound_publish as live  # noqa: E402
import sprawl_plugin_sound_publish as sound  # noqa: E402


class _Text(str):
    pass


def _row(
    source: str = "voice",
    mode: str = "say",
    x: float | None = None,
    y: float | None = None,
    z: float | None = None,
    placed: int = 0,
) -> tuple[object, ...]:
    return (
        "plugin_sound_publish",
        source,
        mode,
        x,
        y,
        z,
        placed,
        "sound.publish",
        "sound.publish",
        "session",
        1,
        1,
    )


LINE = _row()
PLACED = _row("voice", "say", 1.0, 2.5, 3.0, 1)
WHISPER = _row("voice", "whisper")
SHOUT = _row("voice", "shout")
PLUGIN = _row("plugin")
PLUGIN_ZERO = _row("plugin", "say", 0.0, 0.0, 0.0, 1)
STREAM = _row("stream", "shout")
USER = _row("user_sound")

_COLUMNS = """
    kind, source, mode, x, y, z, placed, action_id, permission_id, scope,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-sound-publish-")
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


def _named(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {"source": "voice"}
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_sound_publish(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_sound_publish
            ORDER BY source, mode, x, y, z
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except sound.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    source: str = "voice",
    mode: str = "say",
    x: float | None = None,
    y: float | None = None,
    z: float | None = None,
    placed: bool = False,
) -> None:
    assert result["kind"] == "plugin_sound_publish"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["published"] is False
    assert result["hears"] is False
    assert result["delegable"] is False
    assert result["joins"] is False
    assert result["separate_grant"] is False
    assert result["action_id"] == "sound.publish"
    assert type(result["action_id"]) is str
    assert result["permission_id"] == "sound.publish"
    assert result["scope"] == "session"
    assert result["source"] == source
    assert type(result["source"]) is str
    assert result["mode"] == mode
    assert type(result["mode"]) is str
    assert result["placed"] is placed
    assert result["x"] == x
    assert result["y"] == y
    assert result["z"] == z
    if x is not None:
        assert type(result["x"]) is float
        assert type(result["y"]) is float
        assert type(result["z"]) is float
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "enabled" not in result
    assert "stores" not in result
    assert "delegates" not in result
    assert "publishes" not in result
    assert "sound-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "sound-secret" not in dumped
    assert "published" not in dumped
    assert "hears" not in dumped
    assert "delegable" not in dumped
    assert "joins" not in dumped
    assert "separate_grant" not in dumped
    assert "enabled" not in dumped
    assert "stores" not in dumped
    assert "delegates" not in dumped
    assert "publishes" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "lamport" not in dumped
    assert "solana" not in dumped
    assert "node_id" not in dumped
    assert "user_id" not in dumped


def _with(conn: sqlite3.Connection, change, save=_save) -> dict[str, object]:
    original = live.check_plugin_sound_publish

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_sound_publish = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_sound_publish = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_sound_publish

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_sound_publish = wrapped
    try:
        try:
            save(conn)
        except sound.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_sound_publish = original


def test_a_sound_ask_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn, source=" VOICE ", mode=" SAY ")
    _reading(created)
    assert "enabled" not in created
    assert "publishes" not in created
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_sound_publish"]
    _stays_off(_dump(conn))


def test_the_same_ask_does_not_write_again() -> None:
    conn = _private()
    _save(conn, source=" VOICE ", mode=" SAY ")
    before = _dump(conn)
    changes = conn.total_changes
    for overrides in (
        {},
        {"mode": None},
        {"mode": ""},
        {"mode": "   "},
        {"mode": _Text("")},
        {"source": "voice", "mode": "say"},
        {"x": None, "y": None, "z": None},
        {
            "enabled": True,
            "separate_grant": False,
            "stores": False,
            "delegates": False,
            "publishes": False,
            "joins": False,
            "holds_sol": False,
            "writes_balance": False,
            "routes_sol": False,
        },
    ):
        again = _save(conn, **overrides)
        _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_one_and_one_point_zero_are_the_same_point() -> None:
    conn = _private()
    created = _save(conn, source="plugin", mode="shout", x=1, y=2, z=3)
    _reading(
        created,
        source="plugin",
        mode="shout",
        x=1.0,
        y=2.0,
        z=3.0,
        placed=True,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, source="plugin", mode="shout", x=1.0, y=2.0, z=3.0)
    _reading(
        again,
        source="plugin",
        mode="shout",
        x=1.0,
        y=2.0,
        z=3.0,
        placed=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [_row("plugin", "shout", 1.0, 2.0, 3.0, 1)]


def test_another_source_mode_or_coordinate_is_another_row() -> None:
    conn = _private()
    _save(conn)
    placed = _save(conn, x=1, y=2.5, z=3)
    _reading(placed, x=1.0, y=2.5, z=3.0, placed=True)
    whisper = _save(conn, mode="whisper")
    _reading(whisper, mode="whisper")
    shout = _save(conn, mode=" SHOUT ")
    _reading(shout, mode="shout")
    plugin = _save(conn, source=" plugin ")
    _reading(plugin, source="plugin")
    zero = _save(conn, source="plugin", x=0, y=0, z=0)
    _reading(zero, source="plugin", x=0.0, y=0.0, z=0.0, placed=True)
    stream = _save(conn, source="stream", mode="shout")
    _reading(stream, source="stream", mode="shout")
    user = _save(conn, source="user_sound")
    _reading(user, source="user_sound")
    assert _rows(conn) == [
        PLUGIN,
        PLUGIN_ZERO,
        STREAM,
        USER,
        LINE,
        PLACED,
        SHOUT,
        WHISPER,
    ]


def test_a_missing_mode_is_say() -> None:
    conn = _private()
    created = _save(conn, source="stream", mode=_Text(""))
    _reading(created, source="stream")
    assert _rows(conn) == [_row("stream")]


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_sound_source", source="sound-secret", mode="yell")
    _refuses(conn, "bad_sound_source", source=_Text("voice"), mode="yell")
    _refuses(conn, "bad_sound_source", source=1, mode="yell")
    _refuses(conn, "bad_sound_source", source=None, mode="yell")
    _refuses(conn, "bad_sound_source", source="parcel_local", mode="yell")
    _refuses(conn, "invalid_chat_mode", mode=_Text("say"), x=1)
    _refuses(conn, "invalid_chat_mode", mode=1, x=1)
    _refuses(conn, "invalid_chat_mode", mode="yell", x=1)
    _refuses(
        conn,
        "position_invalid",
        source=" VOICE ",
        mode=" SAY ",
        x=1,
        enabled=False,
    )
    _refuses(conn, "position_invalid", x=1, y=2, enabled=False)
    _refuses(conn, "position_invalid", z=0, enabled=False)
    _refuses(conn, "position_invalid", x=True, y=1, z=1, enabled=False)
    _refuses(conn, "position_invalid", x="1", y=0, z=0, enabled=False)
    _refuses(conn, "position_invalid", x=float("nan"), y=0, z=0, enabled=False)
    _refuses(conn, "position_invalid", x=float("inf"), y=0, z=0, enabled=False)
    _refuses(conn, "position_invalid", x=float("-inf"), y=0, z=0, enabled=False)
    _refuses(conn, "enabled", enabled="yes", separate_grant=True)
    _refuses(conn, "plugin_disabled", enabled=False, separate_grant=True)
    _refuses(conn, "separate_grant", separate_grant="yes", stores=True)
    _refuses(conn, "separate_grant", separate_grant=True, stores=True)
    _refuses(conn, "stores", stores="yes", delegates=True)
    _refuses(conn, "does_not_store", stores=True, delegates=True)
    _refuses(conn, "delegates", delegates="yes", publishes=True)
    _refuses(conn, "not_delegable", delegates=True, publishes=True)
    _refuses(conn, "publishes", publishes="yes", joins=True)
    _refuses(conn, "does_not_publish", publishes=True, joins=True)
    _refuses(conn, "joins", joins="yes", holds_sol=True)
    _refuses(conn, "does_not_join", joins=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol="yes", writes_balance=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance="yes", routes_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _dump(conn) == before


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [LINE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_artifact_list"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("plugin_sound_publish")))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [LINE]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("readable", "yes"))
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "accepted" not in created
    assert _rows(conn) == [LINE]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", "yes"))
    assert _tables(conn) == []


def test_a_bad_source_or_mode_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("source"))
    _mutate(conn, lambda result: result.__setitem__("source", " voice"))
    _mutate(conn, lambda result: result.__setitem__("source", _Text("voice")))
    _mutate(conn, lambda result: result.__setitem__("source", "nope"))
    _mutate(conn, lambda result: result.pop("mode"))
    _mutate(conn, lambda result: result.__setitem__("mode", " say"))
    _mutate(conn, lambda result: result.__setitem__("mode", _Text("say")))
    _mutate(conn, lambda result: result.__setitem__("mode", "yell"))
    assert _tables(conn) == []


def test_a_missing_placed_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("placed"))
    assert "placed" not in created
    assert _rows(conn) == [LINE]
    placed = _with(
        conn,
        lambda result: result.pop("placed"),
        save=lambda database: _save(database, source="plugin", x=1, y=2, z=3),
    )
    assert "placed" not in placed
    assert _rows(conn) == [
        _row("plugin", "say", 1.0, 2.0, 3.0, 1),
        LINE,
    ]


def test_a_bad_point_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("x"))
    _mutate(conn, lambda result: result.__setitem__("x", 1))
    _mutate(conn, lambda result: result.__setitem__("x", True))
    _mutate(conn, lambda result: result.__setitem__("x", float("nan")))
    _mutate(conn, lambda result: result.__setitem__("placed", True))
    _mutate(
        conn,
        lambda result: result.update({"x": 1, "y": 2.0, "z": 3.0, "placed": True}),
    )
    _mutate(
        conn,
        lambda result: result.update(
            {"x": True, "y": 1.0, "z": 1.0, "placed": True}
        ),
    )
    _mutate(
        conn,
        lambda result: result.update(
            {"x": float("nan"), "y": 0.0, "z": 0.0, "placed": True}
        ),
    )
    _mutate(
        conn,
        lambda result: result.update({"x": None, "y": 1.0, "z": 1.0, "placed": True}),
    )
    _mutate(conn, lambda result: result.__setitem__("placed", 1))
    assert _tables(conn) == []


def test_a_different_placed_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn, x=1, y=2, z=3)
    before = _dump(conn)
    _mutate(
        conn,
        lambda result: result.__setitem__("placed", False),
        save=lambda database: _save(database, x=1, y=2, z=3),
    )
    assert _dump(conn) == before
    assert _rows(conn) == [_row("voice", "say", 1.0, 2.0, 3.0, 1)]


def test_a_missing_label_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: (
            result.pop("action_id"),
            result.pop("permission_id"),
            result.pop("scope"),
        ),
    )
    assert "action_id" not in created
    assert "permission_id" not in created
    assert "scope" not in created
    assert _rows(conn) == [LINE]


def test_a_wrong_label_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("action_id", ""))
    _mutate(conn, lambda result: result.__setitem__("action_id", _Text("sound.publish")))
    _mutate(conn, lambda result: result.__setitem__("permission_id", "files.external"))
    _mutate(conn, lambda result: result.__setitem__("scope", "owner_files"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("session")))
    assert _tables(conn) == []


def test_a_different_permission_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("permission_id", "sound.other"))
    assert _dump(conn) == before
    assert _rows(conn) == [LINE]


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "published",
        "hears",
        "delegable",
        "joins",
        "separate_grant",
        "enabled",
        "stores",
        "delegates",
        "publishes",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "balance",
        "internal_economy",
        "plugin_object_semantics",
        "fee",
    ):
        _mutate(conn, lambda result, name=name: result.__setitem__(name, True))
        _mutate(conn, lambda result, name=name: result.__setitem__(name, _Text("no")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.update(
            {
                "published": False,
                "hears": False,
                "delegable": False,
                "joins": False,
                "separate_grant": False,
                "enabled": False,
                "stores": False,
                "delegates": False,
                "publishes": False,
                "holds_sol": False,
                "fee": False,
                "balance": False,
            }
        ),
    )
    _reading(created)
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE live_plugin_sound_publish SET readable = 0")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_plugin_sound_publish")
    assert _rows(conn) == [LINE]
