import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_boundary import (
    ObservationError,
    check_plugin_boundary,
)


def _valid(**overrides):
    payload = {
        "plugin_id": "plugin-1",
        "uses_engine_surface": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_boundary(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_plugin_boundary(**_valid())
    assert result == {
        "kind": "plugin_boundary",
        "readable": True,
        "stored": False,
        "mutates_kernel": False,
        "plugin_id": "plugin-1",
    }


def test_bad_plugin():
    _expect("bad_plugin", plugin_id="")


def test_not_a_plugin():
    _expect("not_a_plugin", uses_engine_surface=False)


def test_core_schema():
    _expect("core_schema", edits_core_schema=True)


def test_persistence():
    _expect("persistence", edits_persistence=True)


def test_hidden_enforcement():
    _expect("hidden_enforcement", hidden_enforcement=True)


def test_envelope():
    _expect("envelope", changes_envelope=True)


def test_core_table():
    _expect("core_table", adds_core_table=True)


def test_custom_route():
    _expect("custom_route", custom_route=True)


def test_hardcoded_client():
    _expect("hardcoded_client", hardcoded_client=True)


def test_private_transport():
    _expect("private_transport", forces_private_transport=True)


def test_kernel_proposal():
    _expect("kernel_proposal", kernel_proposal=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_plugin_boundary("plugin-1", True)
