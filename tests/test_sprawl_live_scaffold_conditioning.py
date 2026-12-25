"""A scaffold conditioning is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_conditioning as live  # noqa: E402
import sprawl_scaffold_conditioning as conditioning  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    participant_id: str = "person-1",
    message_id: str = "message-1",
    pose_name: str | None = None,
) -> tuple[object, ...]:
    return (
        "scaffold_conditioning",
        "node-1",
        participant_id,
        message_id,
        pose_name,
        1,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )


SPEECH = _row()
POSE = _row(pose_name="nod")
OTHER_MESSAGE = _row(message_id="message-2")
OTHER_PERSON = _row(participant_id="person-2")

_COLUMNS = """
    kind, node_id, participant_id, message_id, pose_name,
    speech, conditions, carries_text, writes_kv, requires_encoder, encodes,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "participant_id": "person-1",
        "message_id": "message-1",
    }
    fields.update(overrides)
    return live.store_scaffold_conditioning(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_conditioning'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_conditioning
            ORDER BY node_id, participant_id, message_id, pose_name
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
    original = live.check_scaffold_conditioning

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_conditioning = wrapped
    try:
        with pytest.raises(conditioning.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_conditioning = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_conditioning

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_conditioning = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_conditioning = original


def test_a_message_is_speech() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_conditioning"
    assert created["stored"] is False
    assert created["speech"] is True
    assert created["conditions"] is False
    assert created["pose_name"] is None
    assert created["encodes"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [SPEECH]


def test_a_named_pose_is_another_row() -> None:
    conn = _private()
    speech = _save(conn)
    pose = _save(conn, pose_name="nod")
    other_message = _save(conn, message_id="message-2")
    other_person = _save(conn, participant_id="person-2")
    assert speech["pose_name"] is None
    assert pose["pose_name"] == "nod"
    assert pose["conditions"] is False
    assert pose["speech"] is True
    assert other_message["message_id"] == "message-2"
    assert other_person["participant_id"] == "person-2"
    assert other_person["encodes"] is False
    assert _rows(conn) == [SPEECH, POSE, OTHER_MESSAGE, OTHER_PERSON]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"carries_text": True}, "on_the_hud"),
        ({"carries_text": 1}, "on_the_hud"),
        ({"writes_kv": True}, "not_conditioning"),
        ({"writes_kv": 1}, "not_conditioning"),
        ({"codebook": "nodding"}, "not_a_codebook"),
        ({"codebook": ""}, "not_a_codebook"),
        ({"decay": 2}, "not_a_contract"),
        ({"decay": 0}, "not_a_contract"),
        ({"decay": 0.5}, "not_a_contract"),
        ({"requires_encoder": True}, "not_required"),
        ({"requires_encoder": 1}, "not_required"),
        ({"encodes": True}, "does_not_encode"),
        ({"encodes": 1}, "does_not_encode"),
        ({"pose_name": ""}, "bad_pose"),
        ({"pose_name": _Text("nod")}, "bad_pose"),
        ({"pose_name": 1}, "bad_pose"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"participant_id": ""}, "id_missing"),
        ({"participant_id": _Text("person-1")}, "id_missing"),
        ({"participant_id": None}, "id_missing"),
        ({"message_id": ""}, "id_missing"),
        ({"message_id": _Text("message-1")}, "id_missing"),
        ({"message_id": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(conditioning.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(conditioning.ObservationError) as bad_store:
        live.store_scaffold_conditioning(
            None,
            node_id="node-1",
            participant_id="cond-secret",
            message_id="message-1",
            encodes=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [SPEECH]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [SPEECH]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [SPEECH]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [SPEECH]


def test_a_missing_speech_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["speech"]

    created = _with(conn, drop)
    assert "speech" not in created
    assert _rows(conn) == [SPEECH]


def test_a_missing_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["conditions"]
        del result["carries_text"]
        del result["writes_kv"]
        del result["requires_encoder"]
        del result["encodes"]

    created = _with(conn, drop)
    assert "conditions" not in created
    assert "encodes" not in created
    assert _rows(conn) == [SPEECH]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_stage"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_conditioning")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["participant_id"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["message_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["participant_id"] = _Text("person-1")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_pose_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["pose_name"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["pose_name"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["pose_name"] = _Text("nod")

    _mutate(conn, subclass)

    def numbered(result: dict[str, object]) -> None:
        result["pose_name"] = 1

    _mutate(conn, numbered)
    assert _tables(conn) == []


def test_false_speech_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["speech"] = False

    _mutate(conn, named)

    def numbered(result: dict[str, object]) -> None:
        result["speech"] = 1

    _mutate(conn, numbered)
    assert _tables(conn) == []


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["conditions"] = True

    _mutate(conn, named)

    def encoded(result: dict[str, object]) -> None:
        result["encodes"] = True

    _mutate(conn, encoded)
    assert _tables(conn) == []


def test_a_planted_codebook_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["codebook"] = "nodding"

    _mutate(conn, named)

    def timed(result: dict[str, object]) -> None:
        result["decay"] = 2

    _mutate(conn, timed)
    assert _tables(conn) == []


def test_a_null_codebook_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["codebook"] = None
        result["decay"] = None

    created = _with(conn, named)
    assert created["codebook"] is None
    assert created["decay"] is None
    assert _rows(conn) == [SPEECH]
    assert "codebook" not in repr(_rows(conn))
    assert "decay" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("cond-unstored")

    created = _with(conn, named)
    assert created["stored"] == "cond-unstored"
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
    assert _rows(conn) == [SPEECH]
    assert "closed" not in repr(_rows(conn))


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
    assert _rows(conn) == [SPEECH]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_encode_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SPEECH)
    planted[10] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_conditioning ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def test_the_same_null_pose_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["pose_name"] is None
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_conditioning SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_conditioning")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
