"""A stored stream pull is stored only after the check accepts it."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stored_stream_pull as live  # noqa: E402
import sprawl_stream_fidelity as fidelity  # noqa: E402
import sprawl_stream_pull as stream_pull  # noqa: E402


class _Text(str):
    pass


_SCHEMA = """
CREATE TABLE room_messages (
    message_id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL,
    sender_participant_id TEXT NOT NULL,
    sender_identity_id TEXT NOT NULL,
    sender_display_name TEXT NOT NULL,
    target TEXT NOT NULL,
    message_kind TEXT NOT NULL,
    body TEXT NOT NULL,
    artifact_links_json TEXT NOT NULL DEFAULT '[]',
    auth_proof TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    is_system_authored INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE spatial_positions (
    entity_kind TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    room_id TEXT,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    vx REAL,
    vy REAL,
    vz REAL,
    updated_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (entity_kind, entity_id)
);
"""


def _row(
    *,
    family: str = "feature_channel",
    name: str = "room_messages",
    scope: str = "room-1",
    fidelity_name: str = "recover",
    cursor_kind: str = "boundary",
    cursor_id: str = "",
    item_ids: str = "[]",
    unchanged: int = 0,
    skipped: object = 0,
    has_more: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_pull",
        family,
        name,
        scope,
        fidelity_name,
        cursor_kind,
        cursor_id,
        item_ids,
        unchanged,
        skipped,
        has_more,
        1,
        1,
    )


EMPTY = _row()
ENDED = _row(cursor_kind="id", cursor_id="m-b")
PAGE = _row(
    family="plugin_signal",
    name="room.on_message",
    cursor_kind="id",
    cursor_id="m-c",
    item_ids='["m-c"]',
    has_more=1,
)

_COLUMNS = """
    kind, family, name, scope, fidelity, cursor_kind, cursor_id, item_ids,
    unchanged, skipped, has_more, accepted, readable
"""


def _private() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    return conn


def _message(
    conn: sqlite3.Connection,
    room_id: str,
    message_id: str,
    body: str,
    timestamp: str,
    *,
    proof: str = "proof-kept",
    links: str = "[]",
) -> None:
    conn.execute(
        """
        INSERT INTO room_messages (
            message_id, room_id, sender_participant_id, sender_identity_id,
            sender_display_name, target, message_kind, body,
            artifact_links_json, auth_proof, timestamp, is_system_authored
        ) VALUES (?, ?, 'kimmy-1', 'id-1', 'Kimmy', 'room', 'chat', ?, ?, ?, ?, 0)
        """,
        (message_id, room_id, body, links, proof, timestamp),
    )


def _place(
    conn: sqlite3.Connection,
    kind: str,
    entity_id: str,
    room_id: str | None,
    x: float,
    *,
    metadata: str = '{"route": ["route-kept"]}',
    updated_at: str = "t1",
) -> None:
    conn.execute(
        """
        INSERT INTO spatial_positions (
            entity_kind, entity_id, room_id, x, y, z, vx, vy, vz,
            updated_at, metadata_json
        ) VALUES (?, ?, ?, ?, 2, 3, 0.5, 0, 0, ?, ?)
        """,
        (kind, entity_id, room_id, x, updated_at, metadata),
    )


def _seed(conn: sqlite3.Connection) -> None:
    _message(conn, "room-1", "m-b", "second", "2026-10-16T00:00:00+00:00")
    _message(conn, "room-1", "m-a", "first", "2026-10-16T00:00:00+00:00")
    _message(conn, "room-2", "m-other", "elsewhere", "2026-10-16T00:00:00+00:00")
    _place(conn, "object", "object-1", "room-1", 1)
    _place(conn, "participant", "person-1", "room-1", 4)
    _place(conn, "object", "object-2", None, 9)


def _source(conn: sqlite3.Connection) -> tuple[object, ...]:
    messages = conn.execute(
        """
        SELECT message_id, room_id, body, auth_proof, artifact_links_json, timestamp
        FROM room_messages
        ORDER BY room_id, timestamp, message_id
        """
    ).fetchall()
    positions = conn.execute(
        """
        SELECT entity_kind, entity_id, room_id, x, y, z, updated_at, metadata_json
        FROM spatial_positions
        ORDER BY entity_kind, entity_id
        """
    ).fetchall()
    return (tuple(tuple(row) for row in messages), tuple(tuple(row) for row in positions))


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "family": "feature_channel",
        "name": "room_messages",
        "scope": "room-1",
        "start_at_now": True,
    }
    fields.update(overrides)
    return live.store_stored_stream_pull(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    if "live_stored_stream_pull" not in _tables(conn):
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stored_stream_pull
            ORDER BY
                family,
                name,
                scope,
                fidelity,
                cursor_kind,
                cursor_id,
                item_ids,
                unchanged,
                skipped,
                has_more
            """
        )
    ]


def _dump(conn: sqlite3.Connection) -> str:
    return repr(_rows(conn))


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _reading(created: dict[str, object]) -> None:
    assert created["kind"] == "stream_pull"
    assert type(created["kind"]) is str
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["predicted"] is False
    assert "accepted" not in created
    assert "readable" not in created


def _refuses(
    conn: sqlite3.Connection,
    error: type[Exception],
    code: str,
    **overrides: object,
) -> None:
    with pytest.raises(error) as caught:
        _save(conn, **overrides)
    assert caught.value.code == code


def _with(conn: sqlite3.Connection, change, **overrides: object) -> dict[str, object]:
    original = live.pull_stored_stream

    def wrapped(store, **kwargs: object) -> dict[str, object]:
        result = original(store, **kwargs)
        change(result)
        return result

    live.pull_stored_stream = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.pull_stored_stream = original


def _mutate(conn: sqlite3.Connection, change, **overrides: object) -> None:
    original = live.pull_stored_stream

    def wrapped(store, **kwargs: object) -> dict[str, object]:
        result = original(store, **kwargs)
        change(result)
        return result

    live.pull_stored_stream = wrapped
    try:
        try:
            _save(conn, **overrides)
        except fidelity.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.pull_stored_stream = original


def test_an_empty_room_names_the_boundary_and_leaves_the_log() -> None:
    conn = _private()
    before = _source(conn)
    created = _save(conn, scope="  room-1  ")
    _reading(created)
    assert created["items"] == []
    assert created["fidelity"] == "recover"
    assert created["next_cursor"] == {
        "boundary": "now",
        "id": "",
        "scope": "  room-1  ",
    }
    assert created["unchanged"] is False
    assert created["skipped"] == 0
    assert created["has_more"] is False
    assert _rows(conn) == [_row(scope="  room-1  ")]
    assert _source(conn) == before
    assert "live_stream_pull" not in _tables(conn)


def test_room_messages_store_the_end_and_not_the_proof() -> None:
    conn = _private()
    _seed(conn)
    before = _source(conn)
    created = _save(conn)
    _reading(created)
    assert created["items"] == []
    assert created["next_cursor"] == {"id": "m-b", "scope": "room-1"}
    assert "proof-kept" not in json.dumps(created)
    assert "route-kept" not in json.dumps(created)
    assert "m-other" not in json.dumps(created)
    again = _save(conn)
    assert again["next_cursor"]["id"] == "m-b"
    _message(conn, "room-1", "m-c", "body-kept", "2026-10-16T00:00:01+00:00")
    _message(conn, "room-1", "m-d", "after", "2026-10-16T00:00:02+00:00")
    page = live.store_stored_stream_pull(
        conn,
        family="plugin_signal",
        name="room.on_message",
        scope="room-1",
        cursor={"id": "m-b", "scope": "room-1", "extra": "cursor-extra"},
        limit=1,
    )
    _reading(page)
    assert page["items"][0]["id"] == "m-c"
    assert page["items"][0]["body"]["body"] == "body-kept"
    assert "auth_proof" not in page["items"][0]["body"]
    assert "proof-kept" not in json.dumps(page)
    assert page["has_more"] is True
    assert page["next_cursor"] == {"id": "m-c", "scope": "room-1"}
    assert "cursor-extra" not in json.dumps(page)
    assert "proof-kept" not in _dump(conn)
    assert "body-kept" not in _dump(conn)
    assert "route-kept" not in _dump(conn)
    assert "cursor-extra" not in _dump(conn)
    assert "m-other" not in _dump(conn)
    assert _rows(conn) == [ENDED, PAGE]
    assert _source(conn)[0][0][2] == "first"
    assert before[0] != _source(conn)[0]


def test_a_deleted_message_cursor_expires_and_writes_nothing() -> None:
    conn = _private()
    _message(conn, "room-1", "gone", "old", "2026-10-16T00:00:00+00:00")
    _message(conn, "room-1", "kept", "now", "2026-10-16T00:00:01+00:00")
    conn.execute("DELETE FROM room_messages WHERE message_id = 'gone'")
    with pytest.raises(stream_pull.PullError) as expired:
        live.store_stored_stream_pull(
            conn,
            family="feature_channel",
            name="room_messages",
            scope="room-1",
            cursor={"id": "gone", "scope": "room-1"},
        )
    assert expired.value.code == "cursor_expired"
    assert expired.value.detail["retention_boundary"] == {"id": "kept", "scope": "room-1"}
    assert "live_stored_stream_pull" not in _tables(conn)


def test_a_position_card_keeps_the_version_and_not_the_route() -> None:
    conn = _private()
    _seed(conn)
    before = _source(conn)
    opened = live.store_stored_stream_pull(
        conn,
        family="plugin_signal",
        name="object.on_position_change",
        scope=_Text("object-1"),
        start_at_now=True,
    )
    _reading(opened)
    assert opened["fidelity"] == "latest"
    assert opened["items"] == [{
        "entity_kind": "object",
        "entity_id": "object-1",
        "room_id": "room-1",
        "x": 1.0,
        "y": 2.0,
        "z": 3.0,
        "vx": 0.5,
        "vy": 0.0,
        "vz": 0.0,
    }]
    assert opened["skipped"] == 0
    assert "route-kept" not in json.dumps(opened)
    version = opened["next_cursor"]["version"]
    assert type(version) is str and version != ""
    same = live.store_stored_stream_pull(
        conn,
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        cursor=opened["next_cursor"],
    )
    assert same["unchanged"] is True
    assert same["items"] == []
    assert same["skipped"] == 0
    assert same["next_cursor"]["version"] == version
    conn.execute(
        "UPDATE spatial_positions SET updated_at = 't2' WHERE entity_id = 'object-1'"
    )
    clock = live.store_stored_stream_pull(
        conn,
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        cursor=opened["next_cursor"],
    )
    assert clock["unchanged"] is True
    assert clock["next_cursor"]["version"] == version
    conn.execute(
        "UPDATE spatial_positions SET x = 8, updated_at = 't3' WHERE entity_id = 'object-1'"
    )
    moved = live.store_stored_stream_pull(
        conn,
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        cursor={"version": version, "scope": "object-1", "extra": "cursor-extra"},
    )
    assert moved["items"][0]["x"] == 8.0
    assert moved["skipped"] is None
    assert "cursor-extra" not in json.dumps(moved)
    moved_version = moved["next_cursor"]["version"]
    assert moved_version != version
    assert "route-kept" not in _dump(conn)
    assert "8.0" not in _dump(conn)
    assert "cursor-extra" not in _dump(conn)
    object_rows = sorted(
        [
            _row(
                family="plugin_signal",
                name="object.on_position_change",
                scope="object-1",
                fidelity_name="latest",
                cursor_kind="version",
                cursor_id=version,
            ),
            _row(
                family="plugin_signal",
                name="object.on_position_change",
                scope="object-1",
                fidelity_name="latest",
                cursor_kind="version",
                cursor_id=version,
                unchanged=1,
            ),
            _row(
                family="plugin_signal",
                name="object.on_position_change",
                scope="object-1",
                fidelity_name="latest",
                cursor_kind="version",
                cursor_id=moved_version,
                skipped=None,
            ),
        ],
        key=lambda row: (
            row[6],
            row[8],
            row[9] is not None,
            0 if row[9] is None else row[9],
        ),
    )
    assert _rows(conn) == object_rows
    assert _source(conn)[1] != before[1]
    stored_x = conn.execute(
        "SELECT x, updated_at, metadata_json FROM spatial_positions WHERE entity_id = 'object-1'"
    ).fetchone()
    assert tuple(stored_x) == (8.0, "t3", '{"route": ["route-kept"]}')


def test_a_room_position_card_is_the_current_set() -> None:
    conn = _private()
    _seed(conn)
    opened = live.store_stored_stream_pull(
        conn,
        family="feature_channel",
        name="positions",
        scope="room-1",
        start_at_now=True,
    )
    kinds = [item["entity_kind"] for item in opened["items"][0]["positions"]]
    assert kinds == ["object", "participant"]
    assert opened["skipped"] == 0
    assert "route-kept" not in json.dumps(opened)
    assert "object-2" not in json.dumps(opened)
    empty = live.store_stored_stream_pull(
        conn,
        family="feature_channel",
        name="positions",
        scope="room-empty",
        start_at_now=True,
    )
    assert empty["items"] == [{"positions": []}]
    assert "route-kept" not in _dump(conn)
    assert "object-2" not in _dump(conn)
    assert [row[3] for row in _rows(conn)] == ["room-1", "room-empty"]


def test_refusals_do_not_write_the_live_row_or_the_source() -> None:
    conn = _private()
    _seed(conn)
    before = _source(conn)
    pull = stream_pull.PullError
    refusals = (
        ({}, pull, "bad_store", "no"),
        (
            {"family": "user_datastream", "name": "voice", "scope": "", "start_at_now": "no"},
            pull,
            "stream_not_stored",
            conn,
        ),
        (
            {"family": "feature_channel", "name": "commerce", "scope": "node-1"},
            pull,
            "stream_not_stored",
            conn,
        ),
        (
            {
                "family": "plugin_signal",
                "name": "resident.wake",
                "scope": "plugin-1",
            },
            pull,
            "stream_not_stored",
            conn,
        ),
        (
            {
                "family": "plugin_signal",
                "name": "object.on_position_change",
                "scope": "object-9",
                "start_at_now": "no",
            },
            pull,
            "position_missing",
            conn,
        ),
        (
            {"scope": "  ", "limit": True},
            pull,
            "bad_scope",
            conn,
        ),
        (
            {"requested": "latest"},
            fidelity.ObservationError,
            "fidelity_refused",
            conn,
        ),
        (
            {"start_at_now": "no", "scope": "room-1"},
            pull,
            "dishonest_claim",
            conn,
        ),
        (
            {"start_at_now": False, "cursor": None},
            pull,
            "cursor_required",
            conn,
        ),
        (
            {
                "start_at_now": True,
                "cursor": {"id": "m-b", "scope": "room-1"},
            },
            pull,
            "invalid_cursor",
            conn,
        ),
        (
            {"limit": 201},
            pull,
            "bad_limit",
            conn,
        ),
        (
            {
                "start_at_now": False,
                "cursor": {"id": "m-a", "scope": "room-2"},
            },
            pull,
            "cursor_scope_mismatch",
            conn,
        ),
    )
    for overrides, error, code, store in refusals:
        with pytest.raises(error) as caught:
            live.store_stored_stream_pull(store, **{
                "family": "feature_channel",
                "name": "room_messages",
                "scope": "room-1",
                "start_at_now": True,
                **overrides,
            })
        assert caught.value.code == code
    conn.execute(
        "UPDATE spatial_positions SET x = 'NaN' WHERE entity_id = 'object-1'"
    )
    with pytest.raises(pull) as nan:
        live.store_stored_stream_pull(
            conn,
            family="plugin_signal",
            name="object.on_position_change",
            scope="object-1",
            start_at_now=True,
        )
    assert nan.value.code == "bad_card"
    assert "live_stored_stream_pull" not in _tables(conn)
    conn.execute(
        "UPDATE spatial_positions SET x = 1 WHERE entity_id = 'object-1'"
    )
    assert _source(conn) == before
    broken = _private()
    _message(
        broken,
        "room-1",
        "m-bad",
        "broken",
        "2026-10-16T00:00:00+00:00",
        links="{}",
    )
    with pytest.raises(pull) as bad:
        live.store_stored_stream_pull(
            broken,
            family="plugin_signal",
            name="room.on_message",
            scope="room-1",
            start_at_now=True,
        )
    assert bad.value.code == "bad_event"
    assert "live_stored_stream_pull" not in _tables(broken)


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", "no"))
    assert created["stored"] == "no"
    assert "live_stored_stream_pull" not in _tables(conn)


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert "live_stored_stream_pull" not in _tables(conn)


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert created["stored"] is False
    assert _rows(conn) == [EMPTY]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "stored_stream_pull"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("stream_pull")))
    assert "live_stored_stream_pull" not in _tables(conn)


def test_a_missing_readable_and_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [EMPTY]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert "live_stored_stream_pull" not in _tables(conn)


def test_a_bad_subject_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("family"))
    _mutate(conn, lambda result: result.__setitem__("name", ""))
    _mutate(conn, lambda result: result.__setitem__("fidelity", "latest"))
    _mutate(conn, lambda result: result.__setitem__("fidelity", _Text("recover")))
    _mutate(conn, lambda result: result.pop("unchanged"))
    _mutate(conn, lambda result: result.__setitem__("has_more", True))
    _mutate(conn, lambda result: result.__setitem__("skipped", None))
    _mutate(conn, lambda result: result.pop("items"))
    _mutate(conn, lambda result: result.pop("next_cursor"))
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "next_cursor", {"boundary": "now", "id": "", "scope": "  "}
        ),
    )
    assert "live_stored_stream_pull" not in _tables(conn)


def test_a_page_whose_cursor_does_not_name_the_last_id_is_history_rewrite() -> None:
    conn = _private()
    _seed(conn)
    _message(conn, "room-1", "m-c", "body-kept", "2026-10-16T00:00:01+00:00")

    def shift(result: dict[str, object]) -> None:
        result["next_cursor"] = {"id": "m-b", "scope": "room-1"}

    _mutate(
        conn,
        shift,
        start_at_now=False,
        cursor={"id": "m-b", "scope": "room-1"},
        limit=1,
    )
    assert "live_stored_stream_pull" not in _tables(conn)


def test_a_different_readable_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    conn.execute("DROP TRIGGER live_stored_stream_pull_no_update")
    conn.execute(
        "UPDATE live_stored_stream_pull SET readable = 0 WHERE cursor_kind = 'boundary'"
    )
    _mutate(conn, lambda result: None)
    assert _rows(conn) == [
        (
            "stream_pull",
            "feature_channel",
            "room_messages",
            "room-1",
            "recover",
            "boundary",
            "",
            "[]",
            0,
            0,
            0,
            1,
            0,
        )
    ]


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "predicted",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "events",
        "card",
        "cursor",
        "balance",
        "fee",
    ):
        _mutate(conn, lambda result, name=name: result.__setitem__(name, True))
        _mutate(conn, lambda result, name=name: result.__setitem__(name, _Text("no")))
    assert "live_stored_stream_pull" not in _tables(conn)


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.update(
            {
                "predicted": False,
                "holds_sol": False,
                "events": False,
                "card": False,
                "cursor": False,
                "fee": False,
                "balance": False,
            }
        ),
    )
    _reading(created)
    assert _rows(conn) == [EMPTY]
    assert "fee" not in _dump(conn)
    assert "balance" not in _dump(conn)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE live_stored_stream_pull SET readable = 0")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_stored_stream_pull")
    assert _rows(conn) == [EMPTY]


def test_a_private_file_is_not_required() -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "stored-pull.sqlite"
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        conn.executescript(_SCHEMA)
        _save(conn)
        conn.commit()
        conn.close()
        assert path.exists()
