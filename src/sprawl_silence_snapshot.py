"""A silence answer signed over the rooms this node stores.

The node has no wall table. A rented room is the box it stores, the thickness
it stores, and one wall whose id is ``bounds`` and whose bounds are that box.
Openings are empty. Boundary visibility and collision are not in the signature.
The node still refuses those edits while the room is rented or for rent.

The caller does not choose the rooms. The signature is the silence-snapshot-v1
text over those rooms. The identity server seals the same bytes. This module
does not load the identity server.
"""

from __future__ import annotations

import base64
import json
import os
import stat
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


_BOUND_KEYS = ("min_x", "min_y", "min_z", "max_x", "max_y", "max_z")


class SnapshotError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def silence_message(
    *,
    challenge_id: str,
    nonce: str,
    deadline_at: str,
    canonical_baseline: str,
) -> str:
    """The exact text a silence answer signs."""
    return json.dumps(
        {
            "kind": "silence-snapshot-v1",
            "challenge_id": challenge_id,
            "nonce": nonce,
            "deadline_at": deadline_at,
            "baseline": canonical_baseline,
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def canonical_baseline(baseline: dict[str, Any]) -> str:
    """The sealed reading, as text. A later check seals the same bytes."""
    return json.dumps(baseline, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def load_signing_key(path: Path) -> Ed25519PrivateKey:
    """The ed25519 key the owner publishes. A loose or missing file does not sign."""
    if path.is_symlink():
        raise SnapshotError("signing_key_unavailable")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as exc:
        raise SnapshotError("signing_key_unavailable") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise SnapshotError("signing_key_unavailable")
        if stat.S_IMODE(info.st_mode) & 0o077:
            raise SnapshotError("signing_key_unavailable")
        data = os.read(fd, 4096)
        if os.read(fd, 1):
            raise SnapshotError("signing_key_unavailable")
    finally:
        os.close(fd)
    try:
        if data.startswith(b"-----BEGIN"):
            key = serialization.load_pem_private_key(data, password=None)
            if not isinstance(key, Ed25519PrivateKey):
                raise SnapshotError("signing_key_unavailable")
            return key
        if len(data) != 32:
            raise SnapshotError("signing_key_unavailable")
        return Ed25519PrivateKey.from_private_bytes(data)
    except SnapshotError:
        raise
    except Exception as exc:
        raise SnapshotError("signing_key_unavailable") from exc


def reading(parcel_id: str, rooms: list[dict[str, Any]]) -> dict[str, Any]:
    parcel = str(parcel_id or "").strip()
    if not parcel:
        raise SnapshotError("rental_not_recorded")
    sealed: list[dict[str, Any]] = []
    for room in rooms:
        sealed.append(_room(room))
    if not sealed:
        raise SnapshotError("snapshot_unavailable")
    sealed.sort(key=lambda item: item["room_id"])
    return {"parcel_id": parcel, "rooms": sealed}


def sign_reading(
    *,
    private_key: Ed25519PrivateKey,
    parcel_id: str,
    rooms: list[dict[str, Any]],
    challenge_id: str,
    nonce: str,
    deadline_at: str,
) -> dict[str, Any]:
    challenge = str(challenge_id or "").strip()
    challenge_nonce = str(nonce or "").strip()
    deadline = str(deadline_at or "").strip()
    if not challenge or not challenge_nonce or not deadline:
        raise SnapshotError("challenge_invalid")
    baseline = reading(parcel_id, rooms)
    _accepted(baseline)
    message = silence_message(
        challenge_id=challenge,
        nonce=challenge_nonce,
        deadline_at=deadline,
        canonical_baseline=canonical_baseline(baseline),
    )
    signature = base64.b64encode(private_key.sign(message.encode("utf-8"))).decode("ascii")
    public = base64.b64encode(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
    ).decode("ascii")
    return {
        "parcel_id": str(parcel_id).strip(),
        "room_ids": [str(item["room_id"]) for item in baseline["rooms"]],
        "baseline": baseline,
        "challenge_id": challenge,
        "nonce": challenge_nonce,
        "deadline_at": deadline,
        "node_signature": signature,
        "public_key": public,
        "key_type": "ed25519",
    }


def _accepted(baseline: dict[str, Any]) -> None:
    """Refuse a reading the identity server would not seal."""
    seen: set[str] = set()
    for room in baseline["rooms"]:
        room_id = room["room_id"]
        if room_id in seen:
            raise SnapshotError("baseline_invalid")
        seen.add(room_id)
        bounds = room["bounds"]
        spans: list[bool] = []
        for low, high in (("min_x", "max_x"), ("min_y", "max_y"), ("min_z", "max_z")):
            start = Decimal(bounds[low])
            end = Decimal(bounds[high])
            if start > end:
                raise SnapshotError("baseline_invalid")
            spans.append(start < end)
        if not all(spans):
            raise SnapshotError("baseline_invalid")
        if Decimal(room["walls"][0]["thickness"]) < 0:
            raise SnapshotError("baseline_invalid")


def _room(room: dict[str, Any]) -> dict[str, Any]:
    room_id = str(room.get("room_id") or "").strip()
    if not room_id:
        raise SnapshotError("baseline_invalid")
    bounds = {key: _decimal_text(room.get(key)) for key in _BOUND_KEYS}
    return {
        "room_id": room_id,
        "bounds": bounds,
        "walls": [
            {
                "wall_id": "bounds",
                "thickness": _decimal_text(room.get("wall_thickness")),
                "openings": [],
                "bounds": dict(bounds),
            }
        ],
    }


def _decimal_text(value: Any) -> str:
    if isinstance(value, bool) or value is None:
        raise SnapshotError("baseline_invalid")
    if isinstance(value, float):
        raw = format(value, ".12g")
    elif isinstance(value, int):
        raw = str(value)
    elif isinstance(value, Decimal):
        raw = format(value, "f")
    elif isinstance(value, str):
        raw = value.strip()
    else:
        raise SnapshotError("baseline_invalid")
    if not raw:
        raise SnapshotError("baseline_invalid")
    try:
        number = Decimal(raw)
    except InvalidOperation as exc:
        raise SnapshotError("baseline_invalid") from exc
    if not number.is_finite():
        raise SnapshotError("baseline_invalid")
    rendered = format(number, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    if rendered in {"", "-0"}:
        return "0"
    return rendered
