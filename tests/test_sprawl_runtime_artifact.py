"""Tests for runtime artifact observation. Stores nothing.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Artifact Coordination:
artifacts are shared room objects. artifact edits are single-writer. lock
acquisition is explicit. lock release is explicit or timeout-based.
collaboration is not implied by room presence.

This function does not lock, write, or store an artifact. It opens no file,
socket, database, or clock, calls no Solana, and returns no balance.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_artifact import ObservationError, check_runtime_artifact


def test_share_inspect_and_lock_actions_accepted_without_lock():
    for action in (
        "share",
        "inspect",
        "acquire_lock",
        "release_lock",
        "release_timeout",
    ):
        result = check_runtime_artifact(
            action=action,
            lock_held=False,
            presence_implies_write=False,
        )
        assert result["accepted"] is True
        assert result["action"] == action
        assert result["stored"] is False


def test_write_accepted_only_with_lock():
    result = check_runtime_artifact(
        action="write",
        lock_held=True,
        presence_implies_write=False,
    )
    assert result["accepted"] is True
    assert result["action"] == "write"
    assert result["stored"] is False


def test_write_without_lock_single_writer():
    with pytest.raises(ObservationError) as caught:
        check_runtime_artifact(
            action="write",
            lock_held=False,
            presence_implies_write=False,
        )
    assert caught.value.code == "single_writer"


def test_presence_implies_write_on_share_before_write_rule():
    with pytest.raises(ObservationError) as caught:
        check_runtime_artifact(
            action="share",
            lock_held=False,
            presence_implies_write=True,
        )
    assert caught.value.code == "presence_not_write"
    with pytest.raises(ObservationError) as caught:
        check_runtime_artifact(
            action="write",
            lock_held=False,
            presence_implies_write=True,
        )
    assert caught.value.code == "presence_not_write"


def test_action_unknown_delete():
    with pytest.raises(ObservationError) as caught:
        check_runtime_artifact(
            action="delete",
            lock_held=False,
            presence_implies_write=False,
        )
    assert caught.value.code == "action_unknown"


def test_action_missing_empty_and_none():
    for action in ("", None):
        with pytest.raises(ObservationError) as caught:
            check_runtime_artifact(
                action=action,
                lock_held=False,
                presence_implies_write=False,
            )
        assert caught.value.code == "action_missing"


def test_dishonest_claim_lock_and_presence():
    with pytest.raises(ObservationError) as caught:
        check_runtime_artifact(
            action="share",
            lock_held=1,
            presence_implies_write=False,
        )
    assert caught.value.code == "dishonest_claim"
    with pytest.raises(ObservationError) as caught:
        check_runtime_artifact(
            action="share",
            lock_held=False,
            presence_implies_write="yes",
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_runtime_artifact("share", False, False)
