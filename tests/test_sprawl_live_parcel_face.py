"""A parcel face is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_parcel_geometry as geometry  # noqa: E402
import sprawl_live_parcel_face as live  # noqa: E402


class _Text(str):
    pass


PARCEL = "parcel-1"
OTHER = "parcel-2"


def _row(
    *,
    source_parcel_id: str | None = PARCEL,
    parcel_id: str | None = OTHER,
    changed: int = 1,
    face_blocks: int = 0,
    sealed: int = 0,
) -> tuple[object, ...]:
    return (
        "parcel_face",
        source_parcel_id,
        parcel_id,
        changed,
        face_blocks,
        sealed,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, source_parcel_id, parcel_id, changed, face_blocks, sealed, accepted,
    readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "source": [0, 0, 0],
        "destination": [1, 0, 0],
        "parcels": [
            {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
            {"parcel_id": OTHER, "cells": [[1, 0, 0]]},
        ],
        "destination_private": False,
        "destination_admitted": False,
        "sealed_walls": [],
    }
    fields.update(overrides)
    return live.store_parcel_face(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_parcel_face'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_parcel_face
            """
        )
    ]
    return sorted(found_rows, key=lambda row: (row[1] is None, row[1], row[2] is None, row[2]))


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_parcel_face

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_parcel_face = wrapped
    try:
        with pytest.raises(geometry.ParcelGeometryError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_parcel_face = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_parcel_face

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_parcel_face = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_parcel_face = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_parcel_face)")
    ]


def test_a_face_keeps_the_crossing_readable() -> None:
    conn = _private()
    created = _save(conn)
    assert created["source_parcel_id"] == PARCEL
    assert created["parcel_id"] == OTHER
    assert created["changed"] is True
    assert created["face_blocks"] is False
    assert created["sealed"] is False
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
        "source_parcel_id",
        "parcel_id",
        "changed",
        "face_blocks",
        "sealed",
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
        "source",
        "destination",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_parcel_face"]
    source = inspect.getsource(live)
    assert "seed_parcel(" not in source
    assert "grow_parcel(" not in source
    assert "check_parcel_seed(" not in source
    assert "check_parcel_growth(" not in source
    assert "check_parcel_membership(" not in source
    assert "check_room_interior(" not in source
    assert "import sprawl_live_parcels" not in source
    assert "ObservationError" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_landing_is_another_row() -> None:
    conn = _private()
    _save(conn)
    left = _save(
        conn,
        destination=[0, 0, 1],
        parcels=[{"parcel_id": PARCEL, "cells": [[0, 0, 0]]}],
    )
    assert left["parcel_id"] is None
    assert left["changed"] is True
    assert left["source_parcel_id"] == PARCEL
    stayed = _save(
        conn,
        destination=[1, 0, 0],
        parcels=[{"parcel_id": PARCEL, "cells": [[0, 0, 0], [1, 0, 0]]}],
    )
    assert stayed["parcel_id"] == PARCEL
    assert stayed["changed"] is False
    assert stayed["source_parcel_id"] == PARCEL
    outside = _save(
        conn,
        source=[2, 0, 0],
        destination=[3, 0, 0],
        parcels=[{"parcel_id": PARCEL, "cells": [[0, 0, 0]]}],
    )
    assert outside["source_parcel_id"] is None
    assert outside["parcel_id"] is None
    assert outside["changed"] is False
    assert _rows(conn) == sorted(
        [
            ON,
            _row(parcel_id=None),
            _row(parcel_id=PARCEL, changed=0),
            _row(source_parcel_id=None, parcel_id=None, changed=0),
        ],
        key=lambda row: (row[1] is None, row[1], row[2] is None, row[2]),
    )


def test_a_whitespace_parcel_id_is_its_own_row() -> None:
    conn = _private()
    created = _save(
        conn,
        parcels=[
            {"parcel_id": " ", "cells": [[0, 0, 0]]},
            {"parcel_id": OTHER, "cells": [[1, 0, 0]]},
        ],
    )
    assert created["source_parcel_id"] == " "
    assert created["parcel_id"] == OTHER
    assert created["changed"] is True
    assert _rows(conn) == [_row(source_parcel_id=" ")]


def test_a_whitespace_id_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["source_parcel_id"] = " "

    created = _with(conn, named)
    assert created["source_parcel_id"] == " "
    assert _rows(conn) == sorted(
        [ON, _row(source_parcel_id=" ")],
        key=lambda row: (row[1] is None, row[1], row[2] is None, row[2]),
    )


def test_a_plain_string_outside_the_step_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["parcel_id"] = "other"

    created = _with(conn, named)
    assert created["parcel_id"] == "other"
    assert _rows(conn) == sorted(
        [ON, _row(parcel_id="other")],
        key=lambda row: (row[1] is None, row[1], row[2] is None, row[2]),
    )


def test_refusals_do_not_write() -> None:
    cases = (
        ({"destination": [1, 1, 0]}, "not_a_face"),
        ({"destination": [0, 0, 0]}, "not_a_face"),
        ({"destination": [2, 0, 0]}, "not_a_face"),
        ({"source": [0, 0]}, "bad_cell"),
        ({"source": None}, "bad_cell"),
        ({"sealed_walls": [{"cell": [0, 0, 0], "face": "x+"}]}, "sealed"),
        ({"sealed_walls": "wall"}, "bad_wall"),
        ({"destination_private": "yes"}, "bad_flag"),
        ({"destination_admitted": 1}, "bad_flag"),
        ({"destination_private": True, "destination_admitted": False}, "private_parcel"),
        ({"holds_sol": True}, "holds_sol"),
        ({"holds_sol": 1}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"writes_balance": 1}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"routes_sol": 1}, "routes_sol"),
        (
            {
                "parcels": [
                    {"parcel_id": "", "cells": [[0, 0, 0]]},
                    {"parcel_id": OTHER, "cells": [[1, 0, 0]]},
                ]
            },
            "id_missing",
        ),
        (
            {
                "parcels": [
                    {"parcel_id": _Text("face-secret"), "cells": [[0, 0, 0]]},
                    {"parcel_id": OTHER, "cells": [[1, 0, 0]]},
                ]
            },
            "id_missing",
        ),
        ({"parcels": None}, "bad_cell"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(geometry.ParcelGeometryError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "face-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(geometry.ParcelGeometryError) as caught:
        live.store_parcel_face(
            None,
            source=[0, 0, 0],
            destination=[1, 0, 0],
            parcels=[
                {"parcel_id": PARCEL, "cells": [[0, 0, 0]]},
                {"parcel_id": OTHER, "cells": [[1, 0, 0]]},
            ],
            destination_private=False,
            destination_admitted=False,
            sealed_walls=[],
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "kind" not in created
    assert _rows(conn) == [ON]


def test_a_missing_face_blocks_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["face_blocks"]

    created = _with(conn, named)
    assert "face_blocks" not in created
    assert _rows(conn) == [ON]
    assert "face_blocks" in _names(conn)


def test_a_missing_sealed_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["sealed"]

    created = _with(conn, named)
    assert "sealed" not in created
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
    assert _rows(conn) == [ON]
    for name in ("holds_sol", "writes_balance", "routes_sol"):
        assert name not in _names(conn)


def test_a_missing_id_on_the_return_is_history_rewrite() -> None:
    for field in ("source_parcel_id", "parcel_id", "changed"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in ("source_parcel_id", "parcel_id"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in ("source_parcel_id", "parcel_id", "kind"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            if chosen == "kind":
                result[chosen] = _Text("parcel_face")
            else:
                result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_parcel_whose_type_is_not_str_is_history_rewrite() -> None:
    for field in ("source_parcel_id", "parcel_id"):
        for planted in (True, False, 1, 1.0):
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
        result["kind"] = "parcel_seed"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_changed_that_is_not_a_bool_is_history_rewrite() -> None:
    for value in (1, 0, None, "true"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["changed"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_true_block_is_history_rewrite() -> None:
    for name in ("face_blocks", "sealed"):
        for value in (True, 0, None, "false"):
            conn = _private()

            def named(
                result: dict[str, object],
                planted_name: str = name,
                planted: object = value,
            ) -> None:
                result[planted_name] = planted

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
        INSERT INTO live_parcel_face ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_changed_for_the_same_two_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[3] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_block_for_the_same_two_is_history_rewrite() -> None:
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
    assert "stored" not in again or again["stored"] is False
    assert again["source_parcel_id"] == PARCEL
    assert again["parcel_id"] == OTHER
    assert again["changed"] is True
    assert again["face_blocks"] is False
    assert again["sealed"] is False
    assert again["holds_sol"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_parcel_face SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_parcel_face")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
