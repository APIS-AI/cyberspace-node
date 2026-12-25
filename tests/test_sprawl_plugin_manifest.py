"""A manifest can be discovered. A dependency is the host's to resolve."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_manifest import ObservationError, check_plugin_manifest


def _manifest(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "plugin_type": "object",
        "display_name": "Lamp",
        "creator_display_name": "Mina",
        "version": "1",
        "required": False,
        "permissions_declared": True,
        "features_declared": True,
        "metadata_declared": True,
    }
    payload.update(overrides)
    return payload


def _dependency(**overrides: object) -> dict[str, object]:
    payload = _manifest(
        dependency_kind="required",
        dependency_id="switch",
        surface="objects",
        dependency_declared=True,
        host_resolves=True,
        presence=True,
        ordering=True,
        same_pipes=True,
    )
    payload.update(overrides)
    return payload


def _actions(**overrides: object) -> dict[str, object]:
    payload = _manifest(
        exposes_actions=True,
        control_schema=True,
        action_ids=True,
        parameter_schema=True,
        availability_defaults=True,
    )
    payload.update(overrides)
    return payload


def test_a_manifest_names_the_plugin() -> None:
    observed = check_plugin_manifest(**_manifest(required=True))
    assert observed["kind"] == "plugin_manifest"
    assert observed["readable"] is True
    assert observed["stored"] is False
    assert observed["joins"] is False
    assert observed["installs"] is False
    assert observed["resolves"] is False
    assert observed["grants"] is False
    assert observed["plugin_id"] == "lamp"
    assert observed["plugin_type"] == "object"
    assert observed["display_name"] == "Lamp"
    assert observed["creator_display_name"] == "Mina"
    assert observed["version"] == "1"
    assert observed["required"] is True
    assert observed["permissions_declared"] is True
    assert observed["features_declared"] is True
    assert observed["metadata_declared"] is True
    assert observed["dependency_kind"] == "none"
    assert observed["dependency_id"] is None
    assert observed["surface"] is None
    assert observed["dependency_declared"] is False
    assert observed["host_resolves"] is False
    assert observed["presence"] is False
    assert observed["ordering"] is False
    assert observed["same_pipes"] is False
    assert observed["privileged"] is False
    assert observed["reads_private"] is False
    assert observed["imports_private"] is False
    assert observed["side_channel"] is False
    assert observed["trust_exemption"] is False
    assert observed["exposes_actions"] is False
    assert observed["control_schema"] is False
    assert observed["action_ids"] is False
    assert observed["parameter_schema"] is False
    assert observed["availability_defaults"] is False
    assert observed["ui_hints"] is False
    assert observed["holds_sol"] is False
    assert observed["writes_balance"] is False
    assert observed["routes_sol"] is False


def test_a_plugin_may_be_optional() -> None:
    observed = check_plugin_manifest(**_manifest(required=False))
    assert observed["required"] is False


def test_a_required_dependency_is_presence_and_order() -> None:
    observed = check_plugin_manifest(**_dependency())
    assert observed["dependency_kind"] == "required"
    assert observed["dependency_id"] == "switch"
    assert observed["surface"] == "objects"
    assert observed["dependency_declared"] is True
    assert observed["host_resolves"] is True
    assert observed["presence"] is True
    assert observed["ordering"] is True
    assert observed["same_pipes"] is True
    assert observed["privileged"] is False
    assert observed["resolves"] is False


@pytest.mark.parametrize("surface", ("channels", "messages", "manifests", "controls"))
def test_a_dependency_names_a_declared_surface(surface: str) -> None:
    observed = check_plugin_manifest(**_dependency(surface=surface))
    assert observed["surface"] == surface
    assert observed["same_pipes"] is True


def test_an_optional_dependency_is_not_required_presence() -> None:
    observed = check_plugin_manifest(
        **_dependency(dependency_kind="optional", presence=False)
    )
    assert observed["dependency_kind"] == "optional"
    assert observed["presence"] is False
    assert observed["ordering"] is True
    assert observed["host_resolves"] is True
    assert observed["dependency_declared"] is True


def test_object_actions_declare_their_schema() -> None:
    observed = check_plugin_manifest(**_actions(ui_hints=True))
    assert observed["exposes_actions"] is True
    assert observed["control_schema"] is True
    assert observed["action_ids"] is True
    assert observed["parameter_schema"] is True
    assert observed["availability_defaults"] is True
    assert observed["ui_hints"] is True
    assert observed["grants"] is False


def test_ui_hints_are_optional() -> None:
    observed = check_plugin_manifest(**_actions(ui_hints=False))
    assert observed["exposes_actions"] is True
    assert observed["ui_hints"] is False


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_manifest(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("plugin_type", "plugin_type_missing"),
        ("display_name", "display_name_missing"),
        ("creator_display_name", "creator_display_name_missing"),
        ("version", "version_missing"),
    ),
)
@pytest.mark.parametrize("blank", ("", None))
def test_a_minimum_field_is_present(field: str, code: str, blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_manifest(**{field: blank}))
    assert caught.value.code == code


def test_a_text_field_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_manifest(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("permissions_declared", "permissions_missing"),
        ("features_declared", "features_missing"),
        ("metadata_declared", "metadata_missing"),
    ),
)
def test_the_discovery_fields_are_declared(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_manifest(**{field: False}))
    assert caught.value.code == code


@pytest.mark.parametrize("kind", ("plugin", "depends", "required_optional", ""))
def test_the_dependency_kind_is_named(kind: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_manifest(dependency_kind=kind))
    assert caught.value.code == "bad_dependency"


def test_a_manifest_with_no_dependency_does_not_name_one() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_manifest(dependency_id="switch"))
    assert caught.value.code == "no_dependency"


def test_a_required_dependency_names_the_other_plugin() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(dependency_id=None))
    assert caught.value.code == "dependency_id_missing"


def test_a_plugin_does_not_depend_on_itself() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(dependency_id="lamp"))
    assert caught.value.code == "depends_on_self"


@pytest.mark.parametrize("surface", ("room", "pipes", "private", ""))
def test_the_surface_is_a_declared_engine_surface(surface: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(surface=surface))
    assert caught.value.code == "bad_surface"


def test_a_dependency_is_declared() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(dependency_declared=False))
    assert caught.value.code == "not_declared"


def test_the_host_resolves_a_dependency() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(host_resolves=False))
    assert caught.value.code == "host_resolves"


def test_a_required_dependency_requires_presence() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(presence=False))
    assert caught.value.code == "presence"


def test_an_optional_dependency_is_not_required_to_be_present() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(dependency_kind="optional", presence=True))
    assert caught.value.code == "optional_presence"


def test_a_dependency_names_order() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(ordering=False))
    assert caught.value.code == "ordering"


def test_a_dependency_uses_the_same_pipes() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(same_pipes=False))
    assert caught.value.code == "same_pipes"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("privileged", "privileged"),
        ("reads_private", "private_files"),
        ("imports_private", "private_import"),
        ("side_channel", "side_channel"),
        ("trust_exemption", "trust_exemption"),
    ),
)
def test_a_dependency_is_not_a_private_path(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_dependency(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("control_schema", "control_schema"),
        ("action_ids", "action_ids"),
        ("parameter_schema", "parameter_schema"),
        ("availability_defaults", "availability"),
    ),
)
def test_object_actions_name_the_schema(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_actions(**{field: False}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "control_schema",
        "action_ids",
        "parameter_schema",
        "availability_defaults",
        "ui_hints",
    ),
)
def test_a_schema_without_actions_is_refused(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_manifest(**{field: True}))
    assert caught.value.code == "no_actions"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("resolves", "does_not_resolve"),
        ("grants", "does_not_grant"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_manifest(**_manifest(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "required",
        "permissions_declared",
        "features_declared",
        "metadata_declared",
        "dependency_declared",
        "host_resolves",
        "presence",
        "ordering",
        "privileged",
        "reads_private",
        "imports_private",
        "side_channel",
        "trust_exemption",
        "same_pipes",
        "exposes_actions",
        "control_schema",
        "action_ids",
        "parameter_schema",
        "availability_defaults",
        "ui_hints",
        "resolves",
        "grants",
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
        check_plugin_manifest(**_manifest(**{field: claim}))
    assert caught.value.code == field
