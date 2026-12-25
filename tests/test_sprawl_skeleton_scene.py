from __future__ import annotations

import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_skeleton_scene as scene


def _complete(**overrides: object) -> dict:
    payload: dict = {
        "has_room": True,
        "has_participants": True,
        "has_portals": True,
        "has_objects": True,
        "has_occupancy": True,
        "form": "counts",
    }
    payload.update(overrides)
    return scene.check_skeleton_scene(**payload)


def _refuses(code: str, **overrides: object) -> None:
    with pytest.raises(scene.ObservationError) as caught:
        _complete(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


@pytest.mark.parametrize("form", ["counts", "summary", "changed_items", "transition"])
def test_accepted_form(form: str) -> None:
    assert _complete(form=form) == {"accepted": True, "form": form}


@pytest.mark.parametrize(
    "flag",
    ["has_room", "has_participants", "has_portals", "has_objects", "has_occupancy"],
)
def test_scene_incomplete(flag: str) -> None:
    _refuses("scene_incomplete", **{flag: False})


def test_raw_dump() -> None:
    _refuses("raw_dump", form="raw_dump")


def test_render_state() -> None:
    _refuses("render_state", form="render_state")


def test_plugin_meaning() -> None:
    _refuses("plugin_meaning", form="plugin_meaning")


def test_form_unknown() -> None:
    _refuses("form_unknown", form="snapshot")


def test_positional_call_raises_type_error() -> None:
    with pytest.raises(TypeError):
        scene.check_skeleton_scene(True, True, True, True, True, "counts")
