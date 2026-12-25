"""Tests for runtime visibility observation. Stores nothing.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Moderation
visibility rule and Capability advertisement rule: moderation visibility is
tied to a real logged-in participant. It is not anonymous observation. Node
owners and moderators remain visible in node presence. Ordinary participants
are limited to their current room. Permission checks happen before manifest
delivery. A permission-gated capability is not advertised.

The check does not deliver a manifest, does not store anything, opens no
file, socket, database, or clock, calls no Solana, and returns no balance.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_visibility import ObservationError, check_runtime_visibility


def test_owner_and_moderator_accepted_for_room_and_node():
    for viewer in ("owner", "moderator"):
        for scope in ("room", "node"):
            result = check_runtime_visibility(
                viewer=viewer,
                scope=scope,
                visible=True,
                advertised="permitted",
            )
            assert result == {
                "accepted": True,
                "viewer": viewer,
                "scope": scope,
                "stored": False,
            }


def test_participant_room_accepted_visible_true_and_false():
    for visible in (True, False):
        result = check_runtime_visibility(
            viewer="participant",
            scope="room",
            visible=visible,
            advertised="permitted",
        )
        assert result == {
            "accepted": True,
            "viewer": "participant",
            "scope": "room",
            "stored": False,
        }


def test_anonymous_any_scope():
    for scope in ("room", "node"):
        with pytest.raises(ObservationError) as caught:
            check_runtime_visibility(
                viewer="anonymous",
                scope=scope,
                visible=True,
                advertised="permitted",
            )
        assert caught.value.code == "anonymous_observation"


def test_advertised_gated_for_owner():
    with pytest.raises(ObservationError) as caught:
        check_runtime_visibility(
            viewer="owner",
            scope="room",
            visible=True,
            advertised="gated",
        )
    assert caught.value.code == "not_advertised"


def test_owner_visible_false():
    with pytest.raises(ObservationError) as caught:
        check_runtime_visibility(
            viewer="owner",
            scope="room",
            visible=False,
            advertised="permitted",
        )
    assert caught.value.code == "moderator_hidden"


def test_moderator_visible_false():
    with pytest.raises(ObservationError) as caught:
        check_runtime_visibility(
            viewer="moderator",
            scope="node",
            visible=False,
            advertised="permitted",
        )
    assert caught.value.code == "moderator_hidden"


def test_participant_scope_node():
    with pytest.raises(ObservationError) as caught:
        check_runtime_visibility(
            viewer="participant",
            scope="node",
            visible=True,
            advertised="permitted",
        )
    assert caught.value.code == "room_limited"


def test_viewer_unknown_staff():
    with pytest.raises(ObservationError) as caught:
        check_runtime_visibility(
            viewer="staff",
            scope="room",
            visible=True,
            advertised="permitted",
        )
    assert caught.value.code == "viewer_unknown"


def test_scope_unknown_parcel():
    with pytest.raises(ObservationError) as caught:
        check_runtime_visibility(
            viewer="owner",
            scope="parcel",
            visible=True,
            advertised="permitted",
        )
    assert caught.value.code == "scope_unknown"


def test_advertised_unknown_secret():
    with pytest.raises(ObservationError) as caught:
        check_runtime_visibility(
            viewer="owner",
            scope="room",
            visible=True,
            advertised="secret",
        )
    assert caught.value.code == "advertised_unknown"


def test_viewer_missing_empty_and_none():
    for viewer in ("", None):
        with pytest.raises(ObservationError) as caught:
            check_runtime_visibility(
                viewer=viewer,
                scope="room",
                visible=True,
                advertised="permitted",
            )
        assert caught.value.code == "viewer_missing"


def test_dishonest_claim_visible_one():
    with pytest.raises(ObservationError) as caught:
        check_runtime_visibility(
            viewer="owner",
            scope="room",
            visible=1,
            advertised="permitted",
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_runtime_visibility("owner", "room", True, "permitted")
