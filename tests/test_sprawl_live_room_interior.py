"""A room interior is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_room_interior as live  # noqa: E402
import sprawl_parcel_geometry as geometry  # noqa: E402


class _Text(str):
    pass


PARCEL = "parcel-1"
OTHER = "parcel-2"


def _row(
    *,
    room_id: str = "room-1",
    parcel_id: str = PARCEL,
    canonical: str = "occupied_cell",
    parcel_face_is_shell: int = 0,
) -> tuple[object, ...]:
    return (
        "room_interior",
        room_id,
        parcel_id,
        canonical,
        parcel_face_is_shell,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, room_id, parcel_id, canonical, parcel_face_is_shell, accepted,
    readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "room_id": "room-1",
        "cells": [[0, 0, 0], [1, 0, 0]],
        "parcels": [{"parcel_id": PARCEL, "cells": [[0, 0, 0], [1, 0, 0]]}],
    }
    fields.update(overrides)
    return live.store_room_interior(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_room_interior'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_room_interior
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
    original = live.check_room_interior

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_room_interior = wrapped
    try:
        with pytest.raises(geometry.ParcelGeometryError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_room_interior = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_room_interior

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_room_interior = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_room_interior = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_room_interior)")
    ]


def test_a_room_keeps_the_interior_readable() -> None:
    conn = _private()
    created = _save(conn)
    assert created["room_id"] == "room-1"
    assert created["parcel_id"] == PARCEL
    assert created["parcel_face_is_shell"] is False
    assert created["canonical"] == "occupied_cell"
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert created["stored"] is False
    assert "kind" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "room_id",
        "parcel_id",
        "canonical",
        "parcel_face_is_shell",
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
        "cells",
        "parcels",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_room_interior"]
    source = inspect.getsource(live)
    assert "check_parcel_face(" not in source
    assert "store_parcel_face(" not in source
    assert "check_parcel_seed(" not in source
    assert "check_parcel_growth(" not in source
    assert "check_parcel_membership(" not in source
    assert "import sprawl_live_parcels" not in source
    assert "import sprawl_live_parcel_face" not in source
    assert "ObservationError" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_room_or_parcel_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, room_id="room-2")
    _save(
        conn,
        room_id="room-3",
        cells=[[2, 0, 0]],
        parcels=[{"parcel_id": OTHER, "cells": [[2, 0, 0]]}],
    )
    assert _rows(conn) == sorted(
        [
            ON,
            _row(room_id="room-2"),
            _row(room_id="room-3", parcel_id=OTHER),
        ]
    )


def test_a_whitespace_room_id_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, room_id=" ")
    assert created["room_id"] == " "
    assert created["parcel_id"] == PARCEL
    assert created["canonical"] == "occupied_cell"
    assert created["parcel_face_is_shell"] is False
    assert _rows(conn) == [_row(room_id=" ")]


def test_a_whitespace_parcel_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["parcel_id"] = " "

    created = _with(conn, named)
    assert created["parcel_id"] == " "
    assert _rows(conn) == sorted([ON, _row(parcel_id=" ")])


def test_a_plain_string_parcel_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["parcel_id"] = "other"

    created = _with(conn, named)
    assert created["parcel_id"] == "other"
    assert created["room_id"] == "room-1"
    assert _rows(conn) == sorted([ON, _row(parcel_id="other")])


def test_refusals_do_not_write() -> None:
    cases = (
        ({"room_id": ""}, "id_missing"),
        ({"room_id": None}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": _Text("room-secret")}, "id_missing"),
        ({"cells": []}, "empty_room"),
        ({"cells": [[0, 0, 1]]}, "outside_parcel"),
        (
            {
                "cells": [[0, 0, 0], [1, 0, 0]],
                "parcels": [
                    {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
                    {"parcel_id": OTHER, "cells": [[1, 0, 0]]},
                ],
            },
            "spans_parcels",
        ),
        (
            {
                "cells": [[0, 0, 0]],
                "parcels": [
                    {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
                    {"parcel_id": OTHER, "cells": [[0, 0, 0]]},
                ],
            },
            "ambiguous",
        ),
        ({"holds_sol": True}, "holds_sol"),
        ({"holds_sol": 1}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"writes_balance": 1}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"routes_sol": 1}, "routes_sol"),
        ({"cells": None}, "bad_cell"),
        ({"cells": "cell"}, "bad_cell"),
        ({"cells": [[0, 0, 0], [0, 0, 0]]}, "bad_cell"),
        ({"parcels": None}, "bad_cell"),
        ({"parcels": [{"cells": [[0, 0, 0], [1, 0, 0]]}]}, "id_missing"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(geometry.ParcelGeometryError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "room-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(geometry.ParcelGeometryError) as caught:
        live.store_room_interior(
            None,
            room_id="room-1",
            cells=[[0, 0, 0]],
            parcels=[{"parcel_id": PARCEL, "cells": [[0, 0, 0]]}],
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("kind", None)

    created = _with(conn, named)
    assert "kind" not in created
    assert _rows(conn) == [ON]


def test_a_missing_canonical_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["canonical"]

    created = _with(conn, named)
    assert "canonical" not in created
    assert _rows(conn) == [ON]


def test_a_missing_shell_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["parcel_face_is_shell"]

    created = _with(conn, named)
    assert "parcel_face_is_shell" not in created
    assert _rows(conn) == [ON]
    assert "parcel_face_is_shell" in _names(conn)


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


def test_a_missing_id_on_the_return_is_history_rewrite() -> None:
    for field in ("room_id", "parcel_id"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in ("room_id", "parcel_id"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in ("room_id", "parcel_id", "kind", "canonical"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            if chosen not in result:
                result[chosen] = _Text("room_interior")
            else:
                result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_id_whose_type_is_not_str_is_history_rewrite() -> None:
    for field in ("room_id", "parcel_id", "canonical"):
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
        result["kind"] = "parcel_face"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_wrong_canonical_is_history_rewrite() -> None:
    for canonical in ("bounds", "", " ", "occupied"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = canonical) -> None:
            result["canonical"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_true_shell_is_history_rewrite() -> None:
    for value in (True, 0, 1, None, "false"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["parcel_face_is_shell"] = planted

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
        INSERT INTO live_room_interior ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_canonical_for_the_same_two_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[3] = "bounds"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_shell_for_the_same_two_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[4] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_two_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["room_id"] == "room-1"
    assert again["parcel_id"] == PARCEL
    assert again["canonical"] == "occupied_cell"
    assert again["parcel_face_is_shell"] is False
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
        conn.execute("UPDATE live_room_interior SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_room_interior")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
