from __future__ import annotations

import base64
import importlib.util
import os
import sqlite3
import stat
import sys
import uuid
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

NODE_DIR = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
IDENTITY_DIR = NODE_DIR.parent / "identity"
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))
if str(IDENTITY_DIR) not in sys.path:
    sys.path.append(str(IDENTITY_DIR))

from test_sprawl_node_runtime import (  # noqa: E402
    _create_governed_group,
    _create_room,
    _load_module,
    _login,
    _publish_rental,
    _write_config,
)


def _snapshot():
    return _load_module("sprawl_silence_snapshot", "sprawl_silence_snapshot.py")


def _raw(private: Ed25519PrivateKey) -> bytes:
    return private.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )


def test_the_signature_text_does_not_load_the_identity_tree() -> None:
    source = (NODE_DIR / "src" / "sprawl_silence_snapshot.py").read_text()
    assert "sprawl_rental_contracts" not in source
    assert "identity/" not in source
    snap = _snapshot()
    rooms = [
        {
            "room_id": "room-1",
            "wall_thickness": 0.25,
            "min_x": 0,
            "min_y": 0,
            "min_z": 0,
            "max_x": 4,
            "max_y": 4,
            "max_z": 3,
        }
    ]
    private = Ed25519PrivateKey.generate()
    signed = snap.sign_reading(
        private_key=private,
        parcel_id="parcel-1",
        rooms=rooms,
        challenge_id="challenge-1",
        nonce="nonce-1",
        deadline_at="2026-10-03T18:00:00+00:00",
    )
    contracts = _load_module(
        "sprawl_rental_contracts",
        "../identity/sprawl_rental_contracts.py",
    )
    canonical = contracts.baseline_canonical("parcel-1", signed["baseline"])
    assert canonical == snap.canonical_baseline(signed["baseline"])
    message = contracts.silence_message(
        challenge_id="challenge-1",
        nonce="nonce-1",
        deadline_at="2026-10-03T18:00:00+00:00",
        canonical_baseline=canonical,
    )
    assert message == snap.silence_message(
        challenge_id="challenge-1",
        nonce="nonce-1",
        deadline_at="2026-10-03T18:00:00+00:00",
        canonical_baseline=canonical,
    )
    Ed25519PublicKey.from_public_bytes(base64.b64decode(signed["public_key"])).verify(
        base64.b64decode(signed["node_signature"]),
        message.encode("utf-8"),
    )
    with pytest.raises(snap.SnapshotError, match="baseline_invalid"):
        snap.sign_reading(
            private_key=private,
            parcel_id="parcel-1",
            rooms=[{**rooms[0], "max_x": 0}],
            challenge_id="challenge-1",
            nonce="nonce-1",
            deadline_at="2026-10-03T18:00:00+00:00",
        )


def test_a_loose_or_missing_key_does_not_sign(tmp_path: Path) -> None:
    snap = _snapshot()
    missing = tmp_path / "node.key"
    with pytest.raises(snap.SnapshotError, match="signing_key_unavailable"):
        snap.load_signing_key(missing)
    private = Ed25519PrivateKey.generate()
    fd = os.open(missing, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    with os.fdopen(fd, "wb") as handle:
        handle.write(_raw(private))
    with pytest.raises(snap.SnapshotError, match="signing_key_unavailable"):
        snap.load_signing_key(missing)
    os.chmod(missing, 0o600)
    assert snap.load_signing_key(missing).public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    ) == private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


def test_the_node_signs_only_the_published_rental(tmp_path: Path) -> None:
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    contracts = _load_module(
        "sprawl_rental_contracts",
        "../identity/sprawl_rental_contracts.py",
    )
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    owner_id, _group_id = _create_governed_group(runtime)
    outside_id = _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-outside"),
        title="Outside",
        min_x=60,
        min_y=0,
        min_z=0,
        max_x=70,
        max_y=10,
        max_z=3,
    )
    with pytest.raises(runtime_mod.RoomStateError, match="rental_not_recorded"):
        runtime.sign_silence_snapshot(
            parcel_id="parcel-1",
            challenge_id="challenge-1",
            nonce="nonce-1",
            deadline_at="2026-10-03T18:00:00+00:00",
        )
    room_id = _create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=_login(runtime, owner_id, "owner-hall"),
        title="Hall",
        min_x=0,
        min_y=0,
        min_z=0,
        max_x=4,
        max_y=4,
        max_z=3,
    )
    _publish_rental(
        runtime,
        parcel_id="parcel-1",
        room_ids=[room_id],
        end="2099-01-01T00:00:00+00:00",
    )
    (runtime.paths.keys_dir / "node.key").unlink()
    with pytest.raises(runtime_mod.RoomStateError, match="signing_key_unavailable"):
        runtime.sign_silence_snapshot(
            parcel_id="parcel-1",
            challenge_id="challenge-1",
            nonce="nonce-1",
            deadline_at="2026-10-03T18:00:00+00:00",
        )
    private = Ed25519PrivateKey.generate()
    key_path = runtime.paths.keys_dir / "node.key"
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(_raw(private))
    signed = runtime.sign_silence_snapshot(
        parcel_id="parcel-1",
        challenge_id="challenge-1",
        nonce="nonce-1",
        deadline_at="2026-10-03T18:00:00+00:00",
    )
    assert signed["room_ids"] == [room_id]
    assert outside_id not in signed["room_ids"]
    assert signed["public_key"]
    canonical = contracts.baseline_canonical("parcel-1", signed["baseline"])
    message = contracts.silence_message(
        challenge_id="challenge-1",
        nonce="nonce-1",
        deadline_at="2026-10-03T18:00:00+00:00",
        canonical_baseline=canonical,
    )
    Ed25519PublicKey.from_public_bytes(base64.b64decode(signed["public_key"])).verify(
        base64.b64decode(signed["node_signature"]),
        message.encode("utf-8"),
    )
    assert runtime.signing_public_key() == signed["public_key"]
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM parcel_rentals").fetchone()[0] == 1
    assert uuid.UUID(room_id)


def test_the_connection_presents_the_public_half(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    config = _write_config(tmp_path)
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config)
    generated = runtime.paths.keys_dir / "node.key"
    assert runtime.signing_public_key()
    assert stat.S_ISREG(generated.stat().st_mode)
    assert stat.S_IMODE(generated.stat().st_mode) == 0o600
    private = Ed25519PrivateKey.generate()
    key_path = runtime.paths.keys_dir / "node.key"
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    with os.fdopen(fd, "wb") as handle:
        handle.write(_raw(private))
    os.chmod(key_path, 0o644)
    assert runtime.signing_public_key() == ""
    os.chmod(key_path, 0o600)
    presented = base64.b64encode(
        private.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
    ).decode("ascii")
    assert runtime.signing_public_key() == presented
    client = TestClient(api_mod.create_app(config))
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["signing_public_key"] == presented
    assert health.json()["signing_key_type"] == "ed25519"
    manifest = client.get("/manifest")
    assert manifest.status_code == 200
    assert manifest.json()["node"]["signing_public_key"] == presented
    assert manifest.json()["node"]["signing_key_type"] == "ed25519"
    os.chmod(key_path, 0o644)
    closed = client.get("/health").json()
    assert closed["signing_public_key"] == ""
    assert closed["signing_key_type"] == ""


def _public(private: Ed25519PrivateKey) -> str:
    return base64.b64encode(
        private.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
    ).decode("ascii")


def _write_raw_key(path: Path, payload: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as handle:
        handle.write(payload)


def _reject_boot(tmp_path: Path):
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    with pytest.raises(runtime_mod.SprawlNodeError, match="node_signing_key_invalid"):
        runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))


def test_a_fresh_boot_keeps_the_same_signing_key(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    config = _write_config(tmp_path)
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config)
    key_path = runtime.paths.keys_dir / "node.key"
    info = key_path.lstat()
    first = key_path.read_bytes()
    assert stat.S_ISREG(info.st_mode)
    assert not stat.S_ISLNK(info.st_mode)
    assert info.st_nlink == 1
    assert stat.S_IMODE(info.st_mode) == 0o600
    assert len(first) == 32
    assert runtime.signing_public_key()
    client = TestClient(api_mod.create_app(config))
    health = client.get("/health").json()
    assert health["signing_public_key"] == runtime.signing_public_key()
    assert health["signing_key_type"] == "ed25519"
    assert health["direct_connection"] is True
    assert key_path.read_bytes() == first
    restarted = runtime_mod.SprawlNodeRuntime.from_config(config)
    assert (restarted.paths.keys_dir / "node.key").read_bytes() == first
    assert restarted.signing_public_key() == health["signing_public_key"]


def test_an_existing_signing_key_is_not_replaced(tmp_path: Path) -> None:
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    private = Ed25519PrivateKey.generate()
    key_path = tmp_path / "sprawl_home" / "keys" / "node.key"
    _write_raw_key(key_path, _raw(private), 0o600)
    before = key_path.read_bytes()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    assert (runtime.paths.keys_dir / "node.key").read_bytes() == before
    assert runtime.signing_public_key() == _public(private)


def test_a_malformed_signing_key_is_not_replaced(tmp_path: Path) -> None:
    key_path = tmp_path / "sprawl_home" / "keys" / "node.key"
    _write_raw_key(key_path, b"not-an-ed25519-key", 0o600)
    before = key_path.read_bytes()
    _reject_boot(tmp_path)
    assert key_path.read_bytes() == before
    assert stat.S_IMODE(key_path.stat().st_mode) == 0o600


def test_a_loose_signing_key_is_not_replaced(tmp_path: Path) -> None:
    key_path = tmp_path / "sprawl_home" / "keys" / "node.key"
    payload = _raw(Ed25519PrivateKey.generate())
    _write_raw_key(key_path, payload, 0o644)
    _reject_boot(tmp_path)
    assert key_path.read_bytes() == payload
    assert stat.S_IMODE(key_path.stat().st_mode) == 0o644


def test_a_symlink_signing_key_is_not_replaced(tmp_path: Path) -> None:
    key_dir = tmp_path / "sprawl_home" / "keys"
    target = key_dir / "other.key"
    payload = _raw(Ed25519PrivateKey.generate())
    _write_raw_key(target, payload, 0o600)
    key_path = key_dir / "node.key"
    key_path.symlink_to(target.name)
    _reject_boot(tmp_path)
    assert key_path.is_symlink()
    assert os.readlink(key_path) == target.name
    assert target.read_bytes() == payload


def test_a_hardlinked_signing_key_is_not_replaced(tmp_path: Path) -> None:
    key_path = tmp_path / "sprawl_home" / "keys" / "node.key"
    payload = _raw(Ed25519PrivateKey.generate())
    _write_raw_key(key_path, payload, 0o600)
    link = key_path.with_name("node.key.link")
    os.link(key_path, link)
    assert key_path.stat().st_nlink == 2
    _reject_boot(tmp_path)
    assert key_path.read_bytes() == payload
    assert link.read_bytes() == payload
    assert key_path.stat().st_nlink == 2


def test_an_oversized_signing_key_is_not_replaced(tmp_path: Path) -> None:
    key_path = tmp_path / "sprawl_home" / "keys" / "node.key"
    payload = b"x" * 4097
    _write_raw_key(key_path, payload, 0o600)
    _reject_boot(tmp_path)
    assert key_path.read_bytes() == payload


def test_a_directory_signing_key_is_not_replaced(tmp_path: Path) -> None:
    key_path = tmp_path / "sprawl_home" / "keys" / "node.key"
    key_path.mkdir(parents=True)
    _reject_boot(tmp_path)
    assert key_path.is_dir()


def test_example_config_boot_creates_a_stable_signing_key(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    config = tmp_path / "sprawl_config.example.toml"
    config.write_text(
        (NODE_DIR / "src" / "sprawl_config.example.toml").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    api_mod = _load_module("sprawl_node_api", "sprawl_node_api.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(config)
    key_path = runtime.paths.keys_dir / "node.key"
    info = key_path.lstat()
    first = key_path.read_bytes()
    assert key_path.parent == (tmp_path / ".sprawl" / "keys").resolve()
    assert stat.S_ISREG(info.st_mode)
    assert info.st_nlink == 1
    assert stat.S_IMODE(info.st_mode) == 0o600
    client = TestClient(api_mod.create_app(config))
    health = client.get("/health").json()
    assert health["signing_public_key"]
    assert health["signing_key_type"] == "ed25519"
    assert health["direct_connection"] is True
    assert key_path.read_bytes() == first
    restarted = runtime_mod.SprawlNodeRuntime.from_config(config)
    assert (restarted.paths.keys_dir / "node.key").read_bytes() == first
    assert restarted.signing_public_key() == health["signing_public_key"]

