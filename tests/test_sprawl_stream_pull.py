import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_fidelity import ObservationError
from sprawl_stream_pull import PullError, check_stream_pull


def _messages(*bodies):
    return [
        {"id": f"m{index}", "scope": "room-1", "body": body}
        for index, body in enumerate(bodies, start=1)
    ]


def _expect(code, **overrides):
    payload = {
        "family": "feature_channel",
        "name": "room_messages",
        "scope": "room-1",
        "start_at_now": True,
        "events": [],
    }
    payload.update(overrides)
    with pytest.raises(PullError) as caught:
        check_stream_pull(**payload)
    assert caught.value.code == code
    return caught.value


def test_recover_starts_at_the_end_and_keeps_no_history():
    opened = check_stream_pull(
        family="feature_channel",
        name="room_messages",
        scope="room-1",
        start_at_now=True,
        events=_messages("a", "b", "c"),
    )
    assert opened["items"] == []
    assert opened["unchanged"] is False
    assert opened["next_cursor"] == {"id": "m3", "scope": "room-1"}
    assert opened["skipped"] == 0
    assert opened["stored"] is False
    assert opened["holds_sol"] is False


def test_the_same_recover_cursor_is_an_empty_stub():
    cursor = {"id": "m3", "scope": "room-1"}
    again = check_stream_pull(
        family="feature_channel",
        name="room_messages",
        scope="room-1",
        cursor=cursor,
        events=_messages("a", "b", "c"),
    )
    assert again["unchanged"] is True
    assert again["items"] == []
    assert again["next_cursor"] == cursor


def test_a_fast_recover_pull_returns_every_event_across_pages():
    first = check_stream_pull(
        family="plugin_signal",
        name="room.on_message",
        scope="room-1",
        cursor={"id": "m0", "scope": "room-1"},
        limit=2,
        events=[{"id": "m0", "scope": "room-1", "body": "old"}, *_messages("a", "b", "c")],
    )
    assert [item["body"] for item in first["items"]] == ["a", "b"]
    assert first["has_more"] is True
    assert first["skipped"] == 0
    second = check_stream_pull(
        family="plugin_signal",
        name="room.on_message",
        scope="room-1",
        cursor=first["next_cursor"],
        limit=2,
        events=[{"id": "m0", "scope": "room-1", "body": "old"}, *_messages("a", "b", "c")],
    )
    assert [item["body"] for item in second["items"]] == ["c"]
    assert second["has_more"] is False


def test_an_empty_recover_boundary_delivers_the_first_later_event():
    opened = check_stream_pull(
        family="user_datastream",
        name="voice",
        scope="peer-1",
        start_at_now=True,
        events=[],
    )
    assert opened["next_cursor"]["boundary"] == "now"
    later = check_stream_pull(
        family="user_datastream",
        name="voice",
        scope="peer-1",
        cursor=opened["next_cursor"],
        events=[{"id": "sample-1", "scope": "peer-1", "body": "audio"}],
    )
    assert later["items"] == [{"id": "sample-1", "body": "audio"}]
    assert later["fidelity"] == "recover"


def test_a_missing_recover_id_expires_at_the_earliest_kept_event():
    expired = _expect(
        "cursor_expired",
        start_at_now=False,
        cursor={"id": "gone", "scope": "room-1"},
        events=_messages("kept"),
    )
    assert expired.detail["resynchronize"] == "start_at_now"
    assert expired.detail["retention_boundary"] == {"id": "m1", "scope": "room-1"}


def test_a_missing_id_in_an_empty_log_has_no_boundary():
    expired = _expect(
        "cursor_expired",
        start_at_now=False,
        cursor={"id": "gone", "scope": "room-1"},
        events=[],
    )
    assert expired.detail["resynchronize"] == "start_at_now"
    assert expired.detail["retention_boundary"] is None


def test_a_recover_cursor_from_another_scope_is_refused():
    _expect(
        "cursor_scope_mismatch",
        start_at_now=False,
        cursor={"id": "m1", "scope": "room-2"},
        events=_messages("a"),
    )


def test_latest_starts_with_the_current_card():
    opened = check_stream_pull(
        family="feature_channel",
        name="positions",
        scope="room-1",
        start_at_now=True,
        card={
            "version": "v1",
            "scope": "room-1",
            "body": {"x": 1, "y": 2, "z": 3, "vx": 0.5, "vy": 0, "vz": 0},
        },
    )
    assert opened["fidelity"] == "latest"
    assert opened["items"] == [{"x": 1, "y": 2, "z": 3, "vx": 0.5, "vy": 0, "vz": 0}]
    assert opened["skipped"] == 0
    assert opened["next_cursor"] == {"version": "v1", "scope": "room-1"}
    assert opened["predicted"] is False


def test_the_same_latest_version_omits_the_card():
    again = check_stream_pull(
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        cursor={"version": "v3", "scope": "object-1"},
        card={"version": "v3", "scope": "object-1", "body": {"x": 4, "vx": 1}},
    )
    assert again["unchanged"] is True
    assert again["items"] == []
    assert again["skipped"] == 0


def test_a_late_latest_pull_returns_one_card_and_the_skipped_count():
    late = check_stream_pull(
        family="user_datastream",
        name="movement",
        scope="peer-1",
        cursor={"version": "v1", "scope": "peer-1"},
        skipped=7,
        card={"version": "v9", "scope": "peer-1", "body": {"x": 9, "vx": 0}},
    )
    assert late["items"] == [{"x": 9, "vx": 0}]
    assert late["skipped"] == 7
    assert late["next_cursor"]["version"] == "v9"
    assert late["has_more"] is False


def test_a_latest_path_is_not_kept():
    _expect(
        "path_not_kept",
        name="positions",
        start_at_now=False,
        cursor={"version": "v1", "scope": "room-1"},
        events=_messages("tick"),
        card={"version": "v2", "scope": "room-1", "body": {"x": 2}},
    )


def test_a_predicted_card_is_not_delivered():
    _expect(
        "prediction_not_delivered",
        name="positions",
        card={
            "version": "v1",
            "scope": "room-1",
            "body": {"x": 1, "predicted": True},
        },
    )


def test_ghost_and_the_wake_interval_stay_out_of_the_pull():
    with pytest.raises(ObservationError) as ghost:
        check_stream_pull(
            family="feature_channel",
            name="positions",
            scope="room-1",
            start_at_now=True,
            ghost=True,
            card={"version": "v1", "scope": "room-1", "body": {"x": 1}},
        )
    assert ghost.value.code == "ghost_not_fidelity"
    with pytest.raises(ObservationError) as interval:
        check_stream_pull(
            family="feature_channel",
            name="positions",
            scope="room-1",
            start_at_now=True,
            wake_interval="1d",
            card={"version": "v1", "scope": "room-1", "body": {"x": 1}},
        )
    assert interval.value.code == "wake_interval_not_a_field"


def test_voice_cannot_be_lowered_to_latest():
    with pytest.raises(ObservationError) as caught:
        check_stream_pull(
            family="user_datastream",
            name="voice",
            scope="peer-1",
            start_at_now=True,
            requested="latest",
            events=[],
        )
    assert caught.value.code == "fidelity_refused"


def test_a_pull_without_a_cursor_is_refused():
    _expect("cursor_required", start_at_now=False, cursor=None, events=[])


def test_start_at_now_with_a_cursor_is_invalid():
    _expect(
        "invalid_cursor",
        cursor={"id": "m1", "scope": "room-1"},
        events=[],
    )


def test_recover_does_not_take_a_skipped_count():
    _expect(
        "skipped_not_recover",
        skipped=2,
        events=_messages("a"),
    )


def test_a_page_stops_at_200_events():
    events = [{"id": f"m{index}", "scope": "room-1", "body": index} for index in range(1, 206)]
    page = check_stream_pull(
        family="feature_channel",
        name="requests",
        scope="room-1",
        cursor={"boundary": "now", "id": "", "scope": "room-1"},
        limit=200,
        events=events,
    )
    assert len(page["items"]) == 200
    assert page["has_more"] is True
    assert page["items"][0]["id"] == "m1"
    assert page["items"][-1]["id"] == "m200"


def test_commerce_is_recover_and_holds_no_balance():
    page = check_stream_pull(
        family="feature_channel",
        name="commerce",
        scope="node-1",
        start_at_now=True,
        events=[{"id": "sig-1", "scope": "node-1", "body": {"signature": "sig-1"}}],
    )
    assert page["fidelity"] == "recover"
    assert page["items"] == []
    assert page["holds_sol"] is False


def test_a_wake_is_the_current_card():
    opened = check_stream_pull(
        family="plugin_signal",
        name="resident.wake",
        scope="plugin-1",
        start_at_now=True,
        card={"version": "wake-4", "scope": "plugin-1", "body": {"reason": "owner"}},
    )
    assert opened["fidelity"] == "latest"
    assert opened["items"] == [{"reason": "owner"}]
    same = check_stream_pull(
        family="plugin_signal",
        name="resident.wake",
        scope="plugin-1",
        cursor=opened["next_cursor"],
        card={"version": "wake-4", "scope": "plugin-1", "body": {"reason": "owner"}},
    )
    assert same["unchanged"] is True
    assert same["items"] == []


def test_a_stored_position_does_not_invent_a_skipped_count():
    late = check_stream_pull(
        family="feature_channel",
        name="positions",
        scope="room-1",
        cursor={"version": "v1", "scope": "room-1"},
        count_retained=False,
        skipped=None,
        card={"version": "v2", "scope": "room-1", "body": {"x": 2, "vx": 0}},
    )
    assert late["items"] == [{"x": 2, "vx": 0}]
    assert late["skipped"] is None
    assert late["next_cursor"]["version"] == "v2"


def test_the_same_unretained_version_is_still_a_known_zero():
    same = check_stream_pull(
        family="plugin_signal",
        name="object.on_position_change",
        scope="object-1",
        cursor={"version": "v3", "scope": "object-1"},
        count_retained=False,
        skipped=None,
        card={"version": "v3", "scope": "object-1", "body": {"x": 4}},
    )
    assert same["unchanged"] is True
    assert same["skipped"] == 0


def test_a_claimed_count_is_not_also_unretained():
    _expect(
        "skipped_not_retained",
        name="positions",
        start_at_now=False,
        cursor={"version": "v1", "scope": "room-1"},
        count_retained=False,
        skipped=3,
        card={"version": "v2", "scope": "room-1", "body": {"x": 2}},
    )


def test_recover_keeps_its_count():
    _expect(
        "count_not_recover",
        count_retained=False,
        skipped=None,
        events=_messages("a"),
    )
