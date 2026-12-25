from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

import pytest
from fastapi import HTTPException


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / "src" / rel_path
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
                'display_name = "API Test Node"',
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
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def _route_map(app):
    items = {(tuple(sorted(route.methods)), route.path): route.endpoint for route in app.routes if hasattr(route, "methods")}
    items["__app__"] = app
    return items


def _load_app(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    return _route_map(app), api_mod


def test_move_route_is_registered(tmp_path):
    routes, _api_mod = _load_app(tmp_path)
    assert (("POST",), "/rooms/{room_id}/move") in routes


def test_move_route_calls_apply_move_intent(tmp_path):
    routes, api_mod = _load_app(tmp_path)
    seen: dict = {}

    def stub(**kwargs):
        seen.update(kwargs)
        return {"form": "delta", "x": 1.0, "y": 0.0, "z": 0.0, "accepted": True}

    routes["__app__"].state.runtime.apply_move_intent = stub
    payload = routes[("POST",), "/rooms/{room_id}/move"](
        "room-1",
        api_mod.MoveIntentRequest(
            participant_id="p1",
            identity_id="i1",
            auth_proof="proof",
            form="delta",
            dx=1,
            dy=0,
            dz=0,
        ),
    )
    assert payload["ok"] is True
    assert payload["item"]["accepted"] is True
    assert seen["room_id"] == "room-1"
    assert seen["form"] == "delta"
    assert seen["dx"] == 1


def test_move_route_translates_runtime_error(tmp_path):
    routes, api_mod = _load_app(tmp_path)

    def stub(**_kwargs):
        raise api_mod.SprawlNodeError("intent_missing")

    routes["__app__"].state.runtime.apply_move_intent = stub
    with pytest.raises(HTTPException) as exc:
        routes[("POST",), "/rooms/{room_id}/move"](
            "room-1",
            api_mod.MoveIntentRequest(
                participant_id="p1",
                identity_id="i1",
                auth_proof="proof",
                form="delta",
                dx=1,
                dy=0,
                dz=0,
            ),
        )
    assert "intent_missing" in str(exc.value.detail)
