"""A plugin artifact list is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_artifact_list as live  # noqa: E402
import sprawl_plugin_artifact_list as listing  # noqa: E402


class _Text(str):
    pass


def _row(parcel_id: str = "parcel-1") -> tuple[object, ...]:
    return (
        "plugin_artifact_list",
        parcel_id,
        "artifacts.list",
        "datapipes.artifacts.read",
        "session",
        1,
        1,
    )


LINE = _row()
SPACED = _row("parcel 1")
OTHER = _row("parcel-2")

_COLUMNS = """
    kind, parcel_id, action_id, permission_id, scope, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-artifact-list-")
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
    fields: dict[str, object] = {"parcel_id": "parcel-1"}
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_artifact_list(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_artifact_list
            ORDER BY parcel_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except listing.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    parcel_id: str = "parcel-1",
) -> None:
    assert result["kind"] == "plugin_artifact_list"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["listed"] is False
    assert result["reads_document"] is False
    assert result["returns_path"] is False
    assert result["delegable"] is False
    assert result["joins"] is False
    assert result["action_id"] == "artifacts.list"
    assert type(result["action_id"]) is str
    assert result["permission_id"] == "datapipes.artifacts.read"
    assert result["scope"] == "session"
    assert result["parcel_id"] == parcel_id
    assert type(result["parcel_id"]) is str
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "artifact-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "artifact-secret" not in dumped
    assert "listed" not in dumped
    assert "reads_document" not in dumped
    assert "returns_path" not in dumped
    assert "delegable" not in dumped
    assert "joins" not in dumped
    assert "lists" not in dumped
    assert "delegates" not in dumped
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
    original = live.check_plugin_artifact_list

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_artifact_list = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_artifact_list = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_artifact_list

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_artifact_list = wrapped
    try:
        try:
            save(conn)
        except listing.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_artifact_list = original


def test_a_list_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn, parcel_id="  parcel-1  ")
    _reading(created)
    assert "lists" not in created
    assert "delegates" not in created
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_artifact_list"]
    _stays_off(_dump(conn))


def test_the_same_parcel_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        parcel_id="  parcel-1  ",
        reads_document=False,
        returns_path=False,
        lists=False,
        delegates=False,
        joins=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_another_parcel_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(conn, parcel_id="parcel-2")
    _reading(other, parcel_id="parcel-2")
    spaced = _save(conn, parcel_id="  parcel 1  ")
    _reading(spaced, parcel_id="parcel 1")
    assert _rows(conn) == [SPACED, LINE, OTHER]


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "scope_mismatch", parcel_id="", reads_document=True)
    _refuses(conn, "scope_mismatch", parcel_id="   ")
    _refuses(conn, "scope_mismatch", parcel_id=None)
    _refuses(conn, "scope_mismatch", parcel_id=1)
    _refuses(conn, "scope_mismatch", parcel_id=_Text("parcel-1"), reads_document=True)
    _refuses(conn, "reads_document", reads_document="yes", returns_path=True)
    _refuses(conn, "reads_document", reads_document=True, returns_path=True)
    _refuses(conn, "returns_path", returns_path="yes", lists=True)
    _refuses(conn, "returns_path", returns_path=True, lists=True)
    _refuses(conn, "lists", lists="yes", delegates=True)
    _refuses(conn, "does_not_list", lists=True, delegates=True)
    _refuses(conn, "delegates", delegates="yes", joins=True)
    _refuses(conn, "not_delegable", delegates=True, joins=True)
    _refuses(conn, "joins", joins="yes", holds_sol=True)
    _refuses(conn, "does_not_join", joins=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol="yes", writes_balance=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance="yes", routes_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(
        conn,
        "reads_document",
        parcel_id="artifact-secret",
        reads_document=True,
    )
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
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_file_action"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("plugin_artifact_list")))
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


def test_a_bad_parcel_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("parcel_id"))
    _mutate(conn, lambda result: result.__setitem__("parcel_id", ""))
    _mutate(conn, lambda result: result.__setitem__("parcel_id", " parcel-1"))
    _mutate(conn, lambda result: result.__setitem__("parcel_id", _Text("parcel-1")))
    assert _tables(conn) == []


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
    _mutate(conn, lambda result: result.__setitem__("action_id", _Text("artifacts.list")))
    _mutate(conn, lambda result: result.__setitem__("permission_id", "files.external"))
    _mutate(conn, lambda result: result.__setitem__("scope", "owner_files"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("session")))
    assert _tables(conn) == []


def test_a_different_action_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("action_id", "artifacts.other"))
    assert _dump(conn) == before
    assert _rows(conn) == [LINE]


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "listed",
        "reads_document",
        "returns_path",
        "delegable",
        "joins",
        "lists",
        "delegates",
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
                "listed": False,
                "reads_document": False,
                "returns_path": False,
                "delegable": False,
                "joins": False,
                "lists": False,
                "delegates": False,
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
        conn.execute("UPDATE live_plugin_artifact_list SET readable = 0")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_plugin_artifact_list")
    assert _rows(conn) == [LINE]
