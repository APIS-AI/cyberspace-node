"""A room message stays speech. It does not enter the model."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_conditioning import ObservationError, check_scaffold_conditioning


def _speech(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "participant_id": "person-1",
        "message_id": "message-1",
    }
    payload.update(overrides)
    return check_scaffold_conditioning(**payload)


def test_a_message_is_speech() -> None:
    result = _speech()
    assert result == {
        "kind": "scaffold_conditioning",
        "readable": True,
        "stored": False,
        "joins": False,
        "speech": True,
        "conditions": False,
        "carries_text": False,
        "writes_kv": False,
        "requires_encoder": False,
        "encodes": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "participant_id": "person-1",
        "message_id": "message-1",
        "pose_name": None,
    }


def test_a_pose_name_is_not_conditioning() -> None:
    result = _speech(pose_name="nod")
    assert result["pose_name"] == "nod"
    assert result["conditions"] is False
    assert result["writes_kv"] is False
    assert result["encodes"] is False
    assert result["speech"] is True


def test_text_on_the_record_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(carries_text=True)
    assert caught.value.code == "on_the_hud"


def test_a_weight_delta_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(writes_kv=True)
    assert caught.value.code == "not_conditioning"


def test_a_codebook_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(codebook="nodding")
    assert caught.value.code == "not_a_codebook"


def test_a_decay_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(decay=2)
    assert caught.value.code == "not_a_contract"


def test_an_encoder_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(requires_encoder=True)
    assert caught.value.code == "not_required"


def test_encoding_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(encodes=True)
    assert caught.value.code == "does_not_encode"


def test_an_empty_pose_name_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(pose_name="")
    assert caught.value.code == "bad_pose"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"participant_id": None},
        {"message_id": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _speech(**{flag: True})
    assert caught.value.code == flag
