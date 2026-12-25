import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inbox_collect import (
    ObservationError,
    check_inbox_collect,
)


_KEYS = {
    "kind",
    "readable",
    "stored",
    "taken",
    "pending_remaining",
    "pending_matching_remaining",
}


def _shape(taken, pending_remaining):
    return {
        "kind": "inbox_collect",
        "readable": True,
        "stored": False,
        "taken": taken,
        "pending_remaining": pending_remaining,
        "pending_matching_remaining": pending_remaining,
    }


def _expect(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_inbox_collect(**kwargs)
    assert caught.value.code == code


def test_bounded_pull():
    result = check_inbox_collect(limit=3, pending=10)
    assert result == _shape(3, 7)
    assert set(result) == _KEYS


def test_limit_covers_pending():
    assert check_inbox_collect(limit=10, pending=3) == _shape(3, 0)
    assert check_inbox_collect(limit=3, pending=3) == _shape(3, 0)


def test_explicit_full_drain():
    result = check_inbox_collect(limit=None, pending=10)
    assert result == _shape(10, 0)
    assert result["readable"] is True
    assert result["stored"] is False


def test_empty_pending():
    assert check_inbox_collect(limit=5, pending=0) == _shape(0, 0)
    assert check_inbox_collect(limit=None, pending=0) == _shape(0, 0)


def test_filters_do_not_change_shape():
    expected = _shape(2, 3)
    assert check_inbox_collect(
        limit=2,
        pending=5,
        room_id="room-1",
        event_kinds=("chat", "presence"),
    ) == expected
    assert check_inbox_collect(
        limit=2,
        pending=5,
        room_id=("room-1", "room-2"),
        event_kinds="chat",
    ) == expected


def test_bounded_pull_does_not_mark_high_volume_invalid():
    result = check_inbox_collect(
        limit=1,
        pending=100,
        high_volume_invalid=False,
        node_owns_backlog=False,
        force_full_read=False,
    )
    assert result == _shape(1, 99)


def test_bad_limit():
    _expect("bad_limit", limit=0, pending=1)
    _expect("bad_limit", limit=-1, pending=1)
    _expect("bad_limit", limit=True, pending=1)
    _expect("bad_limit", limit=False, pending=1)
    _expect("bad_limit", limit=1.5, pending=1)
    _expect("bad_limit", limit="2", pending=1)


def test_bad_pending():
    _expect("bad_pending", limit=1, pending=-1)
    _expect("bad_pending", limit=1, pending=True)
    _expect("bad_pending", limit=1, pending=False)
    _expect("bad_pending", limit=1, pending=None)
    _expect("bad_pending", limit=1, pending=1.0)
    _expect("bad_pending", limit=None, pending=-3)


def test_bad_filter():
    _expect("bad_filter", limit=1, pending=1, room_id="")
    _expect("bad_filter", limit=1, pending=1, event_kinds="")
    _expect("bad_filter", limit=1, pending=1, room_id=())
    _expect("bad_filter", limit=1, pending=1, event_kinds=())
    _expect("bad_filter", limit=1, pending=1, room_id=["room-1"])
    _expect("bad_filter", limit=1, pending=1, event_kinds=["chat"])
    _expect("bad_filter", limit=1, pending=1, room_id=("room-1", ""))
    _expect("bad_filter", limit=1, pending=1, event_kinds=("chat", None))
    _expect("bad_filter", limit=1, pending=1, room_id=1)
    _expect("bad_filter", limit=1, pending=1, event_kinds=1)


def test_high_volume_invalid():
    _expect("high_volume_invalid", limit=1, pending=2, high_volume_invalid=True)


def test_node_backlog():
    _expect("node_backlog", limit=1, pending=2, node_owns_backlog=True)


def test_force_full_read():
    _expect("force_full_read", limit=None, pending=2, force_full_read=True)


def test_holds_sol():
    _expect("holds_sol", limit=1, pending=1, holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", limit=1, pending=1, writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", limit=1, pending=1, routes_sol=True)


def test_private_key():
    _expect("private_key", limit=1, pending=1, includes_private_key=True)


def test_dishonest_claim():
    _expect("dishonest_claim", limit=1, pending=1, holds_sol=1)
    _expect("dishonest_claim", limit=1, pending=1, writes_balance=None)
    _expect("dishonest_claim", limit=1, pending=1, routes_sol="yes")
    _expect("dishonest_claim", limit=1, pending=1, includes_private_key=0)
    _expect("dishonest_claim", limit=1, pending=1, high_volume_invalid=1)
    _expect("dishonest_claim", limit=1, pending=1, node_owns_backlog="yes")
    _expect("dishonest_claim", limit=1, pending=1, force_full_read=0)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_inbox_collect(3, 10)
