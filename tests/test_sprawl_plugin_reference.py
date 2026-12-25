"""The reference browser is one rendering. This check does not draw it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_reference import ObservationError, check_plugin_reference


def _view(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "controls": "metadata",
        "action_path": "inspect_execute",
        "works_without_browser": True,
    }
    payload.update(overrides)
    return payload


def test_the_browser_is_one_rendering() -> None:
    observed = check_plugin_reference(**_view())
    assert observed == {
        "kind": "plugin_reference",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "renders": False,
        "plugin_id": "lamp",
        "controls": "metadata",
        "action_path": "inspect_execute",
        "browser_role": "one_rendering",
        "convenience_view": False,
        "works_without_browser": True,
        "only_place": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_a_convenience_view_is_still_not_the_only_place() -> None:
    observed = check_plugin_reference(**_view(convenience_view=True))
    assert observed["convenience_view"] is True
    assert observed["browser_role"] == "one_rendering"
    assert observed["works_without_browser"] is True
    assert observed["only_place"] is False
    assert observed["renders"] is False


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


def test_a_plugin_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize("controls", ("client", "ui", "schema", ""))
def test_controls_are_declared_in_metadata(controls: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(controls=controls))
    assert caught.value.code == "bad_controls"


def test_controls_are_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(controls=None))
    assert caught.value.code == "bad_controls"


@pytest.mark.parametrize("controls", ("browser", "html"))
def test_browser_controls_are_not_the_only_place(controls: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(controls=controls))
    assert caught.value.code == "browser_only"


def test_hardcoded_controls_are_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(controls="hardcoded"))
    assert caught.value.code == "hardcoded_client"


@pytest.mark.parametrize("path", ("inspect", "execute", "generic", "route", ""))
def test_the_path_is_inspect_and_execute(path: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(action_path=path))
    assert caught.value.code == "bad_path"


def test_a_path_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(action_path=None))
    assert caught.value.code == "bad_path"


def test_a_custom_route_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(action_path="custom_route"))
    assert caught.value.code == "custom_route"


def test_a_browser_path_is_not_the_only_place() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(action_path="browser"))
    assert caught.value.code == "browser_only"


def test_the_plugin_works_without_the_browser() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(works_without_browser=False))
    assert caught.value.code == "browser_only"


def test_the_browser_is_not_the_only_place() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(only_place=True))
    assert caught.value.code == "only_place"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("renders", "does_not_render"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "works_without_browser",
        "convenience_view",
        "only_place",
        "renders",
        "joins",
        "installs",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_reference(**_view(**{field: claim}))
    assert caught.value.code == field
