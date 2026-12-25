"""The reference bridge is subprocess stdio. This check does not open it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_bridge import ObservationError, check_plugin_bridge


def _row(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "bouncer",
        "path": "subprocess_stdio",
        "isolated": True,
        "json_envelopes": True,
        "narrow": True,
        "host_owns": True,
        "plugin_owns": True,
    }
    payload.update(overrides)
    return payload


def test_the_reference_bridge_starts_no_process() -> None:
    observed = check_plugin_bridge(**_row())
    assert observed == {
        "kind": "plugin_bridge",
        "readable": True,
        "stored": False,
        "joins": False,
        "opens": False,
        "plugin_id": "bouncer",
        "path": "subprocess_stdio",
        "isolated": True,
        "json_envelopes": True,
        "narrow": True,
        "host_owns": True,
        "plugin_owns": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize("path", ("", "socket", "plugin_specific", None))
def test_the_path_is_subprocess_stdio(path: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(path=path))
    assert caught.value.code == "bad_path"


def test_the_process_is_isolated() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(isolated=False))
    assert caught.value.code == "not_isolated"


def test_the_envelopes_are_json() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(json_envelopes=False))
    assert caught.value.code == "not_json"


def test_the_bridge_is_narrow() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(narrow=False))
    assert caught.value.code == "not_narrow"


def test_the_host_owns_the_bridge() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(host_owns=False))
    assert caught.value.code == "host_owns"


def test_the_plugin_owns_its_logic() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(plugin_owns=False))
    assert caught.value.code == "plugin_owns"


@pytest.mark.parametrize(
    "field",
    ("plugin_creates_sandbox", "plugin_gates", "plugin_routes", "plugin_executes"),
)
def test_the_plugin_does_not_take_a_host_duty(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(**{field: True}))
    assert caught.value.code == "host_owns"


@pytest.mark.parametrize("field", ("host_owns_logic", "host_owns_state"))
def test_the_host_does_not_take_plugin_logic(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(**{field: True}))
    assert caught.value.code == "plugin_owns"


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("opens", "does_not_open"),
        ("joins", "does_not_join"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "isolated",
        "json_envelopes",
        "narrow",
        "host_owns",
        "plugin_owns",
        "opens",
        "plugin_creates_sandbox",
        "plugin_gates",
        "plugin_routes",
        "plugin_executes",
        "host_owns_logic",
        "host_owns_state",
        "joins",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_bridge(**_row(**{field: claim}))
    assert caught.value.code == field
