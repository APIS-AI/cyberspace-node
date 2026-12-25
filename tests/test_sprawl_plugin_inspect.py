"""Inspect is a wider design. The light client does not perform it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_inspect import ObservationError, check_plugin_inspect


def _row(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "bouncer",
        "surface_kind": "room",
        "target": {"room_id": "room-1"},
        "implemented": False,
    }
    payload.update(overrides)
    return payload


def test_a_room_inspect_is_not_implemented() -> None:
    observed = check_plugin_inspect(**_row())
    assert observed == {
        "kind": "plugin_inspect",
        "readable": True,
        "stored": False,
        "joins": False,
        "implemented": False,
        "inspects": False,
        "plugin_id": "bouncer",
        "surface_kind": "room",
        "target_key": "room_id",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize(
    ("surface", "target", "key"),
    (
        ("object", {"object_id": "lamp"}, "object_id"),
        ("permission_surface", {"room_id": "room-1"}, "room_id"),
        ("permission_surface", {"node_id": "node-1"}, "node_id"),
        ("plugin_context", {"plugin_id": "bouncer"}, "plugin_id"),
    ),
)
def test_the_wider_design_names_the_surface(
    surface: str, target: dict[str, str], key: str
) -> None:
    observed = check_plugin_inspect(**_row(surface_kind=surface, target=target))
    assert observed["surface_kind"] == surface
    assert observed["target_key"] == key
    assert observed["implemented"] is False


def test_a_claim_that_inspect_is_implemented_is_unsupported() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_inspect(**_row(implemented=True))
    assert caught.value.code == "unsupported_op"


@pytest.mark.parametrize("surface", ("", "world", "balance", None))
def test_the_surface_is_one_of_the_four(surface: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_inspect(**_row(surface_kind=surface))
    assert caught.value.code == "bad_surface"


@pytest.mark.parametrize(
    "target",
    (
        None,
        {},
        {"room_id": ""},
        {"room_id": "room-1", "object_id": "lamp"},
        {"object_id": "lamp"},
        {"room_id": 1},
    ),
)
def test_the_target_matches_the_surface(target: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_inspect(**_row(target=target))
    assert caught.value.code == "bad_target"


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_inspect(**_row(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("inspects", "does_not_inspect"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_inspect(**_row(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "implemented",
        "inspects",
        "joins",
        "stores",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_inspect(**_row(**{field: claim}))
    assert caught.value.code == field
