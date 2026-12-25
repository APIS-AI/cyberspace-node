"""An artifact list is a claim. This check does not list them."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_artifact_list import ObservationError, check_plugin_artifact_list


def test_a_parcel_list_does_not_return_items():
    observed = check_plugin_artifact_list(parcel_id="  parcel-1  ")
    assert observed == {
        "kind": "plugin_artifact_list",
        "readable": True,
        "stored": False,
        "listed": False,
        "reads_document": False,
        "returns_path": False,
        "delegable": False,
        "joins": False,
        "action_id": "artifacts.list",
        "permission_id": "datapipes.artifacts.read",
        "scope": "session",
        "parcel_id": "parcel-1",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize("parcel_id", ("", "   ", None, 1))
def test_an_empty_parcel_is_scope_mismatch(parcel_id):
    with pytest.raises(ObservationError) as caught:
        check_plugin_artifact_list(parcel_id=parcel_id)
    assert caught.value.code == "scope_mismatch"


@pytest.mark.parametrize(
    "flag,code",
    (
        ("reads_document", "reads_document"),
        ("returns_path", "returns_path"),
        ("lists", "does_not_list"),
        ("delegates", "not_delegable"),
        ("joins", "does_not_join"),
        ("holds_sol", "holds_sol"),
    ),
)
def test_the_list_does_not_read_or_return_a_path(flag, code):
    with pytest.raises(ObservationError) as caught:
        check_plugin_artifact_list(parcel_id="parcel-1", **{flag: True})
    assert caught.value.code == code
