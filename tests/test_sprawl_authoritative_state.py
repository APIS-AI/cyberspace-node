"""Authoritative state is a hard-fact reading. It stores nothing and holds no balance."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_authoritative_state import ObservationError, check_authoritative_state


def _read(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "fact_kind": "ownership",
        "subject_id": "item-1",
        "committed": True,
        "integrity_protected": True,
        "replay_safe": True,
    }
    payload.update(overrides)
    return check_authoritative_state(**payload)


def _code(**overrides: object) -> str:
    with pytest.raises(ObservationError) as caught:
        _read(**overrides)
    return caught.value.code


@pytest.mark.parametrize(
    "fact_kind",
    [
        "ownership",
        "object_lock",
        "machine_telemetry",
        "committed_position",
        "device_sensor",
    ],
)
def test_accept_each_fact_kind(fact_kind: str) -> None:
    result = _read(fact_kind=fact_kind, subject_id="subj-1")
    assert result == {
        "kind": "authoritative_state",
        "readable": True,
        "stored": False,
        "authoritative": True,
        "ghost": False,
        "delayed": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "fact_kind": fact_kind,
        "subject_id": "subj-1",
    }


def test_delayed_is_echoed() -> None:
    result = _read(delayed=True, fact_kind="machine_telemetry", subject_id="rover-1")
    assert result["kind"] == "authoritative_state"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["authoritative"] is True
    assert result["ghost"] is False
    assert result["delayed"] is True
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["fact_kind"] == "machine_telemetry"
    assert result["subject_id"] == "rover-1"


def test_balance_is_refused() -> None:
    assert _code(fact_kind="balance") == "server_balance"


def test_other_fact_kind_is_refused() -> None:
    assert _code(fact_kind="prediction") == "bad_kind"
    assert _code(fact_kind="balances") == "bad_kind"
    assert _code(fact_kind="") == "bad_kind"
    assert _code(fact_kind=None) == "bad_kind"


@pytest.mark.parametrize("subject_id", [None, "", 1])
def test_missing_subject_is_refused(subject_id: object) -> None:
    assert _code(subject_id=subject_id) == "id_missing"


def test_omitted_subject_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_authoritative_state(
            fact_kind="ownership",
            committed=True,
            integrity_protected=True,
            replay_safe=True,
        )
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("committed", [False, None, 1])
def test_not_committed_is_refused(committed: object) -> None:
    assert _code(committed=committed) == "not_committed"


@pytest.mark.parametrize("integrity_protected", [False, None, 1])
def test_integrity_missing_is_refused(integrity_protected: object) -> None:
    assert _code(integrity_protected=integrity_protected) == "integrity_missing"


@pytest.mark.parametrize("replay_safe", [False, None, 1])
def test_replay_unsafe_is_refused(replay_safe: object) -> None:
    assert _code(replay_safe=replay_safe) == "replay_unsafe"


def test_ghost_is_not_truth() -> None:
    assert _code(ghost=True) == "ghost_as_truth"


def test_hard_rewrite_is_refused() -> None:
    assert _code(rewrites_hard=True) == "hard_rewrite"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    assert _code(**{flag: True}) == flag


def test_positional_call_raises_type_error() -> None:
    with pytest.raises(TypeError):
        check_authoritative_state("ownership", "item-1")  # type: ignore[misc]
