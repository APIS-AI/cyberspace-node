"""A plugin succession is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_succession as succession  # noqa: E402
import sprawl_live_plugin_succession as live  # noqa: E402


class _Text(str):
    pass


class _Bit(int):
    pass


NONE = (
    "plugin_succession",
    "movement",
    "plugin-move",
    "none",
    "",
    "",
    "",
    0,
    0,
    0,
    0,
    1,
    1,
    "plugin",
    1,
    1,
)

UPGRADE = (
    "plugin_succession",
    "movement",
    "plugin-move",
    "upgrade",
    "plugin-move",
    "1",
    "2",
    1,
    1,
    1,
    1,
    1,
    1,
    "plugin",
    1,
    1,
)

REPLACE = (
    "plugin_succession",
    "movement",
    "plugin-move",
    "replace",
    "plugin-next",
    "",
    "",
    1,
    1,
    1,
    1,
    0,
    1,
    "plugin",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-succession-")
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
        "surface": "movement",
        "plugin_id": "plugin-move",
        "change": "none",
        "improves_with_technology": False,
        "by_public": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_succession(conn, **_fields(**overrides))


def _upgrade(**overrides: object) -> dict[str, object]:
    fields = _fields(
        change="upgrade",
        improves_with_technology=True,
        by_public=True,
        version="1",
        next_version="2",
    )
    fields.update(overrides)
    return fields


def _replace(**overrides: object) -> dict[str, object]:
    fields = _fields(
        change="replace",
        improves_with_technology=True,
        by_public=True,
        next_plugin_id="plugin-next",
    )
    fields.update(overrides)
    return fields


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT
                kind, surface, plugin_id, change, next_plugin_id,
                version, next_version, improves_with_technology,
                by_public, public_may_upgrade, public_may_replace,
                id_kept, old_store_kept, place, accepted, readable
            FROM live_plugin_succession
            ORDER BY
                surface, plugin_id, change, next_plugin_id,
                version, next_version
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except succession.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _reading(result: dict[str, object]) -> None:
    assert result["kind"] == "plugin_succession"
    assert result["readable"] is True
    assert result["stored"] is False
    assert type(result["kind"]) is str
    assert type(result["surface"]) is str
    assert type(result["plugin_id"]) is str
    assert type(result["change"]) is str
    assert "accepted" not in result
    assert result["place"] == "plugin"
    assert result["old_store_kept"] is True
    assert result["copies_private_store"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "succession-secret" not in rendered
    assert "succession-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "succession-secret" not in dumped
    assert "succession-unstored" not in dumped
    assert "stored" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "copies_private_store" not in dumped
    assert "joins" not in dumped
    assert "installs" not in dumped


def test_a_none_reading_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["change"] == "none"
    assert created["next_plugin_id"] is None
    assert created["version"] is None
    assert created["next_version"] is None
    assert created["improves_with_technology"] is False
    assert created["by_public"] is False
    assert created["id_kept"] is True
    assert _rows(conn) == [NONE]
    assert _tables(conn) == ["live_plugin_succession"]
    _stays_off(_dump(conn))


def test_the_same_six_do_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_none_upgrade_and_replace_are_different_rows() -> None:
    conn = _private()
    stayed = _store(conn)
    upgraded = live.store_plugin_succession(conn, **_upgrade())
    replaced = live.store_plugin_succession(conn, **_replace())
    assert stayed["change"] == "none"
    assert upgraded["next_plugin_id"] == "plugin-move"
    assert upgraded["version"] == "1"
    assert upgraded["next_version"] == "2"
    assert upgraded["id_kept"] is True
    assert replaced["next_plugin_id"] == "plugin-next"
    assert replaced["next_version"] is None
    assert replaced["version"] is None
    assert replaced["id_kept"] is False
    later = live.store_plugin_succession(conn, **_upgrade(version="2", next_version="3"))
    assert later["version"] == "2"
    other = live.store_plugin_succession(
        conn,
        **_replace(next_plugin_id="plugin-other"),
    )
    assert other["next_plugin_id"] == "plugin-other"
    recorded = live.store_plugin_succession(conn, **_replace(version="1"))
    assert recorded["version"] == "1"
    assert recorded["next_version"] is None
    near = _store(conn, surface="listing")
    assert near["surface"] == "listing"
    assert near["place"] == "plugin"
    can = _store(
        conn,
        surface="chat",
        plugin_id="plugin-chat",
        improves_with_technology=True,
    )
    assert can["improves_with_technology"] is True
    assert can["public_may_upgrade"] is True
    assert can["public_may_replace"] is True
    assert can["by_public"] is False
    assert _rows(conn) == [
        (
            "plugin_succession",
            "chat",
            "plugin-chat",
            "none",
            "",
            "",
            "",
            1,
            0,
            1,
            1,
            1,
            1,
            "plugin",
            1,
            1,
        ),
        (
            "plugin_succession",
            "listing",
            "plugin-move",
            "none",
            "",
            "",
            "",
            0,
            0,
            0,
            0,
            1,
            1,
            "plugin",
            1,
            1,
        ),
        NONE,
        REPLACE,
        (
            "plugin_succession",
            "movement",
            "plugin-move",
            "replace",
            "plugin-next",
            "1",
            "",
            1,
            1,
            1,
            1,
            0,
            1,
            "plugin",
            1,
            1,
        ),
        (
            "plugin_succession",
            "movement",
            "plugin-move",
            "replace",
            "plugin-other",
            "",
            "",
            1,
            1,
            1,
            1,
            0,
            1,
            "plugin",
            1,
            1,
        ),
        UPGRADE,
        (
            "plugin_succession",
            "movement",
            "plugin-move",
            "upgrade",
            "plugin-move",
            "2",
            "3",
            1,
            1,
            1,
            1,
            1,
            1,
            "plugin",
            1,
            1,
        ),
    ]


def test_a_different_improves_on_the_same_none_is_history_rewrite() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    _refuses(conn, "history_rewrite", improves_with_technology=True)
    assert _dump(conn) == before
    assert _rows(conn) == [NONE]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuses(conn, "name_missing", surface="")
    _refuses(conn, "name_missing", surface=_Text("movement"))
    _refuses(conn, "name_missing", surface=None)
    _refuses(conn, "id_missing", plugin_id="")
    _refuses(conn, "id_missing", plugin_id=_Text("plugin-move"))
    _refuses(conn, "backend_stays", surface="ads")
    _refuses(conn, "backend_stays", surface="logins")
    _refuses(conn, "bad_change", change="sideways")
    _refuses(conn, "bad_change", change=_Text("none"))
    _refuses(conn, "bad_change", change=None)
    _refuses(conn, "improves_with_technology", improves_with_technology=_Bit(0))
    _refuses(conn, "by_public", by_public=_Bit(0))
    _refuses(conn, "store_stays", copies_private_store=True)
    _refuses(conn, "backend_not_a_plugin", touches_backend=True)
    _refuses(conn, "not_base", becomes_base=True)
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", next_plugin_id="")
    _refuses(conn, "id_missing", next_plugin_id=_Text("plugin-next"))
    _refuses(conn, "version_missing", version="")
    _refuses(conn, "version_missing", next_version=_Text("2"))
    _refuses(conn, "no_change", by_public=True)
    _refuses(conn, "no_change", next_plugin_id="plugin-next")
    _refuses(conn, "no_change", version="1")
    _refuses(conn, "no_change", next_version="2")
    _refuses(
        conn,
        "does_not_improve",
        change="upgrade",
        by_public=True,
        version="1",
        next_version="2",
    )
    _refuses(
        conn,
        "public_does_it",
        change="upgrade",
        improves_with_technology=True,
        version="1",
        next_version="2",
    )
    _refuses(
        conn,
        "second_plugin",
        **_upgrade(next_plugin_id="plugin-next"),
    )
    _refuses(conn, "version_changes", **_upgrade(next_version="1"))
    _refuses(conn, "version_changes", **_upgrade(version=None))
    _refuses(conn, "another_plugin", **_replace(next_plugin_id=None))
    _refuses(conn, "another_plugin", **_replace(next_plugin_id="plugin-move"))
    _refuses(conn, "id_is_the_change", **_replace(next_version="2"))
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate, **overrides: object) -> None:
    original = live.check_plugin_succession

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_succession = wrapped
    try:
        _refuses(conn, "history_rewrite", **overrides)
    finally:
        live.check_plugin_succession = original
    assert _tables(conn) == []


def test_a_kind_that_is_not_succession_writes_nothing() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "plugin_surface"
        return result

    live.check_plugin_succession = other
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert created["kind"] == "plugin_surface"
    assert _tables(conn) == []


def test_a_kind_subclass_of_succession_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("plugin_succession")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _Text("plugin_surface")
        return result

    live.check_plugin_succession = other
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("kind", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert "kind" not in created
    assert _rows(conn) == [NONE]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "plugin_succession"
        return result

    live.check_plugin_succession = named
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert created["kind"] == "plugin_succession"
    assert _rows(conn) == [NONE]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, named)


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = _Bit(0)
        return result

    live.check_plugin_succession = named
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert type(created["stored"]) is not bool
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert "stored" not in created
    assert _rows(conn) == [NONE]


def test_a_readable_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, named)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = _Text("plugin_succession")
        return result

    live.check_plugin_succession = named
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert type(created["readable"]) is not bool
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert "readable" not in created
    assert _rows(conn) == [NONE]


def test_a_returned_surface_that_is_empty_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["surface"] = ""

    _swap(conn, named)


def test_a_returned_plugin_id_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_id"] = _Text("plugin-move")

    _swap(conn, named)


def test_a_returned_change_outside_the_three_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["change"] = "sideways"

    _swap(conn, named)


def test_a_string_on_a_none_reading_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["version"] = "1"

    _swap(conn, named)


def test_a_missing_upgrade_successor_records_the_plugin_id() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("next_plugin_id", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = live.store_plugin_succession(conn, **_upgrade())
    finally:
        live.check_plugin_succession = original
    assert "next_plugin_id" not in created
    assert _rows(conn) == [UPGRADE]


def test_a_different_upgrade_successor_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["next_plugin_id"] = "plugin-next"

    _swap(conn, named, **_upgrade())


def test_a_missing_upgrade_version_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("version", None)

    _swap(conn, named, **_upgrade())


def test_equal_upgrade_versions_are_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["next_version"] = result["version"]

    _swap(conn, named, **_upgrade())


def test_a_missing_replacement_id_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("next_plugin_id", None)

    _swap(conn, named, **_replace())


def test_a_replacement_id_equal_to_the_plugin_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["next_plugin_id"] = result["plugin_id"]

    _swap(conn, named, **_replace())


def test_a_string_next_version_on_a_replacement_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["next_version"] = "9"

    _swap(conn, named, **_replace())


def test_a_missing_replacement_version_records_empty() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("version", None)
        result.pop("next_version", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = live.store_plugin_succession(conn, **_replace(version="1"))
    finally:
        live.check_plugin_succession = original
    assert "version" not in created
    assert "next_version" not in created
    assert _rows(conn) == [REPLACE]


def test_a_missing_improves_on_none_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("improves_with_technology", None)

    _swap(conn, named)


def test_a_missing_improves_on_an_upgrade_records_true() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("improves_with_technology", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = live.store_plugin_succession(conn, **_upgrade())
    finally:
        live.check_plugin_succession = original
    assert "improves_with_technology" not in created
    assert _rows(conn) == [UPGRADE]


def test_false_improves_on_an_upgrade_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["improves_with_technology"] = False

    _swap(conn, named, **_upgrade())


def test_by_public_true_on_none_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["by_public"] = True

    _swap(conn, named)


def test_a_missing_by_public_on_an_upgrade_records_true() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("by_public", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = live.store_plugin_succession(conn, **_upgrade())
    finally:
        live.check_plugin_succession = original
    assert "by_public" not in created
    assert _rows(conn) == [UPGRADE]


def test_a_public_may_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["public_may_upgrade"] = True

    _swap(conn, named)


def test_a_missing_public_may_bit_records_as_improves() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("public_may_upgrade", None)
        result.pop("public_may_replace", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = _store(conn, improves_with_technology=True)
    finally:
        live.check_plugin_succession = original
    assert "public_may_upgrade" not in created
    assert _rows(conn) == [
        (
            "plugin_succession",
            "movement",
            "plugin-move",
            "none",
            "",
            "",
            "",
            1,
            0,
            1,
            1,
            1,
            1,
            "plugin",
            1,
            1,
        )
    ]


def test_id_kept_false_on_an_upgrade_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["id_kept"] = False

    _swap(conn, named, **_upgrade())


def test_a_missing_id_kept_on_a_replacement_records_false() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("id_kept", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = live.store_plugin_succession(conn, **_replace())
    finally:
        live.check_plugin_succession = original
    assert "id_kept" not in created
    assert _rows(conn) == [REPLACE]


def test_old_store_kept_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["old_store_kept"] = False

    _swap(conn, named)


def test_a_place_that_is_not_plugin_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["place"] = "base"

    _swap(conn, named)


def test_a_place_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["place"] = _Text("plugin")

    _swap(conn, named)


def test_a_missing_place_records_plugin() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("place", None)
        return result

    live.check_plugin_succession = unnamed
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert "place" not in created
    assert _rows(conn) == [NONE]


def test_a_false_closed_flag_still_records_the_row() -> None:
    original = live.check_plugin_succession
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_plugin_succession = marked
    try:
        created = _store(conn)
    finally:
        live.check_plugin_succession = original
    assert created["balance"] is False
    assert created["fee"] is False
    assert _rows(conn) == [NONE]
    dumped = _dump(conn)
    assert "balance" not in dumped
    assert "fee" not in dumped


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, named)


def test_a_closed_flag_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("succession-secret")

    _swap(conn, named)


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_succession (
            kind, surface, plugin_id, change, next_plugin_id,
            version, next_version, improves_with_technology,
            by_public, public_may_upgrade, public_may_replace,
            id_kept, old_store_kept, place, accepted, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        NONE,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(NONE)
    planted[14] = 0
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_succession (
            kind, surface, plugin_id, change, next_plugin_id,
            version, next_version, improves_with_technology,
            by_public, public_may_upgrade, public_may_replace,
            id_kept, old_store_kept, place, accepted, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
        conn.execute("UPDATE live_plugin_succession SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_succession")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
