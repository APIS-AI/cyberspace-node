"""A stream pull is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_pull as live  # noqa: E402
import sprawl_stream_fidelity as fidelity  # noqa: E402
import sprawl_stream_pull as stream_pull  # noqa: E402


class _Text(str):
    pass


class _Card(dict):
    pass


def _messages(*bodies: object, scope: str = "room-1") -> list[dict[str, object]]:
    return [
        {"id": f"m{index}", "scope": scope, "body": body}
        for index, body in enumerate(bodies, start=1)
    ]


def _open(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "family": "feature_channel",
        "name": "room_messages",
        "scope": "room-1",
        "start_at_now": True,
        "events": [],
    }
    fields.update(overrides)
    return fields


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
ENDED = _row(cursor_kind="id", cursor_id="m3")
PAGE = _row(cursor_kind="id", cursor_id="m2", item_ids='["m1","m2"]', has_more=1)
SPACED = _row(scope="room 1", cursor_kind="id", cursor_id="m1", item_ids='["m1"]')
VOICE = _row(
    family="user_datastream",
    name="voice",
    scope="peer-1",
    cursor_kind="id",
    cursor_id="sample-1",
    item_ids='["sample-1"]',
)
CARD = _row(
    name="positions",
    fidelity_name="latest",
    cursor_kind="version",
    cursor_id="v1",
)
LATE = _row(
    family="user_datastream",
    name="movement",
    scope="peer-1",
    fidelity_name="latest",
    cursor_kind="version",
    cursor_id="v9",
    skipped=7,
)
UNRETAINED = _row(
    name="positions",
    fidelity_name="latest",
    cursor_kind="version",
    cursor_id="v2",
    skipped=None,
)
WAKE = _row(
    family="plugin_signal",
    name="resident.wake",
    scope="plugin-1",
    fidelity_name="latest",
    cursor_kind="version",
    cursor_id="wake-4",
)
SAME = _row(
    family="plugin_signal",
    name="object.on_position_change",
    scope="object-1",
    fidelity_name="latest",
    cursor_kind="version",
    cursor_id="v3",
    unchanged=1,
)

_COLUMNS = """
    kind, family, name, scope, fidelity, cursor_kind, cursor_id, item_ids,
    unchanged, skipped, has_more, accepted, readable
"""


def _private() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    return conn


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_stream_pull(conn, **_open(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_pull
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
    if "live_stream_pull" not in _tables(conn):
        return ""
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


def _refuses(conn: sqlite3.Connection, error: type[Exception], code: str, **overrides: object) -> None:
    with pytest.raises(error) as caught:
        _save(conn, **overrides)
    assert caught.value.code == code


def _with(conn: sqlite3.Connection, change, **overrides: object) -> dict[str, object]:
    original = live.check_stream_pull

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_stream_pull = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_pull = original


def _mutate(conn: sqlite3.Connection, change, **overrides: object) -> None:
    original = live.check_stream_pull

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_stream_pull = wrapped
    try:
        try:
            _save(conn, **overrides)
        except fidelity.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_stream_pull = original


def test_an_empty_recover_boundary_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn, scope="  room-1  ", events=[])
    _reading(created)
    assert created["items"] == []
    assert created["next_cursor"] == {
        "boundary": "now",
        "id": "",
        "scope": "  room-1  ",
    }
    assert created["fidelity"] == "recover"
    assert created["unchanged"] is False
    assert created["skipped"] == 0
    assert created["has_more"] is False
    assert _rows(conn) == [_row(scope="  room-1  ")]
    assert _tables(conn) == ["live_stream_pull"]


def test_the_same_pull_does_not_write_again() -> None:
    conn = _private()
    _save(conn, events=_messages("pull-secret", "b", "c"))
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, events=_messages("pull-secret", "b", "c"))
    _reading(again)
    assert again["items"] == []
    assert again["next_cursor"]["id"] == "m3"
    assert "pull-secret" not in repr(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ENDED]


def test_a_page_stores_the_ids_and_not_the_body() -> None:
    conn = _private()
    events = [
        {"id": "m0", "scope": "room-1", "body": "old"},
        *_messages("pull-secret", "b", "c"),
    ]
    created = live.store_stream_pull(
        conn,
        family="feature_channel",
        name="room_messages",
        scope="room-1",
        cursor={"id": "m0", "scope": "room-1", "extra": "pull-secret"},
        limit=2,
        events=events,
    )
    _reading(created)
    assert created["items"] == [{"id": "m1"}, {"id": "m2"}]
    assert created["has_more"] is True
    assert created["next_cursor"] == {"id": "m2", "scope": "room-1"}
    assert "pull-secret" not in repr(created)
    assert "pull-secret" not in _dump(conn)
    assert _rows(conn) == [PAGE]


def test_a_latest_card_stays_off_the_row() -> None:
    conn = _private()
    created = live.store_stream_pull(
        conn,
        family="feature_channel",
        name="positions",
        scope="room-1",
        start_at_now=True,
        card={
            "version": "v1",
            "scope": "room-1",
            "body": _Card(x=1, note="pull-secret"),
        },
    )
    _reading(created)
    assert created["fidelity"] == "latest"
    assert created["items"] == []
    assert created["skipped"] == 0
    assert created["next_cursor"] == {"version": "v1", "scope": "room-1"}
    assert "pull-secret" not in repr(created)
    assert "pull-secret" not in _dump(conn)
    assert _rows(conn) == [CARD]


def test_a_late_pull_keeps_the_skipped_count_and_not_the_card() -> None:
    conn = _private()
    created = live.store_stream_pull(
        conn,
        family="user_datastream",
        name=" Movement ",
        scope="peer-1",
        cursor={"version": "v1", "scope": "peer-1"},
        skipped=7,
        card={"version": "v9", "scope": "peer-1", "body": {"x": 9, "note": "pull-secret"}},
    )
    assert created["name"] == "movement"
    assert created["skipped"] == 7
    assert created["items"] == []
    assert "pull-secret" not in repr(created)
    assert _rows(conn) == [LATE]


def test_an_unretained_change_stores_null() -> None:
    conn = _private()
    created = live.store_stream_pull(
        conn,
        family="feature_channel",
        name="positions",
        scope="room-1",
        cursor={"version": "v1", "scope": "room-1"},
        count_retained=False,
        skipped=None,
        card={"version": "v2", "scope": "room-1", "body": {"x": 2}},
    )
    assert created["skipped"] is None
    assert _rows(conn) == [UNRETAINED]


def test_the_same_version_is_unchanged_and_does_not_keep_the_card() -> None:
    conn = _private()
    created = live.store_stream_pull(
        conn,
        family="plugin_signal",
        name="object.on_position_change",
        scope=_Text("object-1"),
        cursor={"version": "v3", "scope": "object-1"},
        card={"version": "v3", "scope": "object-1", "body": {"x": "pull-secret"}},
    )
    assert created["unchanged"] is True
    assert created["items"] == []
    assert created["skipped"] == 0
    assert "pull-secret" not in repr(created)
    assert _rows(conn) == [SAME]


def test_a_wake_is_latest_and_the_reason_stays_off_the_row() -> None:
    conn = _private()
    created = live.store_stream_pull(
        conn,
        family="plugin_signal",
        name="resident.wake",
        scope="plugin-1",
        start_at_now=True,
        card={
            "version": "wake-4",
            "scope": "plugin-1",
            "body": {"reason": "pull-secret"},
        },
    )
    assert created["fidelity"] == "latest"
    assert created["items"] == []
    assert "pull-secret" not in _dump(conn)
    assert _rows(conn) == [WAKE]


def test_voice_is_folded_and_a_spaced_scope_is_another_row() -> None:
    conn = _private()
    live.store_stream_pull(
        conn,
        family="user_datastream",
        name=" Voice ",
        scope="peer-1",
        cursor={"boundary": "now", "id": "", "scope": "peer-1"},
        events=[{"id": "sample-1", "scope": "peer-1", "body": "pull-secret"}],
    )
    live.store_stream_pull(
        conn,
        family="feature_channel",
        name="room_messages",
        scope="room 1",
        cursor={"boundary": "now", "scope": "room 1"},
        events=[{"id": "m1", "scope": "room 1", "body": "pull-secret"}],
    )
    assert "pull-secret" not in _dump(conn)
    assert _rows(conn) == [SPACED, VOICE]


def test_another_family_sorts_after_the_channel() -> None:
    conn = _private()
    _save(conn)
    _save(conn, events=_messages("a", "b", "c"))
    live.store_stream_pull(
        conn,
        family="feature_channel",
        name="positions",
        scope="room-1",
        start_at_now=True,
        card={"version": "v1", "scope": "room-1", "body": {"x": 1}},
    )
    live.store_stream_pull(
        conn,
        family="plugin_signal",
        name="resident.wake",
        scope="plugin-1",
        start_at_now=True,
        card={"version": "wake-4", "scope": "plugin-1", "body": {"reason": "owner"}},
    )
    live.store_stream_pull(
        conn,
        family="user_datastream",
        name="movement",
        scope="peer-1",
        cursor={"version": "v1", "scope": "peer-1"},
        skipped=7,
        card={"version": "v9", "scope": "peer-1", "body": {"x": 9}},
    )
    assert _rows(conn) == [CARD, EMPTY, ENDED, WAKE, LATE]
    assert "owner" not in _dump(conn)


def test_commerce_is_recover_and_holds_no_balance() -> None:
    conn = _private()
    created = live.store_stream_pull(
        conn,
        family="feature_channel",
        name="commerce",
        scope="node-1",
        start_at_now=True,
        events=[{"id": "pay-1", "scope": "node-1", "body": {"signature": "pull-secret"}}],
    )
    assert created["fidelity"] == "recover"
    assert created["items"] == []
    assert created["holds_sol"] is False
    assert "pull-secret" not in repr(created)
    assert _rows(conn) == [
        _row(name="commerce", scope="node-1", cursor_kind="id", cursor_id="pay-1")
    ]


def test_a_limit_of_200_is_the_check_maximum() -> None:
    conn = _private()
    created = live.store_stream_pull(
        conn,
        family="feature_channel",
        name="requests",
        scope="room-1",
        cursor={"boundary": "now", "id": "", "scope": "room-1"},
        limit=200,
        events=[{"id": "m1", "scope": "room-1", "body": "pull-secret"}],
    )
    assert created["items"] == [{"id": "m1"}]
    assert created["has_more"] is False
    assert "pull-secret" not in _dump(conn)


def test_refusals_write_nothing() -> None:
    conn = _private()
    observation = fidelity.ObservationError
    pull = stream_pull.PullError
    refusals = (
        ({"ghost": "yes", "predicted": True}, observation, "dishonest_claim"),
        ({"ghost": True, "start_at_now": "no"}, observation, "ghost_not_fidelity"),
        ({"predicted": "yes", "holds_sol": True}, observation, "dishonest_claim"),
        ({"predicted": True, "name": "positions"}, observation, "prediction_not_delivered"),
        ({"holds_sol": "yes", "writes_balance": True}, observation, "dishonest_claim"),
        ({"holds_sol": True, "scope": ""}, observation, "holds_sol"),
        ({"writes_balance": "yes", "routes_sol": True}, observation, "dishonest_claim"),
        ({"writes_balance": True, "routes_sol": True}, observation, "writes_balance"),
        ({"routes_sol": "yes"}, observation, "dishonest_claim"),
        ({"routes_sol": True}, observation, "routes_sol"),
        ({"wake_interval": "1d", "family": "nope"}, observation, "wake_interval_not_a_field"),
        ({"family": "read", "scope": ""}, observation, "not_a_stream"),
        ({"family": "nope", "start_at_now": "no"}, observation, "bad_family"),
        ({"name": "", "scope": ""}, observation, "bad_stream"),
        ({"name": " Voice ", "family": "user_datastream", "requested": "latest"}, observation, "fidelity_refused"),
        ({"fidelity": "latest", "events": []}, observation, "fidelity_mismatch"),
        ({"start_at_now": "no", "scope": ""}, pull, "dishonest_claim"),
        ({"cursor": {"id": "m1", "scope": "room-1"}, "scope": ""}, pull, "invalid_cursor"),
        ({"start_at_now": False, "cursor": None, "scope": ""}, pull, "cursor_required"),
        ({"scope": "  ", "limit": True}, pull, "bad_scope"),
        ({"scope": None, "events": "no"}, pull, "bad_scope"),
        ({"limit": True, "events": "no"}, pull, "bad_limit"),
        ({"limit": 0, "events": []}, pull, "bad_limit"),
        ({"limit": 201, "events": []}, pull, "bad_limit"),
        ({"count_retained": "yes", "skipped": 1}, pull, "dishonest_claim"),
        ({"skipped": True, "events": []}, pull, "bad_skipped"),
        ({"skipped": -1, "events": []}, pull, "bad_skipped"),
        ({"skipped": 2, "events": "no"}, pull, "skipped_not_recover"),
        ({"count_retained": False, "skipped": None, "events": []}, pull, "count_not_recover"),
        ({"events": "no"}, pull, "bad_events"),
        ({"events": ["no"]}, pull, "bad_event"),
        (
            {
                "events": [{"id": "m1", "scope": "room-2", "body": "a", "predicted": True}],
            },
            pull,
            "bad_event",
        ),
        (
            {
                "events": [{"id": "m1", "scope": "room-1", "body": {"ghost": True}}],
            },
            pull,
            "prediction_not_delivered",
        ),
        (
            {
                "start_at_now": False,
                "cursor": {"version": "v1", "scope": "room-2"},
                "events": _messages("a"),
            },
            pull,
            "invalid_cursor",
        ),
        (
            {
                "start_at_now": False,
                "cursor": {"id": "m1", "scope": "room-2"},
                "events": _messages("a"),
            },
            pull,
            "cursor_scope_mismatch",
        ),
        (
            {
                "start_at_now": False,
                "cursor": {"id": "gone", "scope": "room-1"},
                "events": _messages("kept"),
            },
            pull,
            "cursor_expired",
        ),
    )
    for overrides, error, code in refusals:
        _refuses(conn, error, code, **overrides)
    with pytest.raises(pull) as path:
        live.store_stream_pull(
            conn,
            family="feature_channel",
            name="positions",
            scope="room-1",
            cursor={"version": "v1", "scope": "room-1"},
            events=_messages("tick"),
            card={"version": "", "scope": "room-1", "body": {"predicted": True}},
        )
    assert path.value.code == "path_not_kept"
    with pytest.raises(pull) as card:
        live.store_stream_pull(
            conn,
            family="feature_channel",
            name="positions",
            scope="room-1",
            start_at_now=True,
            card={"version": "", "scope": "room-1", "body": {"predicted": True}},
        )
    assert card.value.code == "bad_card"
    with pytest.raises(pull) as predicted:
        live.store_stream_pull(
            conn,
            family="feature_channel",
            name="positions",
            scope="room-1",
            start_at_now=True,
            card={
                "version": "v1",
                "scope": "room-1",
                "body": {"x": 1, "predicted": True},
            },
        )
    assert predicted.value.code == "prediction_not_delivered"
    with pytest.raises(pull) as mismatch:
        live.store_stream_pull(
            conn,
            family="feature_channel",
            name="positions",
            scope="room-1",
            cursor={"id": "m1", "scope": "room-2"},
            card={"version": "v1", "scope": "room-1", "body": {"x": 1}},
        )
    assert mismatch.value.code == "invalid_cursor"
    with pytest.raises(pull) as retained:
        live.store_stream_pull(
            conn,
            family="feature_channel",
            name="positions",
            scope="room-1",
            cursor={"version": "v1", "scope": "room-1"},
            count_retained=False,
            skipped=3,
            events=_messages("tick"),
            card={"version": "v2", "scope": "room-1", "body": {"x": 2}},
        )
    assert retained.value.code == "skipped_not_retained"
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", "no"))
    assert created["stored"] == "no"
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    created = _with(conn, lambda result: result.__setitem__("stored", "no"))
    assert created["stored"] == "no"
    assert _dump(conn) == before


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert created["stored"] is False
    assert _rows(conn) == [EMPTY]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "stream_fidelity"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("stream_pull")))
    assert _tables(conn) == []


def test_a_missing_readable_and_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [EMPTY]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", _Text("no")))
    assert _tables(conn) == []


def test_a_bad_subject_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("family"))
    _mutate(conn, lambda result: result.__setitem__("family", "plugin_signal"))
    _mutate(conn, lambda result: result.__setitem__("name", ""))
    _mutate(conn, lambda result: result.__setitem__("name", "positions"))
    _mutate(conn, lambda result: result.__setitem__("fidelity", "latest"))
    _mutate(conn, lambda result: result.__setitem__("fidelity", _Text("recover")))
    _mutate(conn, lambda result: result.pop("unchanged"))
    _mutate(conn, lambda result: result.__setitem__("unchanged", "no"))
    _mutate(conn, lambda result: result.__setitem__("has_more", True))
    _mutate(conn, lambda result: result.__setitem__("skipped", None))
    _mutate(conn, lambda result: result.__setitem__("skipped", True))
    _mutate(conn, lambda result: result.pop("items"))
    _mutate(conn, lambda result: result.__setitem__("items", [{"id": "m1"}]))
    _mutate(conn, lambda result: result.pop("next_cursor"))
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "next_cursor", {"boundary": "now", "id": "m1", "scope": "room-1"}
        ),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("next_cursor", {"boundary": "now", "id": "", "scope": "  "}),
    )
    assert _tables(conn) == []


def test_a_page_whose_cursor_does_not_name_the_last_id_is_history_rewrite() -> None:
    conn = _private()
    events = [
        {"id": "m0", "scope": "room-1", "body": "old"},
        *_messages("a", "b"),
    ]

    def shift(result: dict[str, object]) -> None:
        result["next_cursor"] = {"id": "m1", "scope": "room-1"}

    _mutate(
        conn,
        shift,
        start_at_now=False,
        cursor={"id": "m0", "scope": "room-1"},
        limit=2,
        events=events,
    )
    assert _tables(conn) == []


def test_a_different_readable_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    conn.execute("DROP TRIGGER live_stream_pull_no_update")
    conn.execute(
        "UPDATE live_stream_pull SET readable = 0 WHERE cursor_kind = 'boundary'"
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
        "ghost",
        "wake_interval",
        "requested",
        "count_retained",
        "start_at_now",
        "limit",
        "events",
        "card",
        "cursor",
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
        conn.execute("UPDATE live_stream_pull SET readable = 0")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_stream_pull")
    assert _rows(conn) == [EMPTY]


def test_a_private_file_is_not_required() -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "pull.sqlite"
        conn = sqlite3.connect(path)
        _save(conn)
        conn.close()
        assert path.exists()
