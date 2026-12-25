"""An agent sees folders, then headers, then a further body read."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_read import ObservationError, check_inventory_read


def _read(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "plugin-document",
        "label": "document",
        "folder": "notes",
        "step": "folders",
        "opened": False,
    }
    payload.update(overrides)
    return check_inventory_read(**payload)


def test_a_closed_folder_is_a_name() -> None:
    result = _read()
    assert result["step"] == "folders"
    assert result["opened"] is False
    assert result["includes_body"] is False
    assert result["includes_template"] is False
    assert result["carries_bytes"] is False
    assert result["plugin_id"] == "plugin-document"
    assert result["label"] == "document"
    assert result["stored"] is False


def test_an_open_folder_returns_headers() -> None:
    result = _read(step="headers", opened=True)
    assert result["step"] == "headers"
    assert result["opened"] is True
    assert result["includes_body"] is False


def test_the_body_is_a_further_read() -> None:
    result = _read(step="body", opened=True, includes_body=True)
    assert result["step"] == "body"
    assert result["includes_body"] is True
    assert result["carries_bytes"] is False


def test_opening_on_the_folder_step_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _read(opened=True)
    assert caught.value.code == "still_closed"


@pytest.mark.parametrize("step", ["headers", "body"])
def test_a_body_before_the_further_read_is_refused(step: str) -> None:
    overrides: dict[str, object] = {"step": step, "opened": True, "includes_body": True}
    if step == "body":
        overrides["includes_body"] = False
    with pytest.raises(ObservationError) as caught:
        _read(**overrides)
    expected = "body_is_a_further_read" if step == "headers" else "further_read"
    assert caught.value.code == expected


def test_headers_on_a_closed_folder_are_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _read(step="headers", opened=False)
    assert caught.value.code == "not_open"


def test_the_template_stays_out_of_the_list() -> None:
    with pytest.raises(ObservationError) as caught:
        _read(includes_template=True)
    assert caught.value.code == "template_stays_out"


def test_carrying_bytes_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _read(carries_bytes=True)
    assert caught.value.code == "does_not_carry"


def test_the_skeleton_folder_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _read(folder="object")
    assert caught.value.code == "skeleton_holds_no_items"


def test_an_unknown_step_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _read(step="file")
    assert caught.value.code == "bad_step"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol", "joins"])
def test_money_and_join_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _read(**{flag: True})
    assert caught.value.code == flag if flag != "joins" else "does_not_join"
