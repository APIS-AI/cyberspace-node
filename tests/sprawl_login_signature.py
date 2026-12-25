"""Sign a node login challenge in tests.

The node accepts a login only when the signature matches the identity key.
A test identity created without a key gets one Ed25519 key for this process.
"""

from __future__ import annotations

import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

_PRIVATE_KEYS: dict[str, Ed25519PrivateKey] = {}


def _private_key(identity_id: str) -> Ed25519PrivateKey:
    key = _PRIVATE_KEYS.get(identity_id)
    if key is None:
        key = Ed25519PrivateKey.generate()
        _PRIVATE_KEYS[identity_id] = key
    return key


def _public_key_b64(private_key: Ed25519PrivateKey) -> str:
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


def challenge_signature(runtime, identity_id: str, challenge: str) -> str:
    private_key = _private_key(identity_id)
    public_key = _public_key_b64(private_key)
    conn = runtime._connect(runtime.paths.registry_db)
    row = conn.execute(
        "SELECT public_key FROM identities WHERE identity_id = ?",
        (identity_id,),
    ).fetchone()
    if row is None:
        raise AssertionError(f"missing identity {identity_id}")
    existing = str(row["public_key"] or "")
    if existing and existing != public_key:
        raise AssertionError("identity_public_key_mismatch")
    if not existing:
        conn.execute(
            """
            UPDATE identities
            SET public_key = ?, key_type = 'ed25519'
            WHERE identity_id = ?
            """,
            (public_key, identity_id),
        )
        conn.commit()
    signature = private_key.sign(str(challenge).encode("utf-8"))
    return base64.b64encode(signature).decode("ascii")
