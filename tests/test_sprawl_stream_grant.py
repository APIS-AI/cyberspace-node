"""One grant covers the stream. Revoking it stops the next pass."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_grant import ObservationError, check_stream_grant


def _grant(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "owner_id": "owner-1",
        "plugin_id": "plugin-1",
        "order": 0,
        "covers_stream": True,
        "live": True,
    }
    payload.update(overrides)
    return check_stream_grant(**payload)


def test_accept_echoes_one_live_grant() -> None:
    result = _grant()
    assert result == {
        "kind": "stream_grant",
        "readable": True,
        "stored": False,
        "joins": False,
        "writes_position": False,
        "covers_stream": True,
        "next_pass": True,
        "proposes_speed": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "issued_by": "node",
        "node_id": "node-1",
        "owner_id": "owner-1",
        "plugin_id": "plugin-1",
        "order": 0,
    }


def test_the_owner_orders_the_plugins() -> None:
    first = _grant(plugin_id="rule", order=0)
    second = _grant(plugin_id="range", order=1)
    assert first["order"] == 0
    assert second["order"] == 1
    assert first["plugin_id"] == "rule"
    assert second["plugin_id"] == "range"
    assert first["covers_stream"] is True
    assert second["covers_stream"] is True
    assert first["stored"] is False
    assert second["joins"] is False


def test_a_speed_proposal_stays_inside_the_grant() -> None:
    result = _grant(proposes_speed=True, inside_grant=True)
    assert result["proposes_speed"] is True
    assert result["next_pass"] is True
    assert result["stored"] is False
    assert result["writes_position"] is False


def test_a_revoked_grant_stops_the_next_pass() -> None:
    result = _grant(live=False)
    assert result["next_pass"] is False
    assert result["covers_stream"] is True
    assert result["stored"] is False
    assert result["joins"] is False
    assert result["proposes_speed"] is False


def test_a_revoked_grant_does_not_propose_a_speed() -> None:
    with pytest.raises(ObservationError) as caught:
        _grant(live=False, proposes_speed=True)
    assert caught.value.code == "revoked"


def test_a_speed_outside_the_grant_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _grant(proposes_speed=True, inside_grant=False)
    assert caught.value.code == "grant_required"


def test_the_grant_covers_the_whole_stream() -> None:
    with pytest.raises(ObservationError) as caught:
        _grant(covers_stream=False)
    assert caught.value.code == "one_grant"


@pytest.mark.parametrize("source", ["identity", "registry", "klaw", "plugin"])
def test_only_the_node_issues_the_grant(source: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _grant(issued_by=source)
    assert caught.value.code == "not_node"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _grant(joins=True)
    assert caught.value.code == "does_not_join"


def test_the_grant_does_not_write_a_position() -> None:
    with pytest.raises(ObservationError) as caught:
        _grant(writes_position=True)
    assert caught.value.code == "does_not_write"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"owner_id": None},
        {"plugin_id": ""},
        {"order": -1},
        {"order": True},
        {"order": 1.5},
    ],
)
def test_a_missing_identity_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _grant(**overrides)
    assert caught.value.code in ("id_missing", "bad_order")


def test_a_negative_order_is_named() -> None:
    with pytest.raises(ObservationError) as caught:
        _grant(order=-1)
    assert caught.value.code == "bad_order"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _grant(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_grant.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
