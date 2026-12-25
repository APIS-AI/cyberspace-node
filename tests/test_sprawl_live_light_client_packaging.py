"""A light-client packaging reading is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_light_client_packaging as packaging  # noqa: E402
import sprawl_live_light_client_packaging as live  # noqa: E402


class _Text(str):
    pass


class _Bit(int):
    pass


COLUMNS = [
    "kind",
    "plugin_id",
    "surface",
    "runtime",
    "artifact",
    "pipe",
    "inside_bubblewrap",
    "bwrap_missing",
    "namespace_failed",
    "network_access",
    "host_action",
    "mounts_only_data_dir",
    "dependency_id",
    "for_presence_and_order",
    "catalog",
    "is_host_catalog",
    "publishes_schema",
    "accepted",
    "readable",
]

PYTHON = (
    "light_client_packaging",
    "plugin-pack",
    "runtime",
    "python",
    "",
    "",
    0,
    0,
    0,
    "",
    "",
    0,
    "",
    0,
    "",
    0,
    0,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-light-client-packaging-")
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
        "plugin_id": "plugin-pack",
        "surface": "runtime",
        "runtime": "python",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_light_client_packaging(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT
                kind, plugin_id, surface, runtime, artifact, pipe,
                inside_bubblewrap, bwrap_missing, namespace_failed,
                network_access, host_action, mounts_only_data_dir,
                dependency_id, for_presence_and_order, catalog,
                is_host_catalog, publishes_schema, accepted, readable
            FROM live_light_client_packaging
            ORDER BY
                plugin_id, surface, runtime, artifact, pipe,
                inside_bubblewrap, bwrap_missing, namespace_failed,
                network_access, host_action, dependency_id, catalog
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except packaging.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _reading(result: dict[str, object]) -> None:
    assert result["kind"] == "light_client_packaging"
    assert result["readable"] is True
    assert result["stored"] is False
    assert type(result["kind"]) is str
    assert type(result["plugin_id"]) is str
    assert type(result["surface"]) is str
    assert "accepted" not in result
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["starts_process"] is False
    rendered = repr(result)
    assert "pack-secret" not in rendered
    assert "pack-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "pack-secret" not in dumped
    assert "pack-unstored" not in dumped
    assert "stored" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "starts_process" not in dumped
    assert "names_interpreter" not in dumped
    assert "lamport" not in dumped
    assert "private_key" not in dumped


def test_a_runtime_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["runtime"] == "python"
    assert created["artifact"] is None
    assert _rows(conn) == [PYTHON]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_light_client_packaging)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_light_client_packaging"]


def test_six_surfaces_are_different_rows() -> None:
    conn = _private()
    created = _store(conn)
    elf = _store(conn, runtime="executable", artifact="elf")
    pipe = _store(
        conn,
        surface="process",
        runtime="python",
        pipe="subprocess_json_pipe",
        inside_bubblewrap=True,
        network_access="none",
    )
    quiet = _store(
        conn,
        surface="process",
        runtime="manifest_only",
        network_access="none",
    )
    blocked = _store(
        conn,
        surface="process",
        runtime="python",
        bwrap_missing=True,
        network_access="none",
    )
    reach = _store(
        conn,
        surface="reach",
        host_action="network.fetch",
        mounts_only_data_dir=True,
    )
    dependency = _store(
        conn,
        surface="dependency",
        dependency_id="plugin-other",
        for_presence_and_order=True,
    )
    catalog = _store(conn, surface="catalog", catalog="object_control_surface")
    schema = _store(conn, surface="schema", publishes_schema=True)
    _reading(created)
    assert elf["artifact"] == "elf"
    assert pipe["pipe"] == "subprocess_json_pipe"
    assert pipe["inside_bubblewrap"] is True
    assert quiet["pipe"] is None
    assert quiet["runtime"] == "manifest_only"
    assert blocked["bwrap_missing"] is True
    assert blocked["inside_bubblewrap"] is False
    assert reach["host_action"] == "network.fetch"
    assert reach["mounts_only_data_dir"] is True
    assert reach["runtime"] is None
    assert dependency["dependency_id"] == "plugin-other"
    assert dependency["for_presence_and_order"] is True
    assert catalog["catalog"] == "object_control_surface"
    assert catalog["is_host_catalog"] is False
    assert schema["publishes_schema"] is True
    assert len(_rows(conn)) == 9
    before = _dump(conn)
    changes = conn.total_changes
    _store(conn)
    _store(conn, surface="schema", publishes_schema=True)
    _store(
        conn,
        surface="reach",
        host_action="files.read",
        mounts_only_data_dir=True,
    )
    assert conn.total_changes == changes + 1
    assert _dump(conn) != before
    assert len(_rows(conn)) == 10


def test_a_none_from_the_check_is_an_empty_string() -> None:
    conn = _private()
    _store(conn, surface="schema", publishes_schema=True)
    row = _rows(conn)[0]
    assert row[3] == ""
    assert row[4] == ""
    assert row[5] == ""
    assert row[9] == ""
    assert row[10] == ""
    assert row[12] == ""
    assert row[14] == ""
    assert "None" not in _dump(conn)


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-pack"))
    _refuses(conn, "plugin_id_missing", plugin_id=None)
    _refuses(conn, "bad_surface", surface="socket")
    _refuses(conn, "bad_surface", surface=_Text("runtime"))
    _refuses(conn, "bad_surface", surface="")
    _refuses(conn, "not_one_elf", runtime="executable", artifact="script")
    _refuses(conn, "not_one_elf", runtime="executable", artifact="link")
    _refuses(conn, "python_names_no_elf", artifact="elf")
    _refuses(conn, "names_interpreter", names_interpreter=True)
    _refuses(conn, "not_a_socket", reaches_by_socket=True)
    _refuses(conn, "unsandboxed", falls_back_unsandboxed=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "does_not_start", starts_process=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "does_not_freeze", freezes_wider_rules=True)
    _refuses(conn, "does_not_grant", grants_action=True)
    _refuses(conn, "copies_grants", copies_grants=True)
    _refuses(
        conn,
        "bad_action",
        surface="reach",
        host_action="socket",
        mounts_only_data_dir=True,
    )
    _refuses(
        conn,
        "data_dir",
        surface="reach",
        host_action="files.list",
        mounts_only_data_dir=False,
    )
    _refuses(conn, "dependency_missing", surface="dependency", dependency_id="")
    _refuses(
        conn,
        "not_itself",
        surface="dependency",
        dependency_id="plugin-pack",
        for_presence_and_order=True,
    )
    _refuses(conn, "bad_catalog", surface="catalog", catalog="host")
    _refuses(conn, "not_the_schema", surface="schema", publishes_schema=False)
    _refuses(
        conn,
        "network_none",
        surface="process",
        runtime="python",
        pipe="subprocess_json_pipe",
        inside_bubblewrap=True,
        network_access="open",
    )
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_light_client_packaging

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_light_client_packaging = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_light_client_packaging = original
    assert _tables(conn) == []


def test_a_kind_that_is_not_packaging_writes_nothing() -> None:
    original = live.check_light_client_packaging
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "plugin_code_share"
        return result

    live.check_light_client_packaging = other
    try:
        created = _store(conn)
    finally:
        live.check_light_client_packaging = original
    assert created["kind"] == "plugin_code_share"
    assert _tables(conn) == []


def test_a_kind_subclass_of_packaging_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("light_client_packaging")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_light_client_packaging
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _Text("plugin_code_share")
        return result

    live.check_light_client_packaging = other
    try:
        created = _store(conn)
    finally:
        live.check_light_client_packaging = original
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    original = live.check_light_client_packaging
    conn = _private()

    def unnamed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("kind", None)
        return result

    live.check_light_client_packaging = unnamed
    try:
        created = _store(conn)
    finally:
        live.check_light_client_packaging = original
    assert "kind" not in created
    assert _rows(conn) == [PYTHON]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_light_client_packaging
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "light_client_packaging"
        return result

    live.check_light_client_packaging = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_light_client_packaging = original
    assert created["kind"] == "light_client_packaging"
    assert type(created["kind"]) is str
    assert again["runtime"] == "python"
    assert _rows(conn) == [PYTHON]


def test_stored_and_readable_follow_the_share_row() -> None:
    conn = _private()
    created = _store(conn)
    assert created["stored"] is False
    assert created["readable"] is True
    assert "stored" not in _dump(conn)
    original = live.check_light_client_packaging

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_light_client_packaging = marked
    other = _private()
    try:
        seen = _store(other)
    finally:
        live.check_light_client_packaging = original
    assert seen["stored"] is False
    assert _rows(other) == [PYTHON]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def stored(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, stored)


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_light_client_packaging
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_light_client_packaging = noisy
    try:
        created = _store(conn)
    finally:
        live.check_light_client_packaging = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_readable_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def unreadable(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, unreadable)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_light_client_packaging
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_light_client_packaging = noisy
    try:
        created = _store(conn)
    finally:
        live.check_light_client_packaging = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_light_client_packaging
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_light_client_packaging = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_light_client_packaging = original
    assert "readable" not in created
    assert _rows(conn) == [PYTHON]


def test_a_returned_plugin_id_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_id"] = _Text("plugin-pack")

    _swap(conn, named)


def test_a_returned_surface_outside_the_six_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["surface"] = "socket"

    _swap(conn, named)


def test_a_returned_runtime_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["runtime"] = _Text("python")

    _swap(conn, named)


def test_a_missing_key_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("inside_bubblewrap")

    _swap(conn, named)


def test_a_key_bool_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["bwrap_missing"] = _Bit(0)

    _swap(conn, named)


def test_a_missing_mounts_bit_on_reach_still_records_true() -> None:
    original = live.check_light_client_packaging
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("mounts_only_data_dir", None)
        return result

    live.check_light_client_packaging = unmarked
    try:
        created = _store(
            conn,
            surface="reach",
            host_action="files.write",
            mounts_only_data_dir=True,
        )
    finally:
        live.check_light_client_packaging = original
    assert "mounts_only_data_dir" not in created
    assert _rows(conn)[0][11] == 1


def test_a_mounts_bit_that_is_false_on_reach_is_history_rewrite() -> None:
    conn = _private()
    _store(
        conn,
        surface="reach",
        host_action="files.write",
        mounts_only_data_dir=True,
    )
    before = _dump(conn)
    original = live.check_light_client_packaging

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["mounts_only_data_dir"] = False
        return result

    live.check_light_client_packaging = unmarked
    try:
        _refuses(
            conn,
            "history_rewrite",
            surface="reach",
            host_action="files.write",
            mounts_only_data_dir=True,
        )
    finally:
        live.check_light_client_packaging = original
    assert _dump(conn) == before


def test_a_false_closed_flag_still_records_the_row() -> None:
    original = live.check_light_client_packaging
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_light_client_packaging = marked
    try:
        created = _store(conn)
    finally:
        live.check_light_client_packaging = original
    assert created["balance"] is False
    assert created["fee"] is False
    assert _rows(conn) == [PYTHON]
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
        result["fee"] = _Text("pack-secret")

    _swap(conn, named)


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_light_client_packaging (
            kind, plugin_id, surface, runtime, artifact, pipe,
            inside_bubblewrap, bwrap_missing, namespace_failed,
            network_access, host_action, mounts_only_data_dir,
            dependency_id, for_presence_and_order, catalog,
            is_host_catalog, publishes_schema, accepted, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        PYTHON,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(PYTHON)
    planted[17] = 0
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_light_client_packaging (
            kind, plugin_id, surface, runtime, artifact, pipe,
            inside_bubblewrap, bwrap_missing, namespace_failed,
            network_access, host_action, mounts_only_data_dir,
            dependency_id, for_presence_and_order, catalog,
            is_host_catalog, publishes_schema, accepted, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
        conn.execute("UPDATE live_light_client_packaging SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_light_client_packaging")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_an_unknown_flag_is_type_error() -> None:
    conn = _private()
    try:
        live.store_light_client_packaging(  # type: ignore[call-arg]
            conn,
            **_fields(body="pack-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []
