from __future__ import annotations

import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_scene_envelope as scene


def _envelope(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "object_id": "object-1",
        "kind": "seat",
        "owner_ref": "owner-1",
        "position": {"x": 1, "y": 0, "z": 2},
        "bounds": {"min": [0, 0, 0], "max": [1, 1, 1]},
        "interaction_flags": ("sit",),
        "artifact_pointer": None,
        "plugin_meaning": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return scene.check_scene_envelope(**payload)


def _refuses(code: str, **overrides: object) -> None:
    with pytest.raises(scene.ObservationError) as caught:
        _envelope(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_envelope_without_artifact_pointer() -> None:
    seen = _envelope()
    assert seen == {
        "kind": "scene_envelope",
        "object_id": "object-1",
        "object_kind": "seat",
        "owner_ref": "owner-1",
        "lightweight": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "artifact_pointer": None,
    }


def test_envelope_with_artifact_pointer() -> None:
    pointer = "artifact:seat-mesh"
    seen = _envelope(artifact_pointer=pointer)
    assert seen == {
        "kind": "scene_envelope",
        "object_id": "object-1",
        "object_kind": "seat",
        "owner_ref": "owner-1",
        "lightweight": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "artifact_pointer": pointer,
    }


@pytest.mark.parametrize(
    "field",
    ["object_id", "kind", "owner_ref", "position", "bounds", "interaction_flags"],
)
@pytest.mark.parametrize("value", [None, ""])
def test_missing_field_is_id_missing(field: str, value: object) -> None:
    _refuses("id_missing", **{field: value})


def test_plugin_meaning_refused() -> None:
    _refuses("plugin_meaning", plugin_meaning=True)


def test_holds_sol_refused() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_writes_balance_refused() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_routes_sol_refused() -> None:
    _refuses("routes_sol", routes_sol=True)


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        scene.check_scene_envelope(
            "object-1",
            "seat",
            "owner-1",
            {"x": 0},
            {"min": 0},
            (),
        )
