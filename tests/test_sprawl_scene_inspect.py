"""Compact scene cards from the runtime's own rows.

protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md sections 10.2 through 10.5.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from test_sprawl_node_runtime import _create_room  # noqa: E402

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_scene_inspect import SceneInspectError, build_scene_card, object_envelope


def test_envelope_keeps_placement_only():
    envelope = object_envelope(
        {
            "object_id": "obj-1",
            "object_kind": "crate",
            "owner_identity_id": "owner-1",
            "position": {"x": 1, "y": 2, "z": 3},
            "interaction_flags": {"blocks_movement": True},
            "state": {"plugin": "secret"},
            "metadata": {"balance": 5},
        }
    )
    assert envelope == {
        "object_id": "obj-1",
        "kind": "crate",
        "owner_ref": "owner-1",
        "position": {"x": 1.0, "y": 2.0, "z": 3.0},
        "interaction_flags": {"blocks_movement": True},
    }
    assert "state" not in envelope
    assert "metadata" not in envelope


def test_plugin_flag_is_refused():
    with pytest.raises(SceneInspectError) as caught:
        object_envelope(
            {
                "object_id": "obj-1",
                "kind": "crate",
                "owner_ref": "owner-1",
                "position": {"x": 0, "y": 0, "z": 0},
                "interaction_flags": {"quest_stage": True},
            }
        )
    assert caught.value.code == "plugin_meaning"


def test_current_room_card_is_bounds_and_count():
    card = build_scene_card(
        card="current_room",
        room={
            "room_id": "room-1",
            "title": "Hall",
            "occupant_count": 2,
            "bounds": {"min_x": 0, "min_y": 0, "min_z": 0, "max_x": 10, "max_y": 8, "max_z": 3},
            "metadata": {"theme": "starter"},
        },
    )
    assert card["count"] == 2
    assert card["compact"] is True
    assert card["bounds"]["max_x"] == 10.0
    assert "metadata" not in card
    assert "theme" not in json.dumps(card)


def test_changed_ids_follow_since():
    card = build_scene_card(
        card="scene_objects",
        since="2026-10-07T00:00:00+00:00",
        objects=[
            {
                "object_id": "obj-1",
                "kind": "crate",
                "owner_ref": "owner-1",
                "position": {"x": 1, "y": 0, "z": 0},
                "updated_at": "2026-10-07T01:00:00+00:00",
            },
            {
                "object_id": "obj-2",
                "kind": "crate",
                "owner_ref": "owner-1",
                "position": {"x": 2, "y": 0, "z": 0},
                "updated_at": "2026-10-06T01:00:00+00:00",
            },
        ],
    )
    assert card["count"] == 2
    assert card["changed"] == ["obj-1"]
    assert "state" not in card["items"][0]


def test_bad_card():
    with pytest.raises(SceneInspectError) as caught:
        build_scene_card(card="raw_dump")
    assert caught.value.code == "bad_card"


def test_a_status_line_stays_on_the_person_who_has_one():
    card = build_scene_card(
        card="participants",
        participants=[
            {
                "participant_id": "a",
                "position": {"x": 1, "y": 2, "z": 3},
                "status": "\u6e96\u5099\u5b8c\u4e86",
            },
            {
                "participant_id": "b",
                "position": {"x": 1, "y": 2, "z": 3},
            },
        ],
    )
    assert card["items"][0]["status"] == "\u6e96\u5099\u5b8c\u4e86"
    assert "status" not in card["items"][1]


def test_a_broken_status_line_is_refused():
    with pytest.raises(SceneInspectError) as caught:
        build_scene_card(
            card="participants",
            participants=[
                {
                    "participant_id": "a",
                    "position": {"x": 1, "y": 2, "z": 3},
                    "status": "one\ntwo",
                }
            ],
        )
    assert caught.value.code == "bad_status"
    with pytest.raises(SceneInspectError) as caught:
        build_scene_card(
            card="participants",
            participants=[
                {
                    "participant_id": "a",
                    "position": {"x": 1, "y": 2, "z": 3},
                    "status": "x" * 33,
                }
            ],
        )
    assert caught.value.code == "bad_status"


def test_movement_card_keeps_the_room_change_record():
    card = build_scene_card(
        card="movement_state",
        movement=[
            {
                "participant_id": "walker-1",
                "position": {"x": 11, "y": 5, "z": 1},
                "transition": {
                    "changed": True,
                    "kind": "ordinary",
                    "prior_room_id": "room-a",
                    "current_room_id": "room-b",
                    "route": [{"room_id": "room-b"}],
                },
            }
        ],
    )
    assert card["items"] == [
        {
            "participant_id": "walker-1",
            "position": {"x": 11.0, "y": 5.0, "z": 1.0},
            "transition": {
                "changed": True,
                "kind": "ordinary",
                "prior_room_id": "room-a",
                "current_room_id": "room-b",
            },
        }
    ]
    with pytest.raises(SceneInspectError) as caught:
        build_scene_card(
            card="movement_state",
            movement=[
                {
                    "participant_id": "walker-1",
                    "position": {"x": 1, "y": 1, "z": 1},
                    "transition": {"changed": True, "kind": "none", "current_room_id": "room-a"},
                }
            ],
        )
    assert caught.value.code == "bad_movement"


def test_portals_card_keeps_portal_id():
    card = build_scene_card(
        card="portals",
        portals=[
            {
                "portal_pair_id": "pair-1",
                "open": True,
                "active": True,
                "ends": [
                    {"portal_id": "part-a", "room_id": "room-1", "placed": True},
                    {"portal_id": "part-b", "room_id": "room-2", "placed": False},
                ],
            }
        ],
    )
    assert [end["portal_id"] for end in card["items"][0]["ends"]] == ["part-a", "part-b"]

    with pytest.raises(SceneInspectError) as caught:
        build_scene_card(
            card="portals",
            portals=[
                {
                    "portal_pair_id": "pair-1",
                    "ends": [{"room_id": "room-1", "placed": True}],
                }
            ],
        )
    assert caught.value.code == "bad_portals"

    with pytest.raises(SceneInspectError) as caught:
        build_scene_card(
            card="portals",
            portals=[
                {
                    "portal_pair_id": "pair-1",
                    "ends": [{"portal_id": "  ", "room_id": "room-1", "placed": True}],
                }
            ],
        )
    assert caught.value.code == "bad_portals"


def _load_module(name: str, rel_path: str):
    path = NODE_DIR / "src" / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_config(tmp_path: Path) -> Path:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        "\n".join(
            [
                "[node]",
                'node_id = "11111111-1111-1111-1111-111111111111"',
                'display_name = "Test Node"',
                'description = "test"',
                'endpoint = "ws://127.0.0.1:9001"',
                'anonymity_policy = "allowed"',
                'public_access_mode = "direct"',
                'relay_mode = "none"',
                "headless = true",
                "",
                "[storage]",
                'sprawl_home = "./sprawl_home"',
                'registry_db = "registry/registry.sqlite"',
                'runtime_db = "runtime/runtime.sqlite"',
                'logs_dir = "logs"',
                'rooms_dir = "rooms"',
                "",
                "[keys]",
                'node_private_key = "keys/node.key"',
                'node_public_key = "keys/node.pub"',
                "",
                "[logging]",
                "archive_completed_rooms = true",
                "log_public_chat = true",
                "log_private_dm_bodies = false",
                "",
                "[capabilities]",
                "room_relay = true",
                "artifact_store = true",
                "directory_advertise = true",
                "",
                "[registry]",
                'mode = "local_only"',
                'canonical_registry_url = "http://127.0.0.1:9002"',
                'owner_identity_id = ""',
                "",
                "[rate_limit]",
                "per_minute = 120",
                "window_seconds = 60",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return config_path


def test_runtime_current_room_card_omits_metadata(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    room_id = _create_room(runtime, 
        title="Topology Room",
        min_x=20,
        min_y=-4,
        min_z=0,
        max_x=37,
        max_y=9,
        max_z=6,
        metadata={"theme": "starter-town"},
    )
    world = runtime.inspect_scene_card(card="world")
    assert world["compact"] is True
    assert world["count"] == len(runtime.list_rooms())
    assert "balance" not in str(world["summary"])
    card = runtime.inspect_scene_card(card="current_room", room_id=room_id)
    assert card["room_id"] == room_id
    assert card["bounds"]["min_x"] == 20.0
    assert card["count"] == 0
    rendered = json.dumps(card)
    assert "theme" not in rendered
    assert "starter-town" not in rendered
    assert "metadata" not in card
