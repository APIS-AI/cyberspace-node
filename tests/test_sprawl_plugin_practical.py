"""Early V3 prefers a room or object plugin. This check does not install it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_practical import ObservationError, check_plugin_practical


def _path(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "scope": "room",
        "room_id": "workshop",
        "store": "plugin_sqlite",
        "action_path": "inspect_execute",
        "manifest": "explicit",
        "early_v3": True,
    }
    payload.update(overrides)
    return payload


def test_a_room_plugin_is_the_early_path() -> None:
    observed = check_plugin_practical(**_path())
    assert observed == {
        "kind": "plugin_practical",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "edits": False,
        "plugin_id": "lamp",
        "scope": "room",
        "room_id": "workshop",
        "object_id": None,
        "store": "plugin_sqlite",
        "action_path": "inspect_execute",
        "manifest": "explicit",
        "early_v3": True,
        "core_schema_edit": False,
        "custom_route": False,
        "implied_behavior": False,
        "freezes_later": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_an_object_plugin_is_the_same_path() -> None:
    observed = check_plugin_practical(
        **_path(scope="object", room_id=None, object_id="lamp-1")
    )
    assert observed["scope"] == "object"
    assert observed["object_id"] == "lamp-1"
    assert observed["room_id"] is None
    assert observed["store"] == "plugin_sqlite"
    assert observed["action_path"] == "inspect_execute"
    assert observed["manifest"] == "explicit"
    assert observed["early_v3"] is True
    assert observed["installs"] is False
    assert observed["edits"] is False


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


def test_a_plugin_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize("scope", ("node", "kernel", "core", "global", "rooms", "objects", "Room", ""))
def test_the_scope_is_a_room_or_an_object(scope: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(scope=scope))
    assert caught.value.code == "bad_scope"


def test_a_scope_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(scope=None))
    assert caught.value.code == "bad_scope"


@pytest.mark.parametrize("blank", ("", None))
def test_a_room_scope_names_the_room(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(room_id=blank))
    assert caught.value.code == "room_id_missing"


def test_a_room_scope_does_not_also_name_an_object() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(object_id="lamp-1"))
    assert caught.value.code == "one_scope"


@pytest.mark.parametrize("blank", ("", None))
def test_an_object_scope_names_the_object(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(scope="object", room_id=None, object_id=blank))
    assert caught.value.code == "object_id_missing"


def test_an_object_scope_does_not_also_name_a_room() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(scope="object", room_id="workshop", object_id="lamp-1"))
    assert caught.value.code == "one_scope"


@pytest.mark.parametrize("store", ("sqlite", "core", "core_table", "plugin", ""))
def test_the_store_is_plugin_sqlite(store: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(store=store))
    assert caught.value.code == "bad_store"


def test_a_core_schema_store_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(store="core_schema"))
    assert caught.value.code == "core_schema"


def test_a_core_schema_edit_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(core_schema_edit=True))
    assert caught.value.code == "core_schema"


@pytest.mark.parametrize("path", ("inspect", "execute", "generic", "route", ""))
def test_the_path_is_inspect_and_execute(path: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(action_path=path))
    assert caught.value.code == "bad_path"


def test_a_custom_route_path_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(action_path="custom_route"))
    assert caught.value.code == "custom_route"


def test_a_custom_route_flag_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(custom_route=True))
    assert caught.value.code == "custom_route"


@pytest.mark.parametrize("manifest", ("manifest", "declared", "plugin", ""))
def test_the_manifest_is_explicit(manifest: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(manifest=manifest))
    assert caught.value.code == "bad_manifest"


def test_an_implied_manifest_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(manifest="implied"))
    assert caught.value.code == "implied"


def test_implied_behavior_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(implied_behavior=True))
    assert caught.value.code == "implied"


def test_this_is_still_the_early_path() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(early_v3=False))
    assert caught.value.code == "still_early"


def test_the_preference_does_not_freeze_a_later_rule() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(freezes_later=True))
    assert caught.value.code == "does_not_freeze"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("edits", "does_not_edit"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_practical(**_path(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "early_v3",
        "core_schema_edit",
        "custom_route",
        "implied_behavior",
        "freezes_later",
        "edits",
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
        check_plugin_practical(**_path(**{field: claim}))
    assert caught.value.code == field
