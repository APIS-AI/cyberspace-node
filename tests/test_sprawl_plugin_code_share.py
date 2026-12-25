"""Owned plugin code may sit in a room artifact. A collaborator is explicit."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_code_share import ObservationError, check_plugin_code_share


def _share(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "owner_id": "mina",
        "room_id": "workshop",
        "artifact_id": "lamp-src",
        "placer_role": "owner",
        "placer_id": "mina",
        "collaborator_id": "kip",
        "inspector": "human",
        "permission": "read",
        "source_bundle": True,
        "owned": True,
        "ordinary_artifact": True,
        "single_writer": True,
        "many_collaborators": True,
        "other_writer": False,
    }
    payload.update(overrides)
    return payload


def test_an_owner_places_a_bundle_a_human_may_read() -> None:
    observed = check_plugin_code_share(**_share())
    assert observed["kind"] == "plugin_code_share"
    assert observed["plugin_id"] == "lamp"
    assert observed["owner_id"] == "mina"
    assert observed["room_id"] == "workshop"
    assert observed["artifact_id"] == "lamp-src"
    assert observed["placer_role"] == "owner"
    assert observed["placer_id"] == "mina"
    assert observed["author_id"] is None
    assert observed["collaborator_id"] == "kip"
    assert observed["inspector"] == "human"
    assert observed["permission"] == "read"
    assert observed["source_bundle"] is True
    assert observed["owned"] is True
    assert observed["made_public"] is False
    assert observed["unowned"] is False
    assert observed["ordinary_artifact"] is True
    assert observed["single_writer"] is True
    assert observed["many_collaborators"] is True
    assert observed["other_writer"] is False
    assert observed["presence_implies_permission"] is False
    assert observed["copies_private_store"] is False
    assert observed["places"] is False
    assert observed["locks"] is False
    assert observed["stored"] is False
    assert observed["joins"] is False
    assert observed["installs"] is False
    assert observed["holds_sol"] is False


def test_an_author_places_the_bundle_and_an_agent_may_read() -> None:
    observed = check_plugin_code_share(
        **_share(
            placer_role="author",
            placer_id="ada",
            author_id="ada",
            inspector="agent",
        )
    )
    assert observed["placer_role"] == "author"
    assert observed["placer_id"] == "ada"
    assert observed["author_id"] == "ada"
    assert observed["owner_id"] == "mina"
    assert observed["owned"] is True
    assert observed["inspector"] == "agent"
    assert observed["made_public"] is False


def test_the_owner_may_place_as_the_author() -> None:
    observed = check_plugin_code_share(
        **_share(placer_role="author", placer_id="mina", author_id="mina")
    )
    assert observed["author_id"] == "mina"
    assert observed["owner_id"] == "mina"
    assert observed["owned"] is True


@pytest.mark.parametrize("permission", ("write", "lock"))
def test_write_and_lock_are_explicit_and_single(permission: str) -> None:
    observed = check_plugin_code_share(**_share(permission=permission, other_writer=False))
    assert observed["permission"] == permission
    assert observed["single_writer"] is True
    assert observed["other_writer"] is False
    assert observed["locks"] is False


def test_many_collaborators_may_read_while_one_writer_holds_the_lock() -> None:
    observed = check_plugin_code_share(
        **_share(permission="read", many_collaborators=True, other_writer=True)
    )
    assert observed["permission"] == "read"
    assert observed["many_collaborators"] is True
    assert observed["other_writer"] is True
    assert observed["single_writer"] is True


def test_a_single_collaborator_may_read() -> None:
    observed = check_plugin_code_share(**_share(many_collaborators=False))
    assert observed["many_collaborators"] is False
    assert observed["permission"] == "read"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("plugin_id", "plugin_id_missing"),
        ("owner_id", "owner_id_missing"),
        ("room_id", "room_id_missing"),
        ("artifact_id", "artifact_id_missing"),
        ("placer_id", "placer_id_missing"),
        ("collaborator_id", "collaborator_id_missing"),
    ),
)
@pytest.mark.parametrize("blank", ("", None))
def test_an_id_is_present(field: str, code: str, blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(**{field: blank}))
    assert caught.value.code == code


@pytest.mark.parametrize("role", ("user", "plugin", "collaborator", ""))
def test_the_placer_is_the_owner_or_the_author(role: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(placer_role=role))
    assert caught.value.code == "bad_role"


@pytest.mark.parametrize("permission", ("edit", "admin", "share", "owner", ""))
def test_the_permission_is_read_write_or_lock(permission: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(permission=permission))
    assert caught.value.code == "bad_permission"


@pytest.mark.parametrize("inspector", ("client", "node", "plugin", ""))
def test_the_inspector_is_a_human_or_an_agent(inspector: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(inspector=inspector))
    assert caught.value.code == "bad_inspector"


def test_an_author_place_names_the_author() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(placer_role="author", placer_id="ada"))
    assert caught.value.code == "author_missing"


def test_an_owner_place_does_not_name_a_second_author() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(author_id="ada"))
    assert caught.value.code == "author_not_on_this_place"


def test_the_owner_role_is_that_owner() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(placer_id="ada"))
    assert caught.value.code == "not_the_placer"


def test_the_author_role_is_that_author() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(
            **_share(placer_role="author", placer_id="mina", author_id="ada")
        )
    assert caught.value.code == "not_the_placer"


def test_the_owner_is_not_listed_as_the_collaborator() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(collaborator_id="mina"))
    assert caught.value.code == "owner_already"


def test_placing_the_bundle_is_not_the_collaborator_permission() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(
            **_share(
                placer_role="author",
                placer_id="ada",
                author_id="ada",
                collaborator_id="ada",
            )
        )
    assert caught.value.code == "not_a_collaborator"


def test_the_share_is_the_source_bundle() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(source_bundle=False))
    assert caught.value.code == "not_the_bundle"


def test_the_plugin_stays_owned() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(owned=False))
    assert caught.value.code == "not_owned"


def test_sharing_does_not_make_the_plugin_public() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(made_public=True))
    assert caught.value.code == "made_public"


def test_sharing_does_not_drop_the_owner() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(unowned=True))
    assert caught.value.code == "unowned"


def test_the_share_uses_an_ordinary_artifact() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(ordinary_artifact=False))
    assert caught.value.code == "ordinary_artifact"


def test_the_lock_stays_single_writer() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(single_writer=False))
    assert caught.value.code == "single_writer"


@pytest.mark.parametrize("permission", ("write", "lock"))
def test_a_second_writer_is_refused(permission: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(permission=permission, other_writer=True))
    assert caught.value.code == "single_writer"


def test_room_presence_does_not_grant_the_permission() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(presence_implies_permission=True))
    assert caught.value.code == "presence_not_permission"


def test_the_share_does_not_take_the_private_store() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(copies_private_store=True))
    assert caught.value.code == "store_stays"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("places", "does_not_place"),
        ("locks", "does_not_lock"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "source_bundle",
        "owned",
        "ordinary_artifact",
        "single_writer",
        "many_collaborators",
        "other_writer",
        "presence_implies_permission",
        "made_public",
        "unowned",
        "copies_private_store",
        "places",
        "locks",
    ),
)
def test_a_claim_has_to_be_a_bool(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_code_share(**_share(**{field: "yes"}))
    assert caught.value.code == field
