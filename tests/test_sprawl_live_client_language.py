"""A client language reading is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_client_language as client_language  # noqa: E402
import sprawl_live_client_language as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    node_id: str = "node-hall",
    user_id: str = "user-mina",
    surface: str = "client_ui",
    way: str | None = "control",
    language: str | None = "en",
    ai_model_plugin: int = 0,
) -> tuple[object, ...]:
    client = surface in {"client_ui", "client_text"}
    if way == "control":
        handler = "client"
        model = 0
    else:
        handler = "plugin"
        model = ai_model_plugin
    return (
        "client_language",
        node_id,
        user_id,
        surface,
        way,
        language,
        handler,
        1 if client else 0,
        0 if client else 1,
        1 if client else 0,
        model,
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        1,
        0,
        1,
        1,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )


ROW = _row()
OTHER = _row(user_id="user-kip")
GARDEN = _row(node_id="node-garden")
MAKE = _row(way="make", ai_model_plugin=1)
MESSAGES = _row(
    surface="messages",
    way=None,
    language=None,
    ai_model_plugin=1,
)
VOICE = _row(surface="voice", way="use", language="fr", ai_model_plugin=0)

_COLUMNS = """
    kind, node_id, user_id, surface, way, language, handler,
    client_surface, stream_plugin, user_can_control, ai_model_plugin,
    universal, protocol_picks_language, sets_client_language,
    node_dictates_client, rewrites_original, original_stays,
    opens_unreadable, takes_ownership, removes_control, control_kept,
    stays_in_base, improves_with_technology, public_may_replace,
    runs_model, translates, changes_ui, between_base_models,
    dictates_movement, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-client-language-")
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
        "node_id": "node-hall",
        "user_id": "user-mina",
        "surface": "client_ui",
        "universal": True,
        "way": "control",
        "handler": "client",
        "language": "en",
        "ai_model_plugin": False,
        "protocol_picks_language": False,
        "node_dictates_client": False,
        "sets_client_language": False,
        "rewrites_original": False,
        "opens_unreadable": False,
        "takes_ownership": False,
        "removes_control": False,
        "stays_in_base": False,
        "improves_with_technology": True,
        "runs_model": False,
        "translates": False,
        "changes_ui": False,
        "between_base_models": False,
        "dictates_movement": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_client_language(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_client_language
            ORDER BY node_id, user_id, surface, way
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except client_language.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    surface: str = "client_ui",
    way: str | None = "control",
    language: str | None = "en",
    ai_model_plugin: bool = False,
) -> None:
    client = surface in {"client_ui", "client_text"}
    handler = "client" if client and way == "control" else "plugin"
    assert result["kind"] == "client_language"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert type(result["node_id"]) is str
    assert type(result["user_id"]) is str
    assert "accepted" not in result
    assert result["surface"] == surface
    assert result["way"] == way
    assert result["language"] == language
    assert result["handler"] == handler
    assert result["client_surface"] is client
    assert result["stream_plugin"] is (not client)
    assert result["user_can_control"] is client
    assert result["ai_model_plugin"] is ai_model_plugin
    assert result["universal"] is True
    assert result["protocol_picks_language"] is False
    assert result["sets_client_language"] is False
    assert result["node_dictates_client"] is False
    assert result["rewrites_original"] is False
    assert result["original_stays"] is True
    assert result["opens_unreadable"] is False
    assert result["takes_ownership"] is False
    assert result["removes_control"] is False
    assert result["control_kept"] is True
    assert result["stays_in_base"] is False
    assert result["improves_with_technology"] is True
    assert result["public_may_replace"] is True
    assert result["runs_model"] is False
    assert result["translates"] is False
    assert result["changes_ui"] is False
    assert result["between_base_models"] is False
    assert result["dictates_movement"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "client-language-secret" not in rendered
    assert "client-language-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "client-language-secret" not in dumped
    assert "client-language-unstored" not in dumped
    assert "stored" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "joins" not in dumped
    assert "installs" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "PRIMARY KEY" not in dumped
    assert "UNIQUE" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_client_language

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_client_language = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_client_language = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_client_language

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_client_language = wrapped
    try:
        try:
            _store(conn, **overrides)
        except client_language.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_client_language = original


def test_a_client_language_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["node_id"] == "node-hall"
    assert created["user_id"] == "user-mina"
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_client_language"]
    _stays_off(_dump(conn))


def test_the_same_four_do_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, joins=False, installs=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_surface_way_user_and_node_are_different_rows() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, user_id="user-kip")
    assert other["user_id"] == "user-kip"
    moved = _store(conn, node_id="node-garden")
    assert moved["node_id"] == "node-garden"
    made = _store(
        conn,
        way="make",
        handler="plugin",
        ai_model_plugin=True,
    )
    _reading(made, way="make", ai_model_plugin=True)
    messages = _store(
        conn,
        surface="messages",
        way=None,
        handler="plugin",
        language=None,
        ai_model_plugin=True,
    )
    _reading(
        messages,
        surface="messages",
        way=None,
        language=None,
        ai_model_plugin=True,
    )
    voice = _store(
        conn,
        surface="voice",
        way="use",
        handler="plugin",
        language="fr",
        ai_model_plugin=False,
    )
    _reading(
        voice,
        surface="voice",
        way="use",
        language="fr",
        ai_model_plugin=False,
    )
    assert _rows(conn) == [GARDEN, OTHER, ROW, MAKE, MESSAGES, VOICE]


def test_a_null_way_matches_itself() -> None:
    conn = _private()
    created = _store(
        conn,
        surface="messages",
        way=None,
        handler="plugin",
        language=None,
        ai_model_plugin=True,
    )
    _reading(
        created,
        surface="messages",
        way=None,
        language=None,
        ai_model_plugin=True,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        surface="messages",
        way=None,
        handler="plugin",
        language=None,
        ai_model_plugin=True,
    )
    assert again["way"] is None
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [MESSAGES]


def test_a_different_language_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    _store(conn, language="en")
    before = _dump(conn)
    try:
        _store(conn, language="es")
    except client_language.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_different_model_for_the_same_null_way_is_history_rewrite() -> None:
    conn = _private()
    _store(
        conn,
        surface="messages",
        way=None,
        handler="plugin",
        language=None,
        ai_model_plugin=True,
    )
    before = _dump(conn)
    try:
        _store(
            conn,
            surface="messages",
            way=None,
            handler="plugin",
            language=None,
            ai_model_plugin=False,
        )
    except client_language.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [MESSAGES]


def test_an_empty_node_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "node_id_missing", node_id="")
    _refuses(conn, "node_id_missing", node_id=_Text("node-hall"))


def test_an_empty_user_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "user_id_missing", user_id="")
    _refuses(conn, "user_id_missing", user_id=_Text("user-mina"))


def test_a_bad_surface_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_surface", surface="room")
    _refuses(conn, "bad_surface", surface="")
    _refuses(conn, "bad_surface", surface=_Text("client_ui"))


def test_a_bad_way_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "language_control", way=None)
    _refuses(conn, "bad_way", way="")
    _refuses(conn, "bad_way", way="sideways")
    _refuses(conn, "bad_way", way=_Text("control"))
    _refuses(
        conn,
        "not_the_client",
        surface="messages",
        way="control",
        handler="plugin",
    )


def test_a_bad_language_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "language_missing", language="")
    _refuses(conn, "language_missing", language=_Text("en"))


def test_a_bad_handler_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "handler_missing", handler=None)
    _refuses(conn, "handler_missing", handler="")
    _refuses(conn, "handler_missing", handler=_Text("client"))
    _refuses(conn, "way_is_the_client", handler="plugin")
    _refuses(conn, "control_is_the_client", ai_model_plugin=True)
    _refuses(
        conn,
        "plugin_handles_it",
        way="make",
        handler="client",
        ai_model_plugin=False,
    )
    _refuses(
        conn,
        "plugin_handles_it",
        surface="voice",
        way="use",
        handler="client",
    )
    _refuses(
        conn,
        "does_not_set",
        sets_client_language=True,
    )
    _refuses(
        conn,
        "not_the_client",
        surface="messages",
        way="make",
        handler="plugin",
        sets_client_language=True,
        ai_model_plugin=False,
    )


def test_a_backend_handler_writes_nothing() -> None:
    conn = _private()
    for name in ("ads", "listings", "markets", "contracts", "identity", "logins"):
        _refuses(conn, "backend_stays", handler=name)
    _refuses(conn, "plugin_handles_it", way="make", handler="listing")


def test_the_protocol_does_not_pick_the_language() -> None:
    conn = _private()
    _refuses(conn, "universal", universal="yes")
    _refuses(conn, "not_universal", universal=False)
    _refuses(conn, "protocol_picks_language", protocol_picks_language=1)
    _refuses(conn, "one_language", protocol_picks_language=True)
    _refuses(conn, "ai_model_plugin", ai_model_plugin="yes")
    _refuses(conn, "node_dictates_client", node_dictates_client="no")
    _refuses(conn, "client_stays_with_user", node_dictates_client=True)


def test_the_original_stays_and_the_reading_does_not_run() -> None:
    conn = _private()
    _refuses(conn, "rewrites_original", rewrites_original=1)
    _refuses(conn, "original_stays", rewrites_original=True)
    _refuses(conn, "opens_unreadable", opens_unreadable="no")
    _refuses(conn, "privacy", opens_unreadable=True)
    _refuses(conn, "takes_ownership", takes_ownership=0)
    _refuses(conn, "ownership", takes_ownership=True)
    _refuses(conn, "removes_control", removes_control="no")
    _refuses(conn, "control_stays", removes_control=True)
    _refuses(conn, "stays_in_base", stays_in_base="no")
    _refuses(conn, "not_base", stays_in_base=True)
    _refuses(conn, "improves_with_technology", improves_with_technology="yes")
    _refuses(conn, "does_not_improve", improves_with_technology=False)
    _refuses(conn, "runs_model", runs_model="no")
    _refuses(conn, "does_not_run", runs_model=True)
    _refuses(conn, "translates", translates=1)
    _refuses(conn, "does_not_translate", translates=True)
    _refuses(conn, "changes_ui", changes_ui="no")
    _refuses(conn, "does_not_change", changes_ui=True)
    _refuses(conn, "between_base_models", between_base_models="no")
    _refuses(conn, "not_base_models", between_base_models=True)
    _refuses(conn, "dictates_movement", dictates_movement="no")
    _refuses(conn, "does_not_dictate", dictates_movement=True)


def test_a_join_or_an_install_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "joins", joins="no")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "installs", installs=1)
    _refuses(conn, "does_not_install", installs=True)


def test_a_balance_on_the_input_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "holds_sol", holds_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=1)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_fixed_field_records_as_the_value_that_reading_requires() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        for name in (
            "kind",
            "handler",
            "client_surface",
            "stream_plugin",
            "user_can_control",
            "ai_model_plugin",
            "universal",
            "protocol_picks_language",
            "sets_client_language",
            "node_dictates_client",
            "rewrites_original",
            "original_stays",
            "opens_unreadable",
            "takes_ownership",
            "removes_control",
            "control_kept",
            "stays_in_base",
            "improves_with_technology",
            "public_may_replace",
            "runs_model",
            "translates",
            "changes_ui",
            "between_base_models",
            "dictates_movement",
            "joins",
            "installs",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "stored",
            "readable",
            "accepted",
        ):
            result.pop(name, None)

    created = _with(conn, dropped)
    assert "kind" not in created
    assert "accepted" not in created
    assert "handler" not in created
    assert "ai_model_plugin" not in created
    assert created["surface"] == "client_ui"
    assert created["way"] == "control"
    assert created["language"] == "en"
    assert _rows(conn) == [ROW]


def test_a_stream_missing_handler_records_as_plugin() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("handler")
        result.pop("client_surface")
        result.pop("stream_plugin")
        result.pop("user_can_control")

    created = _with(
        conn,
        dropped,
        surface="messages",
        way=None,
        handler="plugin",
        language=None,
        ai_model_plugin=True,
    )
    assert "handler" not in created
    assert created["surface"] == "messages"
    assert created["way"] is None
    assert created["ai_model_plugin"] is True
    assert _rows(conn) == [MESSAGES]


def test_a_missing_model_on_a_stream_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("ai_model_plugin")

    _mutate(
        conn,
        dropped,
        surface="messages",
        way=None,
        handler="plugin",
        language=None,
        ai_model_plugin=True,
    )
    assert _tables(conn) == []


def test_a_missing_way_or_language_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def drop_way(result: dict[str, object]) -> None:
        result.pop("way")

    _mutate(conn, drop_way)

    def drop_language(result: dict[str, object]) -> None:
        result.pop("language")

    _mutate(conn, drop_language)

    def drop_surface(result: dict[str, object]) -> None:
        result.pop("surface")

    _mutate(conn, drop_surface)
    assert _tables(conn) == []


def test_a_client_null_way_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def cleared(result: dict[str, object]) -> None:
        result["way"] = None

    _mutate(conn, cleared)
    assert _tables(conn) == []


def test_a_stream_control_way_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def controlled(result: dict[str, object]) -> None:
        result["way"] = "control"

    _mutate(
        conn,
        controlled,
        surface="messages",
        way=None,
        handler="plugin",
        language=None,
        ai_model_plugin=True,
    )
    assert _tables(conn) == []


def test_a_wrong_bool_on_the_result_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def flipped(result: dict[str, object]) -> None:
        result["original_stays"] = False

    _mutate(conn, flipped)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_returned_id_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()

    def unnamed(result: dict[str, object]) -> None:
        result.pop("node_id")

    _mutate(conn, unnamed)

    def empty(result: dict[str, object]) -> None:
        result["user_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["node_id"] = _Text("node-hall")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_returned_surface_or_way_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["surface"] = _Text("client_ui")

    _mutate(conn, named)

    def other(result: dict[str, object]) -> None:
        result["way"] = _Text("control")

    _mutate(conn, other)

    def empty(result: dict[str, object]) -> None:
        result["language"] = ""

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_a_returned_handler_that_is_not_the_reading_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["handler"] = _Text("client")

    _mutate(conn, named)

    def placed(result: dict[str, object]) -> None:
        result["handler"] = "plugin"

    _mutate(conn, placed)
    assert _tables(conn) == []


def test_a_kind_that_is_not_client_language_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "translation"

    created = _with(conn, named)
    assert created["kind"] == "translation"
    assert _tables(conn) == []


def test_a_kind_subclass_of_client_language_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("client_language")

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("other")

    created = _with(conn, named)
    assert created["kind"] == "other"
    assert _tables(conn) == []


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert _dump(conn) == before


def test_a_readable_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["readable"] = _Text("client-language-unstored")

    created = _with(conn, named)
    assert created["readable"] == "client-language-unstored"
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("client-language-unstored")

    created = _with(conn, named)
    assert created["stored"] == "client-language-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _mutate(conn, named)

    def fee(result: dict[str, object]) -> None:
        result["fee"] = _Text("client-language-secret")

    _mutate(conn, fee)

    def balance(result: dict[str, object]) -> None:
        result["balance"] = True

    _mutate(conn, balance)

    def joined(result: dict[str, object]) -> None:
        result["joins"] = _Text("no")

    _mutate(conn, joined)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["balance"] is False
    assert created["fee"] is False
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_planted_different_language_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[5] = "es"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_client_language ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_client_language ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ROW)})
        """,
        ROW,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[29] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_client_language ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_client_language SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_client_language")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
