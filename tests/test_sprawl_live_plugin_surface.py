"""A plugin surface is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_surface as surface  # noqa: E402
import sprawl_live_plugin_surface as live  # noqa: E402


class _Text(str):
    pass


class _Bit(int):
    pass


MOVEMENT = (
    "plugin_surface",
    "movement",
    "plugin",
    1,
    1,
    1,
    0,
    1,
    1,
)

ADS = (
    "plugin_surface",
    "ads",
    "base",
    0,
    0,
    0,
    1,
    1,
    1,
)

LISTING = (
    "plugin_surface",
    "listing",
    "plugin",
    0,
    0,
    1,
    0,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-surface-")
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
        "name": "movement",
        "improves_with_technology": True,
        "public_may_replace": True,
        "plugin_touches": True,
        "stays_in_base": False,
    }
    fields.update(overrides)
    return fields


def _backend(name: str) -> dict[str, object]:
    return _fields(
        name=name,
        improves_with_technology=False,
        public_may_replace=False,
        plugin_touches=False,
        stays_in_base=True,
    )


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_surface(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT
                kind,
                name,
                place,
                improves_with_technology,
                public_may_replace,
                plugin_touches,
                stays_in_base,
                accepted,
                readable
            FROM live_plugin_surface
            ORDER BY name
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except surface.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _reading(result: dict[str, object]) -> None:
    assert result["kind"] == "plugin_surface"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "surface-secret" not in rendered
    assert "surface-unstored" not in rendered


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_surface

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_surface = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_surface = original
    assert _tables(conn) == []


def test_a_plugin_that_can_improve_is_one_row() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["name"] == "movement"
    assert created["place"] == "plugin"
    assert created["improves_with_technology"] is True
    assert created["public_may_replace"] is True
    assert created["plugin_touches"] is True
    assert created["stays_in_base"] is False
    assert _rows(conn) == [MOVEMENT]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_backend_name_stays_in_the_base() -> None:
    conn = _private()
    for name in ("ads", "listings", "markets", "contracts", "identity", "logins"):
        created = live.store_plugin_surface(conn, **_backend(name))
        _reading(created)
        assert created["name"] == name
        assert created["place"] == "base"
        assert created["improves_with_technology"] is False
        assert created["public_may_replace"] is False
        assert created["plugin_touches"] is False
        assert created["stays_in_base"] is True
    assert [row[1] for row in _rows(conn)] == [
        "ads",
        "contracts",
        "identity",
        "listings",
        "logins",
        "markets",
    ]
    assert all(row[2] == "base" and row[3:7] == (0, 0, 0, 1) for row in _rows(conn))


def test_a_near_name_is_a_plugin() -> None:
    conn = _private()
    created = _store(
        conn,
        name="listing",
        improves_with_technology=False,
        public_may_replace=False,
    )
    _reading(created)
    assert created["place"] == "plugin"
    assert created["stays_in_base"] is False
    assert _rows(conn) == [LISTING]


def test_a_later_flip_of_improves_is_history_rewrite() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    _refuses(
        conn,
        "history_rewrite",
        improves_with_technology=False,
        public_may_replace=False,
    )
    assert _dump(conn) == before
    assert _rows(conn) == [MOVEMENT]


def _refuse_fields(conn: sqlite3.Connection, code: str, fields: dict[str, object]) -> None:
    try:
        live.store_plugin_surface(conn, **fields)
    except surface.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuses(conn, "name_missing", name="")
    _refuses(conn, "name_missing", name=_Text("movement"))
    _refuses(conn, "name_missing", name=None)
    _refuses(conn, "improves_with_technology", improves_with_technology=_Text("yes"))
    improves = _backend("ads")
    improves["improves_with_technology"] = True
    _refuse_fields(conn, "backend_stays", improves)
    replace = _backend("ads")
    replace["public_may_replace"] = True
    _refuse_fields(conn, "backend_stays", replace)
    touches = _backend("ads")
    touches["plugin_touches"] = True
    _refuse_fields(conn, "backend_not_a_plugin", touches)
    stays = _backend("ads")
    stays["stays_in_base"] = False
    _refuse_fields(conn, "backend_stays", stays)
    _refuses(conn, "plugin_touches", plugin_touches=False)
    _refuses(conn, "not_base", stays_in_base=True)
    _refuses(conn, "public_replaces", public_may_replace=False)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "does_not_join", joins="no")
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_surface_writes_nothing() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "plugin_code_share"
        return result

    live.check_plugin_surface = other
    try:
        created = _store(conn)
    finally:
        live.check_plugin_surface = original
    assert created["kind"] == "plugin_code_share"
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_surface_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("plugin_surface")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _Text("plugin_code_share")
        return result

    live.check_plugin_surface = other
    try:
        created = _store(conn)
    finally:
        live.check_plugin_surface = original
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("kind", None)
        return result

    live.check_plugin_surface = unnamed
    try:
        created = _store(conn)
    finally:
        live.check_plugin_surface = original
    assert "kind" not in created
    assert _rows(conn) == [MOVEMENT]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = _Bit(0)
        return result

    live.check_plugin_surface = marked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_surface = original
    assert type(created["stored"]) is not bool
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, named)


def test_a_readable_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, named)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = _Bit(1)
        return result

    live.check_plugin_surface = marked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_surface = original
    assert type(created["readable"]) is not bool
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_plugin_surface = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_surface = original
    assert "readable" not in created
    assert _rows(conn) == [MOVEMENT]


def test_a_returned_name_that_is_empty_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["name"] = ""

    _swap(conn, named)


def test_a_returned_name_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["name"] = _Text("movement")

    _swap(conn, named)


def test_a_missing_place_on_a_backend_name_records_base() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("place", None)
        return result

    live.check_plugin_surface = unmarked
    try:
        created = live.store_plugin_surface(conn, **_backend("ads"))
    finally:
        live.check_plugin_surface = original
    assert "place" not in created
    assert _rows(conn) == [ADS]


def test_a_missing_place_on_a_plugin_records_plugin() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("place", None)
        return result

    live.check_plugin_surface = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_surface = original
    assert "place" not in created
    assert _rows(conn) == [MOVEMENT]


def test_a_place_that_is_not_that_word_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["place"] = "base"

    _swap(conn, named)


def test_a_place_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["place"] = _Text("plugin")

    _swap(conn, named)


def test_a_missing_backend_bool_records_the_required_value() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("improves_with_technology", None)
        result.pop("stays_in_base", None)
        return result

    live.check_plugin_surface = unmarked
    try:
        created = live.store_plugin_surface(conn, **_backend("ads"))
    finally:
        live.check_plugin_surface = original
    assert "improves_with_technology" not in created
    assert "stays_in_base" not in created
    assert _rows(conn) == [ADS]


def test_a_backend_bool_that_is_not_required_is_history_rewrite() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["plugin_touches"] = True
        return result

    live.check_plugin_surface = wrapped
    try:
        _refuse_fields(conn, "history_rewrite", _backend("ads"))
    finally:
        live.check_plugin_surface = original
    assert _tables(conn) == []


def test_a_missing_plugin_touch_records_true() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("plugin_touches", None)
        result.pop("stays_in_base", None)
        return result

    live.check_plugin_surface = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_surface = original
    assert "plugin_touches" not in created
    assert _rows(conn) == [MOVEMENT]


def test_a_missing_improves_on_a_plugin_records_the_other_bit() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("improves_with_technology", None)
        return result

    live.check_plugin_surface = unmarked
    try:
        created = _store(
            conn,
            name="listing",
            improves_with_technology=False,
            public_may_replace=False,
        )
    finally:
        live.check_plugin_surface = original
    assert "improves_with_technology" not in created
    assert _rows(conn) == [LISTING]


def test_a_plugin_pair_that_is_missing_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("improves_with_technology", None)
        result.pop("public_may_replace", None)

    _swap(conn, named)


def test_a_plugin_pair_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["public_may_replace"] = False

    _swap(conn, named)


def test_a_false_closed_flag_still_records_the_row() -> None:
    original = live.check_plugin_surface
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_plugin_surface = marked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_surface = original
    assert created["balance"] is False
    assert created["fee"] is False
    assert _rows(conn) == [MOVEMENT]
    dumped = _dump(conn)
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "stored" not in dumped
    assert "holds_sol" not in dumped


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, named)


def test_a_closed_flag_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("surface-secret")

    _swap(conn, named)


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_surface (
            kind,
            name,
            place,
            improves_with_technology,
            public_may_replace,
            plugin_touches,
            stays_in_base,
            accepted,
            readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        MOVEMENT,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(MOVEMENT)
    planted[7] = 0
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_surface (
            kind,
            name,
            place,
            improves_with_technology,
            public_may_replace,
            plugin_touches,
            stays_in_base,
            accepted,
            readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_surface SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_surface")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert "surface-secret" not in before
    assert "private_key" not in before
