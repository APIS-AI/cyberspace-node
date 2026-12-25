"""Observation checks for delta envelopes. Nothing is stored or applied."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_delta_envelope import ObservationError, check_delta_envelope

EVENT_KINDS = (
    "state_delta",
    "threshold_crossed",
    "alarm",
    "telemetry_sample",
    "prediction",
    "reconciliation",
    "fault",
)


def _accept(**overrides):
    payload = {
        "object_id": "obj-1",
        "artifact_id": None,
        "channel": "pose",
        "event_kind": "state_delta",
        "sequence_id": 3,
        "prior_sequence_id": 2,
        "changed": {"x": 1},
        "full_snapshot": False,
        "issued_at": "2026-10-06T00:00:00Z",
        "authoritative": True,
        "confidence": None,
        "out_of_order": False,
        "disposition": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return check_delta_envelope(**payload)


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _accept(**overrides)
    assert caught.value.code == code


def test_authoritative_accept():
    result = _accept()
    assert result == {
        "kind": "delta_envelope",
        "readable": True,
        "stored": False,
        "applied": False,
        "authoritative": True,
        "event_kind": "state_delta",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_ghost_accept_with_confidence():
    result = _accept(
        object_id=None,
        artifact_id="art-9",
        authoritative=False,
        confidence=0.75,
        event_kind="prediction",
        prior_sequence_id=None,
        changed={"yaw": 0.2},
    )
    assert result["kind"] == "delta_envelope"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["applied"] is False
    assert result["authoritative"] is False
    assert result["event_kind"] == "prediction"
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False


@pytest.mark.parametrize("event_kind", EVENT_KINDS)
def test_each_event_kind(event_kind):
    result = _accept(event_kind=event_kind)
    assert result["event_kind"] == event_kind
    assert result["stored"] is False
    assert result["applied"] is False


@pytest.mark.parametrize("disposition", ("buffer", "rebase", "fault"))
def test_out_of_order_disposition(disposition):
    result = _accept(out_of_order=True, disposition=disposition)
    assert result["readable"] is True
    assert result["applied"] is False
    assert result["stored"] is False
    assert result["authoritative"] is True


@pytest.mark.parametrize("confidence", (0, 1, 0.0, 1.0, 0.5))
def test_ghost_confidence_bounds(confidence):
    result = _accept(authoritative=False, confidence=confidence)
    assert result["authoritative"] is False
    assert result["applied"] is False


def test_both_ids_and_numeric_issued_at():
    result = _accept(
        object_id="obj-1",
        artifact_id="art-1",
        issued_at=1_700_000_000,
        sequence_id=0,
        prior_sequence_id=0,
        changed={},
    )
    assert result["kind"] == "delta_envelope"
    assert result["stored"] is False


def test_float_issued_at():
    result = _accept(issued_at=12.5, prior_sequence_id=None)
    assert result["readable"] is True


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_delta_envelope(
            "obj-1",
            None,
            "pose",
            "state_delta",
            1,
            None,
            {"x": 1},
            False,
            "t",
            True,
        )


def test_id_missing_when_both_ids_absent():
    _expect("id_missing", object_id=None, artifact_id=None)


def test_id_missing_empty_object_id():
    _expect("id_missing", object_id="", artifact_id=None)


def test_id_missing_empty_artifact_beside_valid_object():
    _expect("id_missing", object_id="obj-1", artifact_id="")


def test_id_missing_non_str_id():
    _expect("id_missing", object_id=1, artifact_id=None)


@pytest.mark.parametrize("channel", ("", None, 3, "   ".strip()))
def test_id_missing_channel(channel):
    if channel == "":
        _expect("id_missing", channel=channel)
    else:
        _expect("id_missing", channel=channel)


def test_id_missing_blank_channel():
    _expect("id_missing", channel="")


def test_id_missing_none_channel():
    _expect("id_missing", channel=None)


@pytest.mark.parametrize("issued_at", ("", None, True, False, [], {}))
def test_id_missing_issued_at(issued_at):
    _expect("id_missing", issued_at=issued_at)


@pytest.mark.parametrize("event_kind", ("snapshot", "", None, "STATE_DELTA"))
def test_bad_kind_event(event_kind):
    _expect("bad_kind", event_kind=event_kind)


@pytest.mark.parametrize("authoritative", (None, 1, 0, "true", "yes"))
def test_bad_kind_authoritative(authoritative):
    _expect("bad_kind", authoritative=authoritative)


@pytest.mark.parametrize(
    "sequence_id",
    (-1, 1.0, None, True, False, "3", []),
)
def test_bad_sequence_id(sequence_id):
    _expect("bad_sequence", sequence_id=sequence_id)


@pytest.mark.parametrize(
    "prior_sequence_id",
    (-1, 1.5, True, False, "2", []),
)
def test_bad_prior_sequence(prior_sequence_id):
    _expect("bad_sequence", prior_sequence_id=prior_sequence_id)


@pytest.mark.parametrize("changed", (None, [], "x", 1, (("x", 1),)))
def test_bad_changed(changed):
    _expect("bad_changed", changed=changed)


def test_raw_dump():
    _expect("raw_dump", full_snapshot=True, changed={"x": 1, "y": 2, "z": 3})


@pytest.mark.parametrize(
    "confidence",
    (None, -0.01, 1.01, "0.5", True, False, [], float("nan")),
)
def test_confidence_missing(confidence):
    _expect("confidence_missing", authoritative=False, confidence=confidence)


@pytest.mark.parametrize(
    "disposition",
    ("apply", None, "drop", "merge", "", "APPLY"),
)
def test_blind_apply_out_of_order(disposition):
    _expect("blind_apply", out_of_order=True, disposition=disposition)


@pytest.mark.parametrize("disposition", ("apply", "buffer", "rebase", "fault"))
def test_blind_apply_when_in_order(disposition):
    _expect("blind_apply", out_of_order=False, disposition=disposition)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)
