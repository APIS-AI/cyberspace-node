"""A scaffold pose is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_pose as live  # noqa: E402
import sprawl_scaffold_pose as pose  # noqa: E402


class _Text(str):
    pass


def _i(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _f(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


def _row(
    *,
    vx: bytes | None = None,
    vy: bytes | None = None,
    vz: bytes | None = None,
    pose_name: str | None = None,
    pose_lifetime: bytes | None = None,
    prose_on_hud: int = 0,
    still: int = 1,
    rest: int = 1,
    scoped: int = 0,
) -> tuple[object, ...]:
    return (
        "scaffold_pose",
        "node-1",
        "body-1",
        _i(0) if vx is None else vx,
        _i(0) if vy is None else vy,
        _i(0) if vz is None else vz,
        pose_name,
        pose_lifetime,
        prose_on_hud,
        still,
        rest,
        scoped,
        0,
        0,
        0,
        0,
        1,
        1,
    )


REST = _row()
PROSE = _row(prose_on_hud=1)
MOVING = _row(
    vx=_f(1.0),
    vy=_f(0.0),
    vz=_f(0.0),
    still=0,
    rest=0,
)
WHOLE = _row(
    vx=_i(1),
    vy=_i(0),
    vz=_i(0),
    still=0,
    rest=0,
)
NAMED = _row(
    vx=_f(0.5),
    vy=_f(0.0),
    vz=_f(0.0),
    pose_name="nod",
    pose_lifetime=_f(2.0),
    still=0,
    rest=0,
    scoped=1,
)
NAMED_INT = _row(
    vx=_f(0.5),
    vy=_f(0.0),
    vz=_f(0.0),
    pose_name="nod",
    pose_lifetime=_i(2),
    still=0,
    rest=0,
    scoped=1,
)
STILL_NAMED = _row(
    pose_name="fold_arms",
    pose_lifetime=_i(1),
    still=1,
    rest=0,
    scoped=1,
)

_COLUMNS = """
    kind, node_id, participant_id, vx, vy, vz, pose_name, pose_lifetime,
    prose_on_hud, still, rest, scoped,
    reads_stored_pose, prose_into_model, prose_into_pose, drives,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "participant_id": "body-1",
        "vx": 0,
        "vy": 0,
        "vz": 0,
    }
    fields.update(overrides)
    return live.store_scaffold_pose(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_pose'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_pose
            ORDER BY
                node_id,
                participant_id,
                pose_name,
                pose_lifetime,
                prose_on_hud,
                vx,
                vy,
                vz
            """
        )
    ]


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit) -> None:
    original = live.check_scaffold_pose

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_pose = wrapped
    try:
        with pytest.raises(pose.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_pose = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_pose

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_pose = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_pose = original


def test_a_still_body_is_a_rest_pose_and_prose_stays_off_the_row() -> None:
    conn = _private()
    created = _save(conn, prose="pose-secret")
    assert created["kind"] == "scaffold_pose"
    assert created["stored"] is False
    assert created["still"] is True
    assert created["rest"] is True
    assert created["prose"] == "pose-secret"
    assert created["prose_on_hud"] is True
    assert created["drives"] is False
    quiet = _save(conn)
    assert quiet["prose"] is None
    assert quiet["prose_on_hud"] is False
    again = _save(conn, prose="pose-secret-again")
    assert again["prose"] == "pose-secret-again"
    assert again["stored"] is False
    assert _rows(conn) == [REST, PROSE]
    dumped = "\n".join(conn.iterdump())
    assert "pose-secret" not in dumped
    assert "pose-secret-again" not in dumped


def test_a_moving_body_is_not_at_rest_and_an_int_is_not_a_float() -> None:
    conn = _private()
    moving = _save(conn, vx=1.0, vy=0.0, vz=0.0)
    assert moving["still"] is False
    assert moving["rest"] is False
    whole = _save(conn, vx=1, vy=0, vz=0)
    assert whole["vx"] == 1
    assert whole["stored"] is False
    still = _save(conn, vx=0.0, vy=0.0, vz=0.0)
    assert still["still"] is True
    assert still["rest"] is True
    assert _rows(conn) == [
        _row(vx=_f(0.0), vy=_f(0.0), vz=_f(0.0)),
        MOVING,
        WHOLE,
    ]


def test_a_named_pose_is_scoped_and_keeps_the_lifetime() -> None:
    conn = _private()
    named = _save(
        conn,
        vx=0.5,
        vy=0.0,
        vz=0.0,
        pose_name="nod",
        pose_lifetime=2.0,
        scoped=True,
    )
    assert named["pose_name"] == "nod"
    assert named["pose_lifetime"] == 2.0
    assert named["scoped"] is True
    assert named["rest"] is False
    assert named["stored"] is False
    whole = _save(
        conn,
        vx=0.5,
        vy=0.0,
        vz=0.0,
        pose_name="nod",
        pose_lifetime=2,
        scoped=True,
    )
    assert whole["pose_lifetime"] == 2
    folded = _save(
        conn,
        pose_name="fold_arms",
        pose_lifetime=1,
        scoped=True,
    )
    assert folded["still"] is True
    assert folded["rest"] is False
    assert folded["scoped"] is True
    gestured = _save(
        conn,
        vx=0.5,
        vy=0.0,
        vz=0.0,
        pose_name="gesture",
        pose_lifetime=2.0,
        scoped=True,
    )
    assert gestured["pose_name"] == "gesture"
    assert _rows(conn) == [
        STILL_NAMED,
        _row(
            vx=_f(0.5),
            vy=_f(0.0),
            vz=_f(0.0),
            pose_name="gesture",
            pose_lifetime=_f(2.0),
            still=0,
            rest=0,
            scoped=1,
        ),
        NAMED,
        NAMED_INT,
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"reads_stored_pose": True}, "not_stored"),
        ({"prose": "*nods*", "prose_into_model": True}, "on_the_hud"),
        ({"prose": "*nods*", "prose_into_pose": True}, "prose_is_not_a_pose"),
        (
            {"pose_name": "*folds her arms*", "pose_lifetime": 2, "scoped": True},
            "bad_pose",
        ),
        ({"pose_name": "wave", "pose_lifetime": 1, "scoped": False}, "not_scoped"),
        ({"pose_name": "lean", "pose_lifetime": None, "scoped": True}, "no_lifetime"),
        ({"pose_name": "lean", "pose_lifetime": 0, "scoped": True}, "no_lifetime"),
        ({"pose_lifetime": 2}, "no_pose"),
        ({"drives": True}, "does_not_drive"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"participant_id": ""}, "id_missing"),
        ({"vx": "0"}, "id_missing"),
        ({"prose": ""}, "id_missing"),
        ({"scoped": 1}, "not_scoped"),
        ({"drives": 1}, "does_not_drive"),
    )
    for overrides, code in refusals:
        with pytest.raises(pose.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(pose.ObservationError) as bad_store:
        live.store_scaffold_pose(
            None,
            node_id="node-1",
            participant_id="body-1",
            vx=0,
            vy=0,
            vz=0,
            pose_name="nope",
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [REST]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [REST]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [REST]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [REST]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_wire"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_pose")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("pose-unstored")

    created = _with(conn, named)
    assert created["stored"] == "pose-unstored"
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
    assert _rows(conn) == [REST]
    assert "closed" not in repr(_rows(conn))


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_different_rest_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["rest"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_a_planted_rest_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(REST)
    planted[10] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_pose ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn, prose="pose-secret")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, prose="pose-secret")
    assert again["stored"] is False
    assert again["prose"] == "pose-secret"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_pose SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_pose")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
