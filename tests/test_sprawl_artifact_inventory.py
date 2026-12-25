from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import uuid

import pytest

from test_sprawl_node_runtime import _create_room  # noqa: E402
from fastapi import HTTPException


REPO_ROOT = Path(__file__).resolve().parents[1]
OWNER_ID = "00000000-0000-0000-0000-0000000000d1"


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
                "",
                "[registry]",
                'mode = "local_only"',
                'canonical_registry_url = "http://127.0.0.1:9002"',
                f'owner_identity_id = "{OWNER_ID}"',
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def _login(runtime, identity_id: str, binding: str) -> str:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding=binding,
        session_binding_kind="test_session",
    )
    completed = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=challenge_signature(runtime, identity_id, issued["challenge"]),
    )
    return f"{completed['login_id']}:{completed['session_token']}:{uuid.uuid4()}"


def _runtime(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    runtime.ensure_identity(identity_id=OWNER_ID, display_name="Node Owner")
    return runtime_mod, runtime


def _parcel(runtime, *, parcel_id: str, title: str, edges: tuple[float, float, float, float] | None = None):
    payload = {
        "identity_id": OWNER_ID,
        "participant_id": "owner-1",
        "auth_proof": _login(runtime, OWNER_ID, f"owner-parcel-{parcel_id}"),
        "title": title,
        "parcel_id": parcel_id,
    }
    if edges is not None:
        payload["min_x"], payload["min_y"], payload["max_x"], payload["max_y"] = edges
    return runtime.register_parcel(**payload)


def _artifact(runtime, *, identity_id: str, participant_id: str, parcel_id: str, title: str) -> str:
    return runtime.register_artifact(
        scope="parcel",
        parcel_id=parcel_id,
        created_by_identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, identity_id, f"{participant_id}-file-{title}"),
        artifact_kind="document",
        title=title,
        content_hash=f"hash-{title}",
        relative_path=f"{title}.md",
    )


def _titles(runtime, *, identity_id: str, participant_id: str, parcel_id: str) -> list[str]:
    items = runtime.list_parcel_artifacts(
        parcel_id=parcel_id,
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, identity_id, f"{participant_id}-list-{parcel_id}-{uuid.uuid4()}"),
    )
    return [item["title"] for item in items]


def _inventory(runtime, identity_id: str, participant_id: str) -> list[dict]:
    return runtime.list_owner_inventory(
        identity_id=identity_id,
        participant_id=participant_id,
        auth_proof=_login(runtime, identity_id, f"{participant_id}-inventory-{uuid.uuid4()}"),
    )


def test_taking_an_artifact_puts_an_inventory_object_in_the_takers_hands(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    reader_id = runtime.ensure_identity(display_name="Reader")
    _parcel(runtime, parcel_id="club", title="Club", edges=(20, 20, 40, 40))
    schedule_id = _artifact(
        runtime,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        parcel_id="club",
        title="DJ Schedule",
    )
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-take"),
        action="take",
        subject_kind="identity",
        subject_id=reader_id,
        artifact_id=schedule_id,
    )
    taken = runtime.take_artifact(
        artifact_id=schedule_id,
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-take"),
    )
    assert taken["removed"] is True
    assert taken["artifact_id"] == schedule_id
    assert taken["parcel_id"] == "club"
    held = _inventory(runtime, reader_id, "reader-1")
    assert len(held) == 1
    assert held[0]["object_id"] == taken["inventory_object_id"]
    assert held[0]["object_kind"] == "artifact"
    assert held[0]["room_id"] is None
    assert held[0]["location_type"] == "owner_inventory"
    assert held[0]["location_ref"] == reader_id
    assert held[0]["owner_identity_id"] == reader_id
    assert held[0]["metadata"]["source_artifact_id"] == schedule_id
    assert held[0]["metadata"]["artifact_id"] == schedule_id
    assert held[0]["metadata"]["placed_by_identity_id"] == OWNER_ID
    assert held[0]["metadata"]["intake_reason"] == "taken"
    assert held[0]["metadata"]["copyable"] is False
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club") == []
    assert _inventory(runtime, OWNER_ID, "owner-1") == []
    with pytest.raises(runtime_mod.ArtifactNotFoundError):
        runtime.take_artifact(
            artifact_id=schedule_id,
            identity_id=reader_id,
            participant_id="reader-1",
            auth_proof=_login(runtime, reader_id, "reader-take-again"),
        )


def test_edge_change_clears_parcel_artifacts_into_the_placers_inventory(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    member_id = runtime.ensure_identity(display_name="Member")
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-create"),
        action="create",
        subject_kind="identity",
        subject_id=member_id,
    )
    _parcel(runtime, parcel_id="club", title="Club", edges=(20, 20, 40, 40))
    _parcel(runtime, parcel_id="yard", title="Yard", edges=(50, 20, 70, 40))
    rules_id = runtime.register_artifact(
        scope="node",
        created_by_identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-rules"),
        artifact_kind="document",
        title="Node Rules",
    )
    room_id = _create_room(runtime, title="Booth")
    runtime.join_room(
        room_id=room_id,
        participant_id="owner-1",
        identity_id=OWNER_ID,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, OWNER_ID, "owner-join-booth"),
    )
    room_doc = runtime.register_artifact(
        room_id=room_id,
        created_by_identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-room-doc"),
        artifact_kind="document",
        title="Booth Note",
    )
    owner_doc = _artifact(
        runtime,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        parcel_id="club",
        title="House Rules",
    )
    member_doc = _artifact(
        runtime,
        identity_id=member_id,
        participant_id="member-1",
        parcel_id="club",
        title="Friday",
    )
    yard_doc = _artifact(
        runtime,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        parcel_id="yard",
        title="Yard Hours",
    )

    same = runtime.update_parcel_edges(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-same-edges"),
        parcel_id="club",
        min_x=20,
        min_y=20,
        max_x=40,
        max_y=40,
    )
    assert same["cleared_artifacts"] == []
    assert same["edges"] == {"min_x": 20.0, "min_y": 20.0, "max_x": 40.0, "max_y": 40.0}
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club") == [
        "House Rules",
        "Friday",
    ]

    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_edges_overlap:yard"):
        runtime.update_parcel_edges(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-overlap"),
            parcel_id="club",
            min_x=60,
            min_y=20,
            max_x=80,
            max_y=40,
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_outside_node"):
        runtime.update_parcel_edges(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-outside"),
            parcel_id="club",
            min_x=-5,
            min_y=20,
            max_x=30,
            max_y=40,
        )
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club") == [
        "House Rules",
        "Friday",
    ]
    assert _inventory(runtime, OWNER_ID, "owner-1") == []
    assert _inventory(runtime, member_id, "member-1") == []

    moved = runtime.update_parcel_edges(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-move-edges"),
        parcel_id="club",
        min_x=80,
        min_y=80,
        max_x=100,
        max_y=110,
    )
    assert moved["edges"] == {"min_x": 80.0, "min_y": 80.0, "max_x": 100.0, "max_y": 110.0}
    assert [item["artifact_id"] for item in moved["cleared_artifacts"]] == [owner_doc, member_doc]
    assert [item["owner_identity_id"] for item in moved["cleared_artifacts"]] == [OWNER_ID, member_id]
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club") == []
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="yard") == ["Yard Hours"]
    owner_held = _inventory(runtime, OWNER_ID, "owner-1")
    member_held = _inventory(runtime, member_id, "member-1")
    assert [item["display_name"] for item in owner_held] == ["House Rules"]
    assert owner_held[0]["metadata"]["intake_reason"] == "parcel_edges"
    assert owner_held[0]["metadata"]["placed_by_identity_id"] == OWNER_ID
    assert owner_held[0]["location_type"] == "owner_inventory"
    assert [item["display_name"] for item in member_held] == ["Friday"]
    assert member_held[0]["owner_identity_id"] == member_id
    assert runtime.read_artifact(
        artifact_id=rules_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-rules-still"),
    )["scope"] == "node"
    assert runtime.read_artifact(
        artifact_id=room_doc,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-room-still"),
    )["room_id"] == room_id
    assert yard_doc


def test_parcel_links_to_its_registry_node(tmp_path, monkeypatch):
    _, runtime = _runtime(tmp_path)
    try:
        monkeypatch.setattr(runtime, "_registry_backed_enabled", lambda: True)
        monkeypatch.setattr(runtime, "_registry_request", lambda *a, **kw: None)
        parcel = _parcel(runtime, parcel_id="garden", title="Garden")
        assert parcel["node_ref"] == {
            "node_id": runtime.config.node_id,
            "display_name": runtime.config.display_name,
            "registry_path": "/nodes/" + runtime.config.node_id,
        }
    finally:
        runtime.close()


def test_deleting_a_parcel_returns_placed_artifacts_to_the_placers(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    member_id = runtime.ensure_identity(display_name="Member")
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-create"),
        action="create",
        subject_kind="identity",
        subject_id=member_id,
    )
    _parcel(runtime, parcel_id="club", title="Club")
    _parcel(runtime, parcel_id="yard", title="Yard")
    rules_id = runtime.register_artifact(
        scope="node",
        created_by_identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-rules"),
        artifact_kind="document",
        title="Node Rules",
    )
    _artifact(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club", title="House Rules")
    _artifact(runtime, identity_id=member_id, participant_id="member-1", parcel_id="club", title="Friday")
    _artifact(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="yard", title="Yard Hours")
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:grant"):
        runtime.delete_parcel(
            identity_id=member_id,
            participant_id="member-1",
            auth_proof=_login(runtime, member_id, "member-delete-parcel"),
            parcel_id="club",
        )
    deleted = runtime.delete_parcel(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-delete-club"),
        parcel_id="club",
    )
    assert deleted["deleted"] is True
    assert [item["title"] for item in deleted["returned_artifacts"]] == ["House Rules", "Friday"]
    assert [item["owner_identity_id"] for item in deleted["returned_artifacts"]] == [OWNER_ID, member_id]
    with pytest.raises(runtime_mod.SprawlNodeError, match="parcel_not_found"):
        runtime.list_parcel_artifacts(
            parcel_id="club",
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-list-gone"),
        )
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="yard") == ["Yard Hours"]
    assert [item["display_name"] for item in _inventory(runtime, OWNER_ID, "owner-1")] == ["House Rules"]
    assert [item["display_name"] for item in _inventory(runtime, member_id, "member-1")] == ["Friday"]
    assert _inventory(runtime, member_id, "member-1")[0]["metadata"]["intake_reason"] == "parcel_deleted"
    assert runtime.read_artifact(
        artifact_id=rules_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-rules-remain"),
    )["title"] == "Node Rules"
    listed = runtime.list_parcels(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-list-parcels"),
    )
    public_room_id = next(
        item["room_id"]
        for item in runtime.list_rooms()
        if (item.get("metadata") or {}).get("system_room_kind") == "public"
    )
    assert [item["parcel_id"] for item in listed] == [public_room_id, "yard"]
    for item in listed:
        assert item["node_ref"] == dict(node_id=runtime.config.node_id,
                                        display_name=runtime.config.display_name, registry_path=None)


def test_rented_or_listed_land_keeps_its_artifacts_and_its_edges(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    _parcel(runtime, parcel_id="club", title="Club", edges=(20, 20, 40, 40))
    _artifact(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club", title="Friday")
    with runtime._connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            CREATE TABLE parcel_rentals (
                parcel_id TEXT,
                renter_identity_id TEXT,
                room_ids_json TEXT,
                rental_end_at TEXT,
                rental_status TEXT,
                evicted_at TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO parcel_rentals (
                parcel_id, renter_identity_id, room_ids_json, rental_end_at, rental_status, evicted_at
            ) VALUES ('club', 'renter-1', '["booth"]', '2099-01-01T00:00:00+00:00', 'active', '')
            """
        )
        conn.commit()
    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        runtime.update_parcel_edges(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-rented-edges"),
            parcel_id="club",
            min_x=80,
            min_y=80,
            max_x=100,
            max_y=100,
        )
    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        runtime.delete_parcel(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-rented-delete"),
            parcel_id="club",
        )
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club") == ["Friday"]
    assert _inventory(runtime, OWNER_ID, "owner-1") == []


def test_listed_land_keeps_its_artifacts_and_its_edges(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    _parcel(runtime, parcel_id="club", title="Club", edges=(20, 20, 40, 40))
    _artifact(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club", title="Friday")
    with runtime._connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO for_rent_listings (parcel_id, room_ids_json, listed_at)
            VALUES ('club', '["booth"]', '2026-10-22T00:00:00+00:00')
            """
        )
        conn.commit()
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.update_parcel_edges(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-listed-edges"),
            parcel_id="club",
            min_x=80,
            min_y=80,
            max_x=100,
            max_y=100,
        )
    with pytest.raises(runtime_mod.RoomStateError, match="walls_locked"):
        runtime.delete_parcel(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-listed-delete"),
            parcel_id="club",
        )
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club") == ["Friday"]
    assert _inventory(runtime, OWNER_ID, "owner-1") == []


def test_edge_route_clears_before_it_stores_the_footprint(tmp_path: Path):
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    app = api_mod.create_app(_write_config(tmp_path))
    runtime = app.state.runtime
    runtime.ensure_identity(identity_id=OWNER_ID, display_name="Node Owner")
    routes = {route.path: route.endpoint for route in app.routes if getattr(route, "path", None)}
    routes["/parcels"](
        api_mod.RegisterParcelRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-parcel"),
            title="Club",
            parcel_id="club",
            min_x=20,
            min_y=20,
            max_x=40,
            max_y=40,
        )
    )
    routes["/parcels/{parcel_id}/artifacts"](
        "club",
        api_mod.RegisterScopedArtifactRequest(
            created_by_identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-doc"),
            artifact_kind="document",
            title="Friday",
        ),
    )
    moved = routes["/parcels/{parcel_id}/edges"](
        "club",
        api_mod.UpdateParcelEdgesRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-edges"),
            min_x=80,
            min_y=80,
            max_x=100,
            max_y=100,
        ),
    )
    assert moved["parcel"]["edges"]["min_x"] == 80.0
    assert moved["parcel"]["cleared_artifacts"][0]["title"] == "Friday"
    held = routes["/inventory/list"](
        api_mod.ListInventoryRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-inventory"),
        )
    )
    assert held["items"][0]["display_name"] == "Friday"
    assert held["items"][0]["location_type"] == "owner_inventory"
    empty = routes["/parcels/{parcel_id}/artifacts/list"](
        "club",
        api_mod.ArtifactRoomListRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-route-empty"),
        ),
    )
    assert empty["items"] == []
    with pytest.raises(HTTPException) as missing:
        routes["/parcels/{parcel_id}/delete"](
            "missing",
            api_mod.DeleteParcelRequest(
                identity_id=OWNER_ID,
                participant_id="owner-1",
                auth_proof=_login(runtime, OWNER_ID, "owner-route-missing"),
            ),
        )
    assert missing.value.status_code == 400
    assert missing.value.detail == "parcel_not_found"


def test_take_copy_and_place_move_an_artifact_between_inventory_and_the_parcel(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    reader_id = runtime.ensure_identity(display_name="Reader")
    stranger_id = runtime.ensure_identity(display_name="Stranger")
    _parcel(runtime, parcel_id="club", title="Club", edges=(20, 20, 40, 40))
    schedule_id = _artifact(
        runtime,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        parcel_id="club",
        title="DJ Schedule",
    )
    room_id = _create_room(runtime, title="Studio")
    runtime.join_room(
        room_id=room_id,
        participant_id="owner-1",
        identity_id=OWNER_ID,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, OWNER_ID, "owner-join-room"),
    )
    room_doc = runtime.register_artifact(
        room_id=room_id,
        created_by_identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-room-doc"),
        artifact_kind="document",
        title="Room Note",
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_not_rezzed"):
        runtime.take_artifact(
            artifact_id=room_doc,
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-take-room"),
        )

    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-copy"),
        action="copy",
        subject_kind="identity",
        subject_id=reader_id,
        artifact_id=schedule_id,
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:take"):
        runtime.take_artifact(
            artifact_id=schedule_id,
            identity_id=reader_id,
            participant_id="reader-1",
            auth_proof=_login(runtime, reader_id, "reader-take-closed"),
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_not_copyable"):
        runtime.copy_artifact(
            artifact_id=schedule_id,
            identity_id=reader_id,
            participant_id="reader-1",
            auth_proof=_login(runtime, reader_id, "reader-copy-closed"),
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_not_copyable"):
        runtime.copy_artifact(
            artifact_id=schedule_id,
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-copy-closed"),
        )

    updated = runtime.update_artifact(
        artifact_id=schedule_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-copyable"),
        copyable=True,
    )
    assert updated["copyable"] is True
    runtime.request_artifact_lock(
        artifact_id=schedule_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-lock"),
    )
    copied = runtime.copy_artifact(
        artifact_id=schedule_id,
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-copy"),
    )
    assert copied["copied"] is True
    assert copied["source_artifact_id"] == schedule_id
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club") == ["DJ Schedule"]
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-take"),
        action="take",
        subject_kind="identity",
        subject_id=reader_id,
        artifact_id=schedule_id,
    )
    with pytest.raises(runtime_mod.ArtifactLockedError, match="artifact_locked"):
        runtime.take_artifact(
            artifact_id=schedule_id,
            identity_id=reader_id,
            participant_id="reader-1",
            auth_proof=_login(runtime, reader_id, "reader-take-locked"),
        )
    runtime.release_artifact_lock(
        artifact_id=schedule_id,
        identity_id=OWNER_ID,
        auth_proof=_login(runtime, OWNER_ID, "owner-unlock"),
    )
    taken = runtime.take_artifact(
        artifact_id=schedule_id,
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-take"),
    )
    assert taken["removed"] is True
    assert taken["copyable"] is True
    assert _titles(runtime, identity_id=OWNER_ID, participant_id="owner-1", parcel_id="club") == []
    held = _inventory(runtime, reader_id, "reader-1")
    assert {item["metadata"]["intake_reason"] for item in held} == {"taken", "taken_copy"}
    taken_object = next(item for item in held if item["metadata"]["intake_reason"] == "taken")
    assert taken_object["metadata"]["artifact_id"] == schedule_id
    assert taken_object["metadata"]["copyable"] is True

    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:create"):
        runtime.place_inventory_artifact(
            identity_id=reader_id,
            participant_id="reader-1",
            auth_proof=_login(runtime, reader_id, "reader-place-closed"),
            parcel_id="club",
            object_id=taken_object["object_id"],
            x=30,
            y=30,
            z=1,
        )
    assert len(_inventory(runtime, reader_id, "reader-1")) == 2
    lamp_id = runtime.register_object(
        owner_identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-lamp"),
        object_kind="lamp",
        display_name="Lamp",
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:create"):
        runtime.place_inventory_artifact(
            identity_id=reader_id,
            participant_id="reader-1",
            auth_proof=_login(runtime, reader_id, "reader-place-lamp-closed"),
            parcel_id="club",
            object_id=lamp_id,
            x=30,
            y=30,
            z=1,
        )
    assert len(_inventory(runtime, reader_id, "reader-1")) == 3

    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-create"),
        action="create",
        subject_kind="identity",
        subject_id=reader_id,
    )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_not_inventory"):
        runtime.place_inventory_artifact(
            identity_id=reader_id,
            participant_id="reader-1",
            auth_proof=_login(runtime, reader_id, "reader-place-lamp"),
            parcel_id="club",
            object_id=lamp_id,
            x=30,
            y=30,
            z=1,
        )
    assert len(_inventory(runtime, reader_id, "reader-1")) == 3
    placed = runtime.place_inventory_artifact(
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_login(runtime, reader_id, "reader-place"),
        parcel_id="club",
        object_id=taken_object["object_id"],
        x=30,
        y=30,
        z=1,
    )
    assert placed["artifact_id"] == schedule_id
    assert placed["scope"] == "parcel"
    assert placed["parcel_id"] == "club"
    assert placed["created_by_identity_id"] == reader_id
    assert placed["copyable"] is True
    assert placed["path"] == "DJ Schedule.md"
    assert placed["location"] == {"x": 30.0, "y": 30.0, "z": 1.0}
    assert placed["rotation"] == {"x": 0.0, "y": 0.0, "z": 0.0}
    assert "path" not in placed["metadata"]
    held_after = _inventory(runtime, reader_id, "reader-1")
    reasons = {
        item["metadata"]["intake_reason"]
        for item in held_after
        if item["object_kind"] == "artifact"
    }
    assert reasons == {"taken_copy"}
    assert any(item["object_kind"] == "lamp" and item["object_id"] == lamp_id for item in held_after)
    rezzed = runtime.list_rezzed_artifacts(
        parcel_id="club",
        identity_id=stranger_id,
        participant_id="stranger-1",
        auth_proof=_login(runtime, stranger_id, "stranger-rezzed"),
    )
    assert [item["artifact_id"] for item in rezzed] == [schedule_id]
    assert rezzed[0]["title"] == "DJ Schedule"
    assert rezzed[0]["copyable"] is True
    assert rezzed[0]["location"] == {"x": 30.0, "y": 30.0, "z": 1.0}
    assert rezzed[0]["rotation"] == {"x": 0.0, "y": 0.0, "z": 0.0}
    assert "path" not in rezzed[0]
    assert runtime.list_parcel_artifacts(
        parcel_id="club",
        identity_id=stranger_id,
        participant_id="stranger-1",
        auth_proof=_login(runtime, stranger_id, "stranger-list"),
    ) == []
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_permission_denied:read"):
        runtime.read_artifact(
            artifact_id=schedule_id,
            identity_id=stranger_id,
            participant_id="stranger-1",
            auth_proof=_login(runtime, stranger_id, "stranger-read"),
        )

    deleted = runtime.delete_parcel(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-delete-club"),
        parcel_id="club",
    )
    assert deleted["returned_artifacts"][0]["owner_identity_id"] == reader_id
    returned = [
        item
        for item in _inventory(runtime, reader_id, "reader-1")
        if item["object_kind"] == "artifact"
    ]
    assert {item["metadata"]["intake_reason"] for item in returned} == {"taken_copy", "parcel_deleted"}
    assert _inventory(runtime, OWNER_ID, "owner-1") == []
    assert runtime_mod is not None


def test_rezzing_stores_a_location_and_editing_moves_and_rotates(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    _parcel(runtime, parcel_id="club", title="Club", edges=(20, 20, 40, 40))
    _parcel(runtime, parcel_id="bare", title="Bare")
    schedule_id = _artifact(
        runtime,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        parcel_id="club",
        title="DJ Schedule",
    )
    sign_id = _artifact(
        runtime,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        parcel_id="club",
        title="Sign",
    )
    room_id = _create_room(runtime, title="Studio")
    runtime.join_room(
        room_id=room_id,
        participant_id="owner-1",
        identity_id=OWNER_ID,
        role_label="member",
        transport_kind="test",
        auth_proof=_login(runtime, OWNER_ID, "owner-join-room"),
    )
    room_doc = runtime.register_artifact(
        room_id=room_id,
        created_by_identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-room-doc"),
        artifact_kind="document",
        title="Room Note",
    )
    unread = runtime.read_artifact(
        artifact_id=schedule_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-read-blank"),
    )
    assert unread["location"] is None
    assert unread["rotation"] is None
    with pytest.raises(runtime_mod.SprawlNodeError, match="^artifact_location_missing$"):
        runtime.update_artifact(
            artifact_id=schedule_id,
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-turn-blank"),
            rotation_z=90,
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="^artifact_location_incomplete$"):
        runtime.update_artifact(
            artifact_id=sign_id,
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-partial"),
            x=30,
            y=30,
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="^artifact_not_rezzed$"):
        runtime.update_artifact(
            artifact_id=room_doc,
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-room-pose"),
            x=30,
            y=30,
            z=1,
        )
    still_blank = runtime.read_artifact(
        artifact_id=sign_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-read-sign"),
    )
    assert still_blank["location"] is None
    assert still_blank["rotation"] is None

    runtime.take_artifact(
        artifact_id=schedule_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-take"),
    )
    held = _inventory(runtime, OWNER_ID, "owner-1")
    assert len(held) == 1
    assert "location" not in held[0]["metadata"]
    assert "rotation" not in held[0]["metadata"]
    object_id = held[0]["object_id"]
    for point, code in (
        ((10, 30, 1), "artifact_outside_parcel"),
        ((30, 30, 600), "artifact_outside_parcel"),
        ((True, 30, 1), "invalid_artifact_location"),
    ):
        with pytest.raises(runtime_mod.SprawlNodeError, match=f"^{code}$"):
            runtime.place_inventory_artifact(
                identity_id=OWNER_ID,
                participant_id="owner-1",
                auth_proof=_login(runtime, OWNER_ID, f"owner-bad-{code}-{point[0]}"),
                parcel_id="club",
                object_id=object_id,
                x=point[0],
                y=point[1],
                z=point[2],
            )
    with pytest.raises(runtime_mod.SprawlNodeError, match="^invalid_artifact_rotation$"):
        runtime.place_inventory_artifact(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-bad-turn"),
            parcel_id="club",
            object_id=object_id,
            x=30,
            y=30,
            z=1,
            rotation_z=float("nan"),
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="^parcel_edges_missing$"):
        runtime.place_inventory_artifact(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-bare"),
            parcel_id="bare",
            object_id=object_id,
            x=30,
            y=30,
            z=1,
        )
    assert len(_inventory(runtime, OWNER_ID, "owner-1")) == 1

    placed = runtime.place_inventory_artifact(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-place"),
        parcel_id="club",
        object_id=object_id,
        x=20,
        y=40,
        z=0,
        rotation_x=360,
        rotation_y=-90,
        rotation_z=90,
    )
    assert placed["location"] == {"x": 20.0, "y": 40.0, "z": 0.0}
    assert placed["rotation"] == {"x": 0.0, "y": 270.0, "z": 90.0}
    assert _inventory(runtime, OWNER_ID, "owner-1") == []
    runtime.update_artifact(
        artifact_id=placed["artifact_id"],
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-copyable"),
        copyable=True,
    )

    copied = runtime.copy_artifact(
        artifact_id=placed["artifact_id"],
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-copy"),
    )
    assert copied["copied"] is True
    copy_held = _inventory(runtime, OWNER_ID, "owner-1")
    assert len(copy_held) == 1
    assert "location" not in copy_held[0]["metadata"]
    source = runtime.read_artifact(
        artifact_id=placed["artifact_id"],
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-read-source"),
    )
    assert source["location"] == {"x": 20.0, "y": 40.0, "z": 0.0}
    assert source["rotation"]["y"] == 270.0

    moved = runtime.update_artifact(
        artifact_id=placed["artifact_id"],
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-move"),
        x=30,
        y=30,
        z=1,
    )
    assert moved["location"] == {"x": 30.0, "y": 30.0, "z": 1.0}
    assert moved["rotation"] == {"x": 0.0, "y": 270.0, "z": 90.0}
    turned = runtime.update_artifact(
        artifact_id=placed["artifact_id"],
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-turn"),
        rotation_z=180,
    )
    assert turned["location"] == {"x": 30.0, "y": 30.0, "z": 1.0}
    assert turned["rotation"] == {"x": 0.0, "y": 270.0, "z": 180.0}
    with pytest.raises(runtime_mod.SprawlNodeError, match="^artifact_outside_parcel$"):
        runtime.update_artifact(
            artifact_id=placed["artifact_id"],
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-outside"),
            x=41,
            y=30,
            z=1,
        )
    stayed = runtime.read_artifact(
        artifact_id=placed["artifact_id"],
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-stayed"),
    )
    assert stayed["location"] == {"x": 30.0, "y": 30.0, "z": 1.0}
    assert stayed["rotation"]["z"] == 180.0

    first = runtime.update_artifact(
        artifact_id=sign_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-sign"),
        x=40,
        y=20,
        z=512,
    )
    assert first["location"] == {"x": 40.0, "y": 20.0, "z": 512.0}
    assert first["rotation"] == {"x": 0.0, "y": 0.0, "z": 0.0}
    listed = runtime.list_rezzed_artifacts(
        parcel_id="club",
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-list"),
    )
    by_id = {item["artifact_id"]: item for item in listed}
    assert by_id[sign_id]["location"] == {"x": 40.0, "y": 20.0, "z": 512.0}
    assert by_id[placed["artifact_id"]]["rotation"]["z"] == 180.0
    assert "path" not in by_id[sign_id]


def test_a_taken_and_replaced_artifact_keeps_its_grants(tmp_path: Path):
    """S-55: place reuses the uuid, so the grants have to travel with the instance."""
    runtime_mod, runtime = _runtime(tmp_path)
    reader_id = runtime.ensure_identity(display_name="Reader")
    _parcel(runtime, parcel_id="club", title="Club", edges=(20, 20, 40, 40))
    schedule_id = _artifact(
        runtime,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        parcel_id="club",
        title="DJ Schedule",
    )
    granted = runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grant-read"),
        action="read",
        subject_kind="identity",
        subject_id=reader_id,
        artifact_id=schedule_id,
    )
    taken = runtime.take_artifact(
        artifact_id=schedule_id,
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-take"),
    )
    held = [item for item in _inventory(runtime, OWNER_ID, "owner-1") if item["object_kind"] == "artifact"]
    assert [item["metadata"]["artifact_id"] for item in held] == [schedule_id]
    assert (
        runtime.list_artifact_permissions(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_login(runtime, OWNER_ID, "owner-grants-held"),
            artifact_id=schedule_id,
        )
        == []
    )

    placed = runtime.place_inventory_artifact(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-place"),
        parcel_id="club",
        object_id=taken["inventory_object_id"],
        x=30,
        y=30,
        z=1,
    )
    assert placed["artifact_id"] == schedule_id
    grants = runtime.list_artifact_permissions(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_login(runtime, OWNER_ID, "owner-grants-placed"),
        artifact_id=schedule_id,
    )
    assert [(item["action"], item["subject_kind"], item["subject_id"]) for item in grants] == [
        ("read", "identity", reader_id)
    ]
    assert grants[0]["grant_id"] == granted["grant_id"]
    assert runtime_mod is not None
