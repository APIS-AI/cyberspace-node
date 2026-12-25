"""A translation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_translation as translation  # noqa: E402
import sprawl_live_translation as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    node_id: str = "node-hall",
    user_id: str = "user-mina",
    scope: str = "self",
    small_ai_model: int = 1,
) -> tuple[object, ...]:
    for_self = 1 if scope == "self" else 0
    covers = 1 if scope == "node" else 0
    return (
        "translation",
        node_id,
        user_id,
        scope,
        "plugin",
        "plugin",
        for_self,
        covers,
        small_ai_model,
        1,
        1,
        0,
        0,
        0,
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
NODE_SCOPE = _row(scope="node")
GARDEN = _row(node_id="node-garden")
PLAIN = _row(small_ai_model=0)
NODE_PLAIN = _row(scope="node", small_ai_model=0)

_COLUMNS = """
    kind, node_id, user_id, scope, handler, place, for_self,
    covers_connected, small_ai_model, improves_with_technology,
    public_may_replace, stays_in_base, rewrites_speech,
    opens_unreadable, takes_ownership, runs_model, translates,
    between_base_models, dictates_movement, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-translation-")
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
        "handler": "plugin",
        "scope": "self",
        "small_ai_model": True,
        "improves_with_technology": True,
        "public_may_replace": True,
        "stays_in_base": False,
        "rewrites_speech": False,
        "opens_unreadable": False,
        "takes_ownership": False,
        "runs_model": False,
        "translates": False,
        "between_base_models": False,
        "dictates_movement": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_translation(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_translation
            ORDER BY node_id, user_id, scope
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except translation.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(result: dict[str, object], *,
             scope: str = "self",
             small_ai_model: bool = True) -> None:
    assert result["kind"] == "translation"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert type(result["node_id"]) is str
    assert type(result["user_id"]) is str
    assert "accepted" not in result
    assert result["handler"] == "plugin"
    assert result["place"] == "plugin"
    assert result["scope"] == scope
    assert result["for_self"] is (scope == "self")
    assert result["covers_connected"] is (scope == "node")
    assert result["small_ai_model"] is small_ai_model
    assert result["improves_with_technology"] is True
    assert result["public_may_replace"] is True
    assert result["stays_in_base"] is False
    assert result["rewrites_speech"] is False
    assert result["opens_unreadable"] is False
    assert result["takes_ownership"] is False
    assert result["runs_model"] is False
    assert result["translates"] is False
    assert result["between_base_models"] is False
    assert result["dictates_movement"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "translation-secret" not in rendered
    assert "translation-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "translation-secret" not in dumped
    assert "translation-unstored" not in dumped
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


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_translation

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_translation = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_translation = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_translation

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_translation = wrapped
    try:
        try:
            _store(conn, **overrides)
        except translation.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_translation = original


def test_a_self_translation_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["node_id"] == "node-hall"
    assert created["user_id"] == "user-mina"
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_translation"]
    _stays_off(_dump(conn))


def test_the_same_three_do_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, joins=False, installs=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_node_scope_another_user_and_another_node_are_different_rows() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, user_id="user-kip")
    assert other["user_id"] == "user-kip"
    moved = _store(conn, node_id="node-garden")
    assert moved["node_id"] == "node-garden"
    node_scope = _store(conn, scope="node")
    _reading(node_scope, scope="node")
    assert _rows(conn) == [GARDEN, OTHER, NODE_SCOPE, ROW]


def test_a_reading_without_a_small_model_is_stored() -> None:
    conn = _private()
    created = _store(conn, small_ai_model=False)
    _reading(created, small_ai_model=False)
    assert _rows(conn) == [PLAIN]


def test_a_different_small_model_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    _store(conn, small_ai_model=True)
    before = _dump(conn)
    try:
        _store(conn, small_ai_model=False)
    except translation.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_an_empty_node_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "node_id_missing", node_id="")
    _refuses(conn, "node_id_missing", node_id=_Text("node-hall"))


def test_an_empty_user_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "user_id_missing", user_id="")
    _refuses(conn, "user_id_missing", user_id=_Text("user-mina"))


def test_a_bad_handler_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "handler_missing", handler="")
    _refuses(conn, "handler_missing", handler=_Text("plugin"))


def test_a_backend_handler_writes_nothing() -> None:
    conn = _private()
    for name in ("ads", "listings", "markets", "contracts", "identity", "logins"):
        _refuses(conn, "backend_stays", handler=name)
    _refuses(conn, "plugin_handles_it", handler="listing")


def test_a_bad_scope_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_scope", scope="room")
    _refuses(conn, "bad_scope", scope="")
    _refuses(conn, "bad_scope", scope=_Text("self"))


def test_the_surface_has_to_improve_and_the_public_may_replace_it() -> None:
    conn = _private()
    _refuses(conn, "small_ai_model", small_ai_model="yes")
    _refuses(conn, "small_ai_model", small_ai_model=1)
    _refuses(conn, "improves_with_technology", improves_with_technology="yes")
    _refuses(conn, "does_not_improve", improves_with_technology=False)
    _refuses(conn, "public_may_replace", public_may_replace=1)
    _refuses(conn, "public_replaces", public_may_replace=False)


def test_speech_stays_and_the_reading_does_not_run() -> None:
    conn = _private()
    _refuses(conn, "stays_in_base", stays_in_base="no")
    _refuses(conn, "not_base", stays_in_base=True)
    _refuses(conn, "rewrites_speech", rewrites_speech=1)
    _refuses(conn, "speech_stays", rewrites_speech=True)
    _refuses(conn, "opens_unreadable", opens_unreadable="no")
    _refuses(conn, "privacy", opens_unreadable=True)
    _refuses(conn, "takes_ownership", takes_ownership=0)
    _refuses(conn, "ownership", takes_ownership=True)
    _refuses(conn, "runs_model", runs_model="no")
    _refuses(conn, "does_not_run", runs_model=True)
    _refuses(conn, "translates", translates=1)
    _refuses(conn, "does_not_translate", translates=True)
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
            "place",
            "for_self",
            "covers_connected",
            "improves_with_technology",
            "public_may_replace",
            "stays_in_base",
            "rewrites_speech",
            "opens_unreadable",
            "takes_ownership",
            "runs_model",
            "translates",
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
    assert "for_self" not in created
    assert created["small_ai_model"] is True
    assert created["scope"] == "self"
    assert _rows(conn) == [ROW]


def test_a_node_scope_missing_bits_record_for_the_node() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        for name in (
            "kind",
            "handler",
            "place",
            "for_self",
            "covers_connected",
            "improves_with_technology",
            "public_may_replace",
            "stays_in_base",
            "rewrites_speech",
            "opens_unreadable",
            "takes_ownership",
            "runs_model",
            "translates",
            "between_base_models",
            "dictates_movement",
            "stored",
            "readable",
            "accepted",
        ):
            result.pop(name, None)

    created = _with(conn, dropped, scope="node", small_ai_model=False)
    assert "for_self" not in created
    assert "covers_connected" not in created
    assert created["scope"] == "node"
    assert created["small_ai_model"] is False
    assert _rows(conn) == [NODE_PLAIN]


def test_a_missing_small_model_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("small_ai_model")

    _mutate(conn, dropped)
    assert _tables(conn) == []


def test_a_missing_scope_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("scope")

    _mutate(conn, dropped)
    assert _tables(conn) == []


def test_a_wrong_bool_on_the_result_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def flipped(result: dict[str, object]) -> None:
        result["for_self"] = False

    _mutate(conn, flipped)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_node_scope_with_the_self_bits_is_history_rewrite() -> None:
    conn = _private()

    def self_bit(result: dict[str, object]) -> None:
        result["for_self"] = True

    _mutate(conn, self_bit, scope="node")

    def covered(result: dict[str, object]) -> None:
        result["covers_connected"] = False

    _mutate(conn, covered, scope="node")
    assert _tables(conn) == []


def test_a_bool_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["dictates_movement"] = _Text("no")

    _mutate(conn, named)

    def joined(result: dict[str, object]) -> None:
        result["joins"] = _Text("no")

    _mutate(conn, joined)
    assert _tables(conn) == []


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


def test_a_returned_scope_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["scope"] = _Text("self")

    _mutate(conn, named)

    def other(result: dict[str, object]) -> None:
        result["scope"] = "room"

    _mutate(conn, other)
    assert _tables(conn) == []


def test_a_returned_handler_that_is_not_plugin_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["handler"] = _Text("plugin")

    _mutate(conn, named)

    def placed(result: dict[str, object]) -> None:
        result["place"] = "client"

    _mutate(conn, placed)
    assert _tables(conn) == []


def test_a_kind_that_is_not_translation_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "plugin_surface"

    created = _with(conn, named)
    assert created["kind"] == "plugin_surface"
    assert _tables(conn) == []


def test_a_kind_subclass_of_translation_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("translation")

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
        result["readable"] = _Text("translation-unstored")

    created = _with(conn, named)
    assert created["readable"] == "translation-unstored"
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
        result["stored"] = _Text("translation-unstored")

    created = _with(conn, named)
    assert created["stored"] == "translation-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _mutate(conn, named)

    def fee(result: dict[str, object]) -> None:
        result["fee"] = _Text("translation-secret")

    _mutate(conn, fee)

    def balance(result: dict[str, object]) -> None:
        result["balance"] = True

    _mutate(conn, balance)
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


def test_a_planted_different_small_model_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    planted = PLAIN
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_translation ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        planted,
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [PLAIN]


def test_a_planted_different_scope_bool_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[6] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_translation ({_COLUMNS})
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
        INSERT INTO live_translation ({_COLUMNS})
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
    planted[19] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_translation ({_COLUMNS})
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
        conn.execute("UPDATE live_translation SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_translation")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
