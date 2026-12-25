from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
import uuid

import pytest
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


def _proof(runtime, identity_id: str, participant_id: str, label: str) -> str:
    return _login(runtime, identity_id, f"{participant_id}-{label}-{uuid.uuid4()}")


def _hold(runtime, *, copyable: bool, title: str) -> tuple[str, str]:
    reader_id = runtime.ensure_identity(display_name="Reader")
    runtime.register_parcel(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "parcel"),
        title="Club",
        parcel_id="club",
        min_x=20,
        min_y=20,
        max_x=40,
        max_y=40,
    )
    artifact_id = runtime.register_artifact(
        scope="parcel",
        parcel_id="club",
        created_by_identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "file"),
        artifact_kind="document",
        title=title,
        content_hash=f"hash-{title}",
        relative_path=f"{title}.md",
        copyable=copyable,
    )
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "grant-take"),
        action="take",
        subject_kind="identity",
        subject_id=reader_id,
        artifact_id=artifact_id,
    )
    taken = runtime.take_artifact(
        artifact_id=artifact_id,
        identity_id=reader_id,
        participant_id="reader-1",
        auth_proof=_proof(runtime, reader_id, "reader-1", "take"),
    )
    return reader_id, str(taken["inventory_object_id"])


def _auth(runtime, identity_id: str, label: str) -> dict[str, str]:
    return {
        "identity_id": identity_id,
        "participant_id": "reader-1",
        "auth_proof": _proof(runtime, identity_id, "reader-1", label),
    }


def _walk(nodes: list[dict]) -> None:
    for node in nodes:
        assert "items" not in node
        assert set(node) >= {"name", "path", "parent_path", "system", "item_count", "children"}
        _walk(node["children"])


def _folder_row(runtime, object_id: str):
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        return conn.execute(
            "SELECT folder_path FROM inventory_item_folders WHERE object_id = ?",
            (object_id,),
        ).fetchone()


def test_skeleton_is_folders_and_object_starts_empty_of_item_records(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    reader_id, object_id = _hold(runtime, copyable=False, title="Lamp")
    listed = runtime.list_inventory_skeleton(**_auth(runtime, reader_id, "skeleton"))
    assert "items" not in listed
    assert [folder["path"] for folder in listed["folders"]] == ["object"]
    assert listed["folders"][0]["system"] is True
    assert listed["folders"][0]["item_count"] == 1
    _walk(listed["tree"])
    assert listed["tree"][0]["path"] == "object"
    page = runtime.list_inventory_folder(**_auth(runtime, reader_id, "object"), path="object")
    assert page["path"] == "object"
    assert [item["object_id"] for item in page["items"]] == [object_id]
    assert page["items"][0]["copyable"] is False
    assert "path" not in page["items"][0]
    held = runtime.list_owner_inventory(**_auth(runtime, reader_id, "dump"))
    assert [item["object_id"] for item in held] == [object_id]
    del runtime_mod


def test_drag_moves_without_copy_permission_and_place_clears_the_folder(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    reader_id, object_id = _hold(runtime, copyable=False, title="Lamp")
    created = runtime.create_inventory_folder(
        **_auth(runtime, reader_id, "create"),
        parent_path="object",
        name="notes",
    )
    assert created["folder"]["path"] == "object/notes"
    assert "items" not in created
    paths = [folder["path"] for folder in created["folders"]]
    assert paths == ["object", "object/notes"]
    with pytest.raises(runtime_mod.SprawlNodeError, match="folder_exists"):
        runtime.create_inventory_folder(
            **_auth(runtime, reader_id, "again"),
            parent_path="object",
            name="notes",
        )
    with pytest.raises(runtime_mod.SprawlNodeError, match="artifact_not_copyable"):
        runtime.copy_inventory_into(
            **_auth(runtime, reader_id, "copy"),
            object_id=object_id,
            folder_path="object/notes",
        )
    assert len(runtime.list_owner_inventory(**_auth(runtime, reader_id, "still"))) == 1
    moved = runtime.move_inventory_item(
        **_auth(runtime, reader_id, "move"),
        object_id=object_id,
        folder_path="object/notes",
    )
    assert moved["item"]["object_id"] == object_id
    assert moved["item"]["folder_path"] == "object/notes"
    assert moved["item"]["copyable"] is False
    home = runtime.list_inventory_folder(**_auth(runtime, reader_id, "home"), path="object")
    notes = runtime.list_inventory_folder(**_auth(runtime, reader_id, "notes"), path="object/notes")
    assert home["items"] == []
    assert [item["object_id"] for item in notes["items"]] == [object_id]
    assert runtime.list_owner_inventory(**_auth(runtime, reader_id, "dump"))[0]["object_id"] == object_id
    back = runtime.move_inventory_item(
        **_auth(runtime, reader_id, "back"),
        object_id=object_id,
        folder_path="object",
    )
    assert back["item"]["folder_path"] == "object"
    assert _folder_row(runtime, object_id) is None
    home = runtime.list_inventory_folder(**_auth(runtime, reader_id, "home-again"), path="object")
    assert [item["object_id"] for item in home["items"]] == [object_id]
    runtime.move_inventory_item(
        **_auth(runtime, reader_id, "away"),
        object_id=object_id,
        folder_path="object/notes",
    )
    runtime.grant_artifact_permission(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "grant-create"),
        action="create",
        subject_kind="identity",
        subject_id=reader_id,
    )
    runtime.place_inventory_artifact(
        **_auth(runtime, reader_id, "place"),
        parcel_id="club",
        object_id=object_id,
        x=30,
        y=30,
        z=1,
    )
    assert _folder_row(runtime, object_id) is None
    assert runtime.list_owner_inventory(**_auth(runtime, reader_id, "gone")) == []
    notes = runtime.list_inventory_folder(**_auth(runtime, reader_id, "empty-notes"), path="object/notes")
    assert notes["items"] == []


def test_a_copyable_item_lands_in_the_named_folder_and_the_source_stays(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    reader_id, object_id = _hold(runtime, copyable=True, title="Note")
    runtime.create_inventory_folder(
        **_auth(runtime, reader_id, "create"),
        parent_path="object",
        name="notes",
    )
    copied = runtime.copy_inventory_into(
        **_auth(runtime, reader_id, "copy"),
        object_id=object_id,
        folder_path="object/notes",
    )
    copy_id = copied["item"]["object_id"]
    assert copy_id != object_id
    assert copied["item"]["copyable"] is True
    assert copied["item"]["folder_path"] == "object/notes"
    home = runtime.list_inventory_folder(**_auth(runtime, reader_id, "home"), path="object")
    notes = runtime.list_inventory_folder(**_auth(runtime, reader_id, "notes"), path="object/notes")
    assert [item["object_id"] for item in home["items"]] == [object_id]
    assert [item["object_id"] for item in notes["items"]] == [copy_id]
    held = runtime.list_owner_inventory(**_auth(runtime, reader_id, "dump"))
    assert {item["object_id"] for item in held} == {object_id, copy_id}
    skeleton = runtime.list_inventory_skeleton(**_auth(runtime, reader_id, "skeleton"))
    counts = {folder["path"]: folder["item_count"] for folder in skeleton["folders"]}
    assert counts == {"object": 1, "object/notes": 1}
    _walk(skeleton["tree"])
    del runtime_mod


def test_inventory_routes_keep_the_full_list_and_the_skeleton_has_no_items(tmp_path: Path):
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
            auth_proof=_proof(runtime, OWNER_ID, "owner-1", "parcel"),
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
            auth_proof=_proof(runtime, OWNER_ID, "owner-1", "file"),
            artifact_kind="document",
            title="Friday",
        ),
    )
    routes["/parcels/{parcel_id}/edges"](
        "club",
        api_mod.UpdateParcelEdgesRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_proof(runtime, OWNER_ID, "owner-1", "edges"),
            min_x=80,
            min_y=80,
            max_x=100,
            max_y=100,
        ),
    )
    held = routes["/inventory/list"](
        api_mod.ListInventoryRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_proof(runtime, OWNER_ID, "owner-1", "list"),
        )
    )
    assert held["items"][0]["display_name"] == "Friday"
    skeleton = routes["/inventory/skeleton"](
        api_mod.ListInventoryRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_proof(runtime, OWNER_ID, "owner-1", "skeleton"),
        )
    )
    assert skeleton["ok"] is True
    assert "items" not in skeleton
    assert [folder["path"] for folder in skeleton["folders"]] == ["object"]
    page = routes["/inventory/folder"](
        api_mod.InventoryFolderRequest(
            identity_id=OWNER_ID,
            participant_id="owner-1",
            auth_proof=_proof(runtime, OWNER_ID, "owner-1", "folder"),
            path="object",
        )
    )
    assert page["items"][0]["display_name"] == "Friday"
    assert "path" not in page["items"][0]
    with pytest.raises(HTTPException) as missing:
        routes["/inventory/folder"](
            api_mod.InventoryFolderRequest(
                identity_id=OWNER_ID,
                participant_id="owner-1",
                auth_proof=_proof(runtime, OWNER_ID, "owner-1", "missing"),
                path="object/missing",
            )
        )
    assert missing.value.status_code == 400
    assert missing.value.detail == "folder_not_found"


def _content_rows(runtime) -> int:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute("SELECT COUNT(*) FROM inventory_content").fetchone()
    return int(row[0])


def _stamp(runtime, identity_id: str, *, name: str, template: dict, content_hash: str | None = None):
    payload = {
        **_auth(runtime, identity_id, name),
        "folder_path": "object",
        "plugin_id": "notes.plugin",
        "definition_id": "note-blank",
        "definition_type": "document",
        "name": name,
        "template": template,
    }
    if content_hash is not None:
        payload["content_hash"] = content_hash
        payload["template"] = None
    return runtime.create_inventory_item(**payload)


def test_a_typed_item_shares_one_body_and_an_edit_forks_only_that_entry(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    reader_id = runtime.ensure_identity(display_name="Reader")
    blank = {"text": ""}
    first = _stamp(runtime, reader_id, name="Note", template=blank)
    second = _stamp(runtime, reader_id, name="Note", template=blank)
    assert first["item"]["content_hash"] == second["item"]["content_hash"]
    assert first["item"]["object_id"] != second["item"]["object_id"]
    assert "body" not in first["item"]
    assert "template" not in first["item"]
    assert _content_rows(runtime) == 1
    again = _stamp(
        runtime,
        reader_id,
        name="Note",
        template=blank,
        content_hash=first["item"]["content_hash"],
    )
    assert again["item"]["content_hash"] == first["item"]["content_hash"]
    assert _content_rows(runtime) == 1
    page = runtime.list_inventory_folder(**_auth(runtime, reader_id, "page"), path="object")
    assert len(page["items"]) == 3
    assert all("body" not in item and "template" not in item for item in page["items"])
    skeleton = runtime.list_inventory_skeleton(**_auth(runtime, reader_id, "skeleton"))
    assert "items" not in skeleton
    _walk(skeleton["tree"])
    edited = runtime.edit_inventory_item(
        **_auth(runtime, reader_id, "edit"),
        object_id=first["item"]["object_id"],
        body={"text": "hello"},
    )
    assert edited["item"]["content_hash"] != first["item"]["content_hash"]
    assert "body" not in edited["item"]
    kept = runtime.list_inventory_folder(**_auth(runtime, reader_id, "kept"), path="object")
    hashes = {item["object_id"]: item["content_hash"] for item in kept["items"]}
    assert hashes[second["item"]["object_id"]] == first["item"]["content_hash"]
    assert hashes[first["item"]["object_id"]] == edited["item"]["content_hash"]
    assert _content_rows(runtime) == 2
    same = runtime.edit_inventory_item(
        **_auth(runtime, reader_id, "same"),
        object_id=first["item"]["object_id"],
        body={"text": "hello"},
    )
    assert same["item"]["content_hash"] == edited["item"]["content_hash"]
    assert _content_rows(runtime) == 2
    copied = runtime.copy_inventory_into(
        **_auth(runtime, reader_id, "copy"),
        object_id=second["item"]["object_id"],
        folder_path="object",
    )
    assert copied["item"]["content_hash"] == second["item"]["content_hash"]
    assert _content_rows(runtime) == 2
    body = runtime.read_inventory_content(
        **_auth(runtime, reader_id, "read"),
        content_hash=edited["item"]["content_hash"],
    )
    assert body["body"] == {"text": "hello"}
    other_id = runtime.ensure_identity(display_name="Other")
    with pytest.raises(runtime_mod.SprawlNodeError, match="content_missing"):
        runtime.read_inventory_content(
            **_auth(runtime, other_id, "other"),
            content_hash=edited["item"]["content_hash"],
        )


def test_a_typed_document_places_from_its_type_and_take_keeps_the_editor(tmp_path: Path):
    runtime_mod, runtime = _runtime(tmp_path)
    runtime.register_parcel(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "parcel"),
        title="Club",
        parcel_id="club",
        min_x=20,
        min_y=20,
        max_x=40,
        max_y=40,
    )
    stamped = runtime.create_inventory_item(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "stamp"),
        folder_path="object",
        plugin_id="notes.plugin",
        definition_id="note-blank",
        definition_type="document",
        name="Document",
        template={"text": "hello from the desk"},
    )
    object_id = stamped["item"]["object_id"]
    digest = stamped["item"]["content_hash"]
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT metadata_json FROM objects WHERE object_id = ?",
            (object_id,),
        ).fetchone()
        stored = json.loads(row[0])
        assert stored["artifact_kind"] == "document"
        stored.pop("artifact_kind")
        conn.execute(
            "UPDATE objects SET metadata_json = ? WHERE object_id = ?",
            (json.dumps(stored), object_id),
        )
        conn.commit()
    placed = runtime.place_inventory_artifact(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "place"),
        parcel_id="club",
        object_id=object_id,
        x=30,
        y=30,
        z=1,
    )
    assert placed["artifact_kind"] == "document"
    assert placed["title"] == "Document"
    assert placed["content_hash"] == digest
    assert placed["metadata"]["plugin_id"] == "notes.plugin"
    assert placed["metadata"]["definition_id"] == "note-blank"
    assert placed["metadata"]["definition_type"] == "document"
    assert runtime.list_owner_inventory(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "empty"),
    ) == []
    taken = runtime.take_artifact(
        artifact_id=placed["artifact_id"],
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "take"),
    )
    page = runtime.list_inventory_folder(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "folder"),
        path="object",
    )
    assert [item["object_id"] for item in page["items"]] == [taken["inventory_object_id"]]
    held = page["items"][0]
    assert held["plugin_id"] == "notes.plugin"
    assert held["definition_id"] == "note-blank"
    assert held["definition_type"] == "document"
    assert held["content_hash"] == digest
    body = runtime.read_inventory_content(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "read"),
        content_hash=digest,
    )
    assert body["body"] == {"text": "hello from the desk"}
    edited = runtime.edit_inventory_item(
        identity_id=OWNER_ID,
        participant_id="owner-1",
        auth_proof=_proof(runtime, OWNER_ID, "owner-1", "edit"),
        object_id=held["object_id"],
        body={"text": "again"},
    )
    assert edited["item"]["plugin_id"] == "notes.plugin"
    assert edited["item"]["content_hash"] != digest
    del runtime_mod
