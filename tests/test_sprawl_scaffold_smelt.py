"""Smelting is a client plugin. It is not a stage, and it does not write a weight."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_smelt import ObservationError, check_scaffold_smelt


def _smelt(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "plugin_id": "smelt-1",
        "object_id": "object-1",
        "artifact_pointer": "sha256:abc",
        "on_client": True,
        "plugin": True,
    }
    payload.update(overrides)
    return check_scaffold_smelt(**payload)


def test_smelting_is_a_client_plugin() -> None:
    result = _smelt()
    assert result == {
        "kind": "scaffold_smelt",
        "readable": True,
        "stored": False,
        "joins": False,
        "plugin": True,
        "on_client": True,
        "required": False,
        "built": False,
        "core": False,
        "on_path": "none",
        "writes_weight": False,
        "replaces_pointer": False,
        "smelts": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "plugin_id": "smelt-1",
        "object_id": "object-1",
        "artifact_pointer": "sha256:abc",
    }


def test_smelting_off_the_client_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(on_client=False)
    assert caught.value.code == "on_the_client"


@pytest.mark.parametrize("plugin", [False, "plugin", None])
def test_a_smelt_that_is_not_a_plugin_is_refused(plugin: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(plugin=plugin)
    assert caught.value.code == "is_a_plugin"


@pytest.mark.parametrize("stage", ["node", "scaffold", "neural_viewport", ""])
def test_a_pipeline_stage_is_refused(stage: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(stage=stage)
    assert caught.value.code == "not_a_stage"


def test_a_required_smelt_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(required=True)
    assert caught.value.code == "not_required"


def test_a_built_smelt_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(built=True)
    assert caught.value.code == "unbuilt"


def test_a_core_smelt_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(core=True)
    assert caught.value.code == "not_core"


@pytest.mark.parametrize("path", ["identity", "registry", "klaw"])
def test_a_smelt_on_the_path_is_refused(path: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(on_path=path)
    assert caught.value.code == "not_on_the_path"


def test_writing_a_weight_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(writes_weight=True)
    assert caught.value.code == "does_not_write"


def test_replacing_the_pointer_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(replaces_pointer=True)
    assert caught.value.code == "pointer_stays"


def test_performing_the_smelt_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(smelts=True)
    assert caught.value.code == "does_not_smelt"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"plugin_id": None},
        {"object_id": None},
        {"artifact_pointer": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(**overrides)
    assert caught.value.code == "id_missing"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _smelt(**{flag: True})
    assert caught.value.code == flag
