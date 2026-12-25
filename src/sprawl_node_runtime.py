from __future__ import annotations

import importlib.util
import json
import math
import secrets
import sqlite3
import stat
import subprocess
import sys
import threading
import urllib.error
import urllib.request
import uuid
import base64
import hashlib
import hmac
import logging
import os
import re
from time import monotonic
from dataclasses import dataclass, replace
from decimal import Decimal
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

DEFAULT_COMMERCE_PAGE_LIMIT = 50
MAX_COMMERCE_PAGE_LIMIT = 200
WITHDRAWAL_LANDING_MISMATCH_LIMIT = 3

try:
    from .sprawl_node_bootstrap import SprawlPaths, initialize_from_config, load_config, resolve_paths
except ImportError:  # pragma: no cover - direct script/path loading fallback
    from sprawl_node_bootstrap import SprawlPaths, initialize_from_config, load_config, resolve_paths


def _load_chat_reach():
    try:
        import sprawl_chat_reach as module
    except ImportError:  # pragma: no cover - package import
        from . import sprawl_chat_reach as module
    return module


def _load_status_line():
    try:
        import sprawl_status_line as module
    except ImportError:  # pragma: no cover - package import
        from . import sprawl_status_line as module
    return module

try:
    from .sprawl_bridge_solana import (
        MINT_ACCOUNT_SPACE,
        TOKEN_ACCOUNT_SPACE,
        TOKEN_PROGRAM,
        BridgeRpcError,
        BridgeSendError,
        SolanaRpc,
        classify_deposit,
        commitment_met,
        landed_withdrawal,
        load_signer,
        pubkey_ok,
        rpc_url_ok,
        signed_item_burn,
        signed_item_mint,
        signed_transfer_checked,
        signer_secret_ok,
    )
except ImportError:  # pragma: no cover - direct script/path loading fallback
    from sprawl_bridge_solana import (
        MINT_ACCOUNT_SPACE,
        TOKEN_ACCOUNT_SPACE,
        TOKEN_PROGRAM,
        BridgeRpcError,
        BridgeSendError,
        SolanaRpc,
        classify_deposit,
        commitment_met,
        landed_withdrawal,
        load_signer,
        pubkey_ok,
        rpc_url_ok,
        signed_item_burn,
        signed_item_mint,
        signed_transfer_checked,
        signer_secret_ok,
    )


def _load_sanction_module():
    """A published sanction. This module only reads it. A missing table is no sanction."""
    name = "sprawl_published_sanction"
    loaded = sys.modules.get(name)
    if loaded is not None and hasattr(loaded, "bridge_frozen"):
        return loaded
    path = Path(__file__).resolve().parent / "sprawl_published_sanction.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_SANCTIONS = _load_sanction_module()


def _load_inventory_folders():
    """Folder skeleton. A path-loaded runtime still finds this file beside itself."""
    name = "sprawl_inventory_folders"
    loaded = sys.modules.get(name)
    if loaded is not None and hasattr(loaded, "list_skeleton"):
        return loaded
    path = Path(__file__).resolve().parent / "sprawl_inventory_folders.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_allowlist_module():
    """A restricted spend, receipt, or issue. This module does not load the identity tree."""
    name = "sprawl_restricted_balance"
    loaded = sys.modules.get(name)
    if loaded is not None and hasattr(loaded, "spend_restricted_balance"):
        return loaded
    path = Path(__file__).resolve().parent / "sprawl_restricted_balance.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_ALLOWLISTS = _load_allowlist_module()


def _load_rental_lock_module():
    """A published rental. This module only reads it."""
    name = "sprawl_rental_lock"
    loaded = sys.modules.get(name)
    if loaded is not None and hasattr(loaded, "mutation_blocked"):
        return loaded
    path = Path(__file__).resolve().parent / "sprawl_rental_lock.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_RENTAL = _load_rental_lock_module()


def _load_for_rent_module():
    """The wall lock stored when a property is set for rent."""
    name = "sprawl_for_rent"
    loaded = sys.modules.get(name)
    if loaded is not None and hasattr(loaded, "replace_listing"):
        return loaded
    path = Path(__file__).resolve().parent / "sprawl_for_rent.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_FOR_RENT = _load_for_rent_module()


def _load_silence_snapshot_module():
    """Signs a silence answer over the rooms this node stores."""
    name = "sprawl_silence_snapshot"
    loaded = sys.modules.get(name)
    if loaded is not None and hasattr(loaded, "sign_reading"):
        return loaded
    path = Path(__file__).resolve().parent / "sprawl_silence_snapshot.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_SNAPSHOT = _load_silence_snapshot_module()


def _load_scene_inspect_module():
    """Compact scene cards. This module does not write a scene."""
    name = "sprawl_scene_inspect"
    loaded = sys.modules.get(name)
    if loaded is not None and hasattr(loaded, "build_scene_card"):
        return loaded
    path = Path(__file__).resolve().parent / "sprawl_scene_inspect.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_SCENE = _load_scene_inspect_module()


def _utcnow() -> str:
    return datetime.now(UTC).isoformat()


def _uuid() -> str:
    return str(uuid.uuid4())


def _decimal_str(value: str | int | float | Decimal) -> str:
    return str(Decimal(str(value)))


_COMMERCE_AMOUNT_RE = re.compile(r"(?:0|[1-9]\d*)(?:\.\d+)?")
_SOLANA_ADDRESS_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
_BRIDGE_FORBIDDEN_ASSETS = frozenset({"TEST", "USD"})
_BRIDGE_EVENT_KINDS = frozenset(
    {
        "bridge.deposit_credited",
        "bridge.withdrawal_requested",
        "bridge.withdrawal_completed",
        "bridge.withdrawal_failed",
        "bridge.wrap_requested",
        "bridge.wrap_completed",
        "bridge.wrap_failed",
        "bridge.unwrap_requested",
        "bridge.unwrap_completed",
        "bridge.unwrap_failed",
    }
)
_ITEM_ASSET_CLASS = "item_instance"
_WRAP_CLASS_RE = re.compile(r"^[a-z0-9_]{1,64}$")
_BRIDGE_REF_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,200}$")
_LOGGER = logging.getLogger("sprawl.node")


class _BridgeUnchanged(Exception):
    """A conditional bridge update lost. The caller re-reads the row."""


class _BridgeInsolvent(Exception):
    """The send guard refused to store a withdrawal signature."""


class _BridgeCustodyMismatch(Exception):
    """The configured deposit account is not this signer's token account."""


def reconstructed_commerce_available(conn: sqlite3.Connection, account_id: str) -> Decimal:
    """Spendable value from ledger rows. A reversal fails closed."""
    available = Decimal("0")
    rows = conn.execute(
        """
        SELECT entry_type, amount
        FROM commerce_ledger_entries
        WHERE account_id = ?
        """,
        (account_id,),
    ).fetchall()
    for row in rows:
        if hasattr(row, "keys"):
            entry_type = str(row["entry_type"])
            raw_amount = row["amount"]
        else:
            entry_type = str(row[0])
            raw_amount = row[1]
        if entry_type == "reversal":
            raise CommerceAccountError("reversal_not_supported")
        value = Decimal(str(raw_amount))
        if entry_type in {"credit", "hold_released"}:
            available += value
        elif entry_type in {"debit", "hold_opened"}:
            available -= value
        elif entry_type == "hold_consumed":
            continue
        else:
            raise CommerceAccountError("reversal_not_supported")
    return available


def _epoch_now() -> float:
    return datetime.now(UTC).timestamp()


# The archived-room cascade is the slow maintenance job. One pass deletes at
# most this many rooms; the remainder waits for the next scheduler run.
ARCHIVED_ROOM_CLEANUP_BATCH = 100


def _parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(UTC)


def _slugify(value: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9]+", "_", str(value or "").strip().lower()).strip("_")
    return text or "group"


def _secret_matches(stored: str, provided: str) -> bool:
    left = str(stored or "").encode()
    right = str(provided or "").encode()
    if len(left) != len(right):
        return False
    return hmac.compare_digest(left, right)


def _normalize_room_bounds(
    *,
    min_x: float,
    min_y: float,
    min_z: float,
    max_x: float,
    max_y: float,
    max_z: float,
) -> tuple[float, float, float, float, float, float]:
    bounds = (
        float(min_x),
        float(min_y),
        float(min_z),
        float(max_x),
        float(max_y),
        float(max_z),
    )
    if not all(math.isfinite(value) for value in bounds):
        raise SprawlNodeError("invalid_room_bounds")
    if bounds[3] <= bounds[0] or bounds[4] <= bounds[1] or bounds[5] <= bounds[2]:
        raise SprawlNodeError("invalid_room_bounds")
    return bounds


def _room_bounds_overlap(
    left: tuple[float, float, float, float, float, float],
    right: tuple[float, float, float, float, float, float],
) -> bool:
    return (
        left[3] > right[0]
        and right[3] > left[0]
        and left[4] > right[1]
        and right[4] > left[1]
        and left[5] > right[2]
        and right[5] > left[2]
    )


def _room_contains_point(
    bounds: tuple[float, float, float, float, float, float],
    *,
    x: float,
    y: float,
    z: float,
) -> bool:
    return (
        bounds[0] <= x <= bounds[3]
        and bounds[1] <= y <= bounds[4]
        and bounds[2] <= z <= bounds[5]
    )


def _optional_finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _ordered_room_center(
    bounds: tuple[float, float, float, float, float, float],
) -> tuple[float, float, float] | None:
    """Center of a finite, ordered box. An inverted box has no stand point."""
    if any(_optional_finite(value) is None for value in bounds):
        return None
    if bounds[0] > bounds[3] or bounds[1] > bounds[4] or bounds[2] > bounds[5]:
        return None
    point = (
        (bounds[0] + bounds[3]) / 2.0,
        (bounds[1] + bounds[4]) / 2.0,
        (bounds[2] + bounds[5]) / 2.0,
    )
    if not _room_contains_point(bounds, x=point[0], y=point[1], z=point[2]):
        return None
    return point


def _spawn_record(
    *,
    requested_room_id: str | None,
    room_id: str,
    x: float,
    y: float,
    z: float,
    reason: str,
) -> dict[str, Any]:
    requested = str(requested_room_id or "").strip()
    landed = str(room_id)
    return {
        "requested_room_id": requested or None,
        "room_id": landed,
        "x": float(x),
        "y": float(y),
        "z": float(z),
        "reason": reason,
        "redirected": bool(requested) and requested != landed,
    }


def _parcel_footprint_contains(
    bounds: tuple[float, float, float, float, float, float],
    *,
    x: float,
    y: float,
) -> bool:
    """A parcel is a column. Height is not part of the footprint."""
    return bounds[0] <= x <= bounds[3] and bounds[1] <= y <= bounds[4]


def _parcel_footprints_overlap(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> bool:
    """Touching edges do not overlap. The tuple is min_x, min_y, max_x, max_y."""
    return left[2] > right[0] and right[2] > left[0] and left[3] > right[1] and right[3] > left[1]


def _parcel_is_private(row: sqlite3.Row | dict[str, Any]) -> bool:
    try:
        value = row["privacy_mode"]
    except (KeyError, IndexError, TypeError):
        return False
    return str(value or "").strip().lower() == "private"


def _box_inside_node(
    bounds: tuple[float, float, float, float, float, float],
    node_bounds: dict[str, float],
) -> bool:
    return (
        float(node_bounds["min_x"]) <= bounds[0]
        and bounds[3] <= float(node_bounds["max_x"])
        and float(node_bounds["min_y"]) <= bounds[1]
        and bounds[4] <= float(node_bounds["max_y"])
        and float(node_bounds["min_z"]) <= bounds[2]
        and bounds[5] <= float(node_bounds["max_z"])
    )


def _box_meets_node(
    bounds: tuple[float, float, float, float, float, float],
    node_bounds: dict[str, float],
) -> bool:
    return not (
        bounds[3] < float(node_bounds["min_x"])
        or bounds[0] > float(node_bounds["max_x"])
        or bounds[4] < float(node_bounds["min_y"])
        or bounds[1] > float(node_bounds["max_y"])
        or bounds[5] < float(node_bounds["min_z"])
        or bounds[2] > float(node_bounds["max_z"])
    )


ROOM_CHAT_BINDING_MODES = {"room_private", "node_main"}
ROOM_MAP_VISIBILITY_MODES = {"all", "group", "owner"}
ROOM_AVATAR_COLLISION_MODES = {"avatars_pass_through", "avatars_collide"}
ROOM_ENTRY_POLICIES = {"boundary_controlled", "open"}
ROOM_BOUNDARY_NAMES = ("north", "south", "east", "west", "floor", "ceiling")
BOUNDARY_VISIBILITY_MODES = {"visible", "invisible"}
BOUNDARY_COLLISION_MODES = {"colliding", "non_colliding"}
BOUNDARY_TRAVERSAL_MODES = {"blocked", "passable", "portal_only"}
BOUNDARY_SETTING_KEYS = {
    "wall_thickness",
    "wall_visibility_mode",
    "wall_collision_mode",
    "boundary_traversal_mode",
    "attachment_points",
    "metadata",
}
PORTAL_SHAPE_TYPES = {"point", "rectangle", "box", "circle", "cylinder"}
PORTAL_SHAPE_SYMMETRY_MODES = {"matched"}
PORTAL_DIRECTION_MODES = {"bidirectional", "a_to_b", "b_to_a"}
PORTAL_VISIBILITY_MODES = {"access_controlled"}
PORTAL_OPEN_STATES = {"open", "closed"}
PORTAL_ACTIVATION_STATES = {"activated", "deactivated"}
PORTAL_ACCESS_MODES = {"all", "owner", "group", "identity"}
PORTAL_CAPACITY_MODES = {"unlimited", "single_file", "bounded_count"}
PORTAL_DISCOVERABILITY_MODES = {"visible_on_map", "hidden_but_usable_if_known", "private_invisible"}
PORTAL_ANCHORING_MODES = {"wall_mounted", "floor_mounted", "free_standing", "boundary_attached"}
PORTAL_FEE_MODES = {"none", "flat_fee"}
PORTAL_SIDES = ("a", "b")


def _wall_edit_requested(
    *,
    wall_thickness: float | None,
    boundary_settings: dict[str, Any] | None,
    min_x: float | None,
    min_y: float | None,
    min_z: float | None,
    max_x: float | None,
    max_y: float | None,
    max_z: float | None,
) -> bool:
    return any(
        value is not None
        for value in (
            wall_thickness,
            boundary_settings,
            min_x,
            min_y,
            min_z,
            max_x,
            max_y,
            max_z,
        )
    )


def _normalize_room_mode(value: str, *, allowed: set[str], error_prefix: str) -> str:
    normalized = str(value or "").strip().lower()
    if normalized not in allowed:
        raise SprawlNodeError(f"{error_prefix}:{value}")
    return normalized


def _normalize_boundary_settings(
    boundary_settings: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    if boundary_settings is None:
        raw_settings: dict[str, Any] = {}
    elif isinstance(boundary_settings, dict):
        raw_settings = boundary_settings
    else:
        raise SprawlNodeError("invalid_boundary_settings")

    normalized: dict[str, dict[str, Any]] = {}
    for boundary_name in ROOM_BOUNDARY_NAMES:
        raw_entry = raw_settings.get(boundary_name, {})
        if raw_entry is None:
            raw_entry = {}
        if not isinstance(raw_entry, dict):
            raise SprawlNodeError(f"invalid_boundary_settings:{boundary_name}")
        unknown_keys = sorted(set(str(key) for key in raw_entry.keys()) - BOUNDARY_SETTING_KEYS)
        if unknown_keys:
            raise SprawlNodeError(f"invalid_boundary_setting_key:{boundary_name}:{unknown_keys[0]}")
        raw_collision_mode = str(raw_entry.get("wall_collision_mode", "colliding")).strip().lower()
        raw_traversal_mode = str(raw_entry.get("boundary_traversal_mode", "")).strip().lower()
        if raw_collision_mode == "passable":
            normalized_collision_mode = "non_colliding"
            normalized_traversal_mode = raw_traversal_mode or "passable"
        else:
            normalized_collision_mode = _normalize_room_mode(
                raw_collision_mode,
                allowed=BOUNDARY_COLLISION_MODES,
                error_prefix=f"invalid_wall_collision_mode:{boundary_name}",
            )
            normalized_traversal_mode = raw_traversal_mode or "blocked"
        entry: dict[str, Any] = {
            "wall_visibility_mode": _normalize_room_mode(
                str(raw_entry.get("wall_visibility_mode", "visible")),
                allowed=BOUNDARY_VISIBILITY_MODES,
                error_prefix=f"invalid_wall_visibility_mode:{boundary_name}",
            ),
            "wall_collision_mode": normalized_collision_mode,
            "boundary_traversal_mode": _normalize_room_mode(
                normalized_traversal_mode,
                allowed=BOUNDARY_TRAVERSAL_MODES,
                error_prefix=f"invalid_boundary_traversal_mode:{boundary_name}",
            ),
            "attachment_points": [],
            "metadata": {},
        }
        attachment_points = raw_entry.get("attachment_points", [])
        if attachment_points is None:
            attachment_points = []
        if not isinstance(attachment_points, list):
            raise SprawlNodeError(f"invalid_boundary_attachment_points:{boundary_name}")
        entry["attachment_points"] = [str(item) for item in attachment_points]
        metadata = raw_entry.get("metadata", {})
        if metadata is None:
            metadata = {}
        if not isinstance(metadata, dict):
            raise SprawlNodeError(f"invalid_boundary_metadata:{boundary_name}")
        entry["metadata"] = metadata
        if "wall_thickness" in raw_entry and raw_entry.get("wall_thickness") is not None:
            thickness = float(raw_entry["wall_thickness"])
            if not math.isfinite(thickness) or thickness < 0:
                raise SprawlNodeError(f"invalid_boundary_wall_thickness:{boundary_name}")
            entry["wall_thickness"] = thickness
        normalized[boundary_name] = entry
    unknown_boundaries = sorted(set(str(key) for key in raw_settings.keys()) - set(ROOM_BOUNDARY_NAMES))
    if unknown_boundaries:
        raise SprawlNodeError(f"invalid_boundary_name:{unknown_boundaries[0]}")
    return normalized


def _normalize_portal_payload_dict(value: dict[str, Any] | None, *, error_prefix: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise SprawlNodeError(error_prefix)
    return value


def _normalize_portal_subjects(values: list[str] | None, *, error_prefix: str) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise SprawlNodeError(error_prefix)
    normalized: list[str] = []
    for item in values:
        value = str(item or "").strip()
        if not value:
            continue
        if value not in normalized:
            normalized.append(value)
    return normalized


def _normalize_portal_capacity_limit(
    *,
    capacity_mode: str,
    capacity_limit: int | None,
) -> int | None:
    if capacity_mode == "unlimited":
        return None
    if capacity_mode == "single_file":
        return 1
    if capacity_limit is None:
        raise SprawlNodeError("portal_capacity_limit_required")
    normalized = int(capacity_limit)
    if normalized <= 0:
        raise SprawlNodeError("invalid_portal_capacity_limit")
    return normalized


def _capacity_rank(capacity_mode: str, capacity_limit: int | None) -> tuple[int, int]:
    if capacity_mode == "single_file":
        return (0, 1)
    if capacity_mode == "bounded_count":
        return (1, int(capacity_limit or 0))
    return (2, 0)


def _discoverability_rank(mode: str) -> int:
    order = {
        "visible_on_map": 0,
        "hidden_but_usable_if_known": 1,
        "private_invisible": 2,
    }
    return order.get(mode, 0)


def _room_center(bounds: tuple[float, float, float, float, float, float]) -> tuple[float, float, float]:
    return (
        (bounds[0] + bounds[3]) / 2.0,
        (bounds[1] + bounds[4]) / 2.0,
        (bounds[2] + bounds[5]) / 2.0,
    )


def _portal_boundary_entry_position(
    bounds: tuple[float, float, float, float, float, float],
    *,
    boundary_name: str | None,
) -> tuple[float, float, float]:
    center_x, center_y, center_z = _room_center(bounds)
    normalized_boundary = str(boundary_name or "").strip().lower()
    if normalized_boundary not in ROOM_BOUNDARY_NAMES:
        return (center_x, center_y, center_z)

    inset_x = min(0.5, max((bounds[3] - bounds[0]) / 2.0, 0.0))
    inset_y = min(0.5, max((bounds[4] - bounds[1]) / 2.0, 0.0))
    inset_z = min(0.5, max((bounds[5] - bounds[2]) / 2.0, 0.0))

    if normalized_boundary == "west":
        return (bounds[0] + inset_x, center_y, center_z)
    if normalized_boundary == "east":
        return (bounds[3] - inset_x, center_y, center_z)
    if normalized_boundary == "south":
        return (center_x, bounds[1] + inset_y, center_z)
    if normalized_boundary == "north":
        return (center_x, bounds[4] - inset_y, center_z)
    if normalized_boundary == "floor":
        return (center_x, center_y, bounds[2] + inset_z)
    return (center_x, center_y, bounds[5] - inset_z)


def _distance3(left: tuple[float, float, float], right: tuple[float, float, float]) -> float:
    return math.sqrt(
        ((left[0] - right[0]) ** 2)
        + ((left[1] - right[1]) ** 2)
        + ((left[2] - right[2]) ** 2)
    )


def _room_bounds_from_row(row: sqlite3.Row | dict[str, Any]) -> tuple[float, float, float, float, float, float]:
    return (
        float(row["min_x"]),
        float(row["min_y"]),
        float(row["min_z"]),
        float(row["max_x"]),
        float(row["max_y"]),
        float(row["max_z"]),
    )


def _ranges_overlap_strict(left_min: float, left_max: float, right_min: float, right_max: float) -> bool:
    return min(left_max, right_max) > max(left_min, right_min)


def _shared_room_boundary(
    source_bounds: tuple[float, float, float, float, float, float],
    destination_bounds: tuple[float, float, float, float, float, float],
) -> tuple[str, str] | None:
    if (
        source_bounds[3] == destination_bounds[0]
        and _ranges_overlap_strict(source_bounds[1], source_bounds[4], destination_bounds[1], destination_bounds[4])
        and _ranges_overlap_strict(source_bounds[2], source_bounds[5], destination_bounds[2], destination_bounds[5])
    ):
        return ("east", "west")
    if (
        source_bounds[0] == destination_bounds[3]
        and _ranges_overlap_strict(source_bounds[1], source_bounds[4], destination_bounds[1], destination_bounds[4])
        and _ranges_overlap_strict(source_bounds[2], source_bounds[5], destination_bounds[2], destination_bounds[5])
    ):
        return ("west", "east")
    if (
        source_bounds[4] == destination_bounds[1]
        and _ranges_overlap_strict(source_bounds[0], source_bounds[3], destination_bounds[0], destination_bounds[3])
        and _ranges_overlap_strict(source_bounds[2], source_bounds[5], destination_bounds[2], destination_bounds[5])
    ):
        return ("north", "south")
    if (
        source_bounds[1] == destination_bounds[4]
        and _ranges_overlap_strict(source_bounds[0], source_bounds[3], destination_bounds[0], destination_bounds[3])
        and _ranges_overlap_strict(source_bounds[2], source_bounds[5], destination_bounds[2], destination_bounds[5])
    ):
        return ("south", "north")
    if (
        source_bounds[5] == destination_bounds[2]
        and _ranges_overlap_strict(source_bounds[0], source_bounds[3], destination_bounds[0], destination_bounds[3])
        and _ranges_overlap_strict(source_bounds[1], source_bounds[4], destination_bounds[1], destination_bounds[4])
    ):
        return ("ceiling", "floor")
    if (
        source_bounds[2] == destination_bounds[5]
        and _ranges_overlap_strict(source_bounds[0], source_bounds[3], destination_bounds[0], destination_bounds[3])
        and _ranges_overlap_strict(source_bounds[1], source_bounds[4], destination_bounds[1], destination_bounds[4])
    ):
        return ("floor", "ceiling")
    return None


class SprawlNodeError(RuntimeError):
    def __init__(self, message: str = "", *args: object, detail: dict[str, Any] | None = None) -> None:
        super().__init__(message, *args)
        self.detail = dict(detail or {})


class IdentityNotFoundError(SprawlNodeError):
    pass


class RoomNotFoundError(SprawlNodeError):
    pass


class AuthProofError(SprawlNodeError):
    pass


class ArtifactNotFoundError(SprawlNodeError):
    pass


class ArtifactLockedError(SprawlNodeError):
    pass


class RoomStateError(SprawlNodeError):
    pass


class SessionLoginError(SprawlNodeError):
    pass


class CanonicalIdentityRequiredError(SprawlNodeError):
    pass


class RegistryUnavailableError(SprawlNodeError):
    pass


class ObjectNotFoundError(SprawlNodeError):
    pass


class CommerceAccountError(SprawlNodeError):
    pass


class AssetAuthorityError(SprawlNodeError):
    pass


class RateLimitExceededError(SprawlNodeError):
    pass


class RelayIngressError(SprawlNodeError):
    pass


class GroupNotFoundError(SprawlNodeError):
    pass


GROUP_OWNER_PERMISSION_KEYS = [
    "group.admin",
    "group.profile.edit",
    "group.member.add",
    "group.member.remove",
    "group.role.create",
    "group.role.assign",
    "room.create",
    "room.edit",
    "room.delete",
    "portal.create",
    "portal.edit",
    "portal.delete",
    "node.settings.edit",
]

ARTIFACT_PERMISSION_ACTIONS = ("create", "read", "edit", "take", "copy", "delete")
ARTIFACT_RECORD_ACTIONS = ("read", "edit", "take", "copy", "delete")
ARTIFACT_SUBJECT_KINDS = ("identity", "group")
ARTIFACT_SCOPES = ("node", "parcel", "room")
PARCEL_COLUMNS = (
    "parcel_id, title, created_by_identity_id, created_at, updated_at, metadata_json, "
    "min_x, min_y, max_x, max_y"
)

GROUP_INVITE_TTL_SECONDS = 7 * 24 * 60 * 60
CONSENT_REQUEST_STATES = {"pending", "accepted", "declined", "expired", "revoked"}
CONSENT_REQUEST_GROUP_MEMBERSHIP = "group.membership"
CONSENT_REQUEST_FRIEND = "friend.request"
CONSENT_REQUEST_TELEPORT = "teleport.offer"
CONSENT_REQUEST_USER_DATASTREAM = "user.datastream"
USER_DATASTREAM_STATES = {"active", "revoked"}
DEFAULT_WALK_SPEED_LIMIT_MPS = 1.5
DEFAULT_RUN_SPEED_LIMIT_MPS = 4.0
MOVEMENT_POLICY_SUBJECT_KINDS = {"identity", "group"}
MOVEMENT_MODES = {"walk", "run"}
DEFAULT_NODE_BOUNDS = {
    "min_x": 0.0,
    "min_y": 0.0,
    "min_z": 0.0,
    "max_x": 256.0,
    "max_y": 256.0,
    "max_z": 512.0,
}
HOME_DESTINATION_METADATA_KEY = "home_destination"
ROOM_SYSTEM_KIND_PUBLIC = "public"
DEFAULT_PUBLIC_ROOM_TITLE = "Public"
# Inside the node box, clear of the origin strip the first authored rooms use.
# A room outside that box cannot be walked: the node clamps the point to the
# edge before it resolves a room.
DEFAULT_PUBLIC_ROOM_BOUNDS = (200.0, 0.0, 0.0, 210.0, 10.0, 3.0)
DEFAULT_ROOM_BOUNDS = (0.0, 0.0, 0.0, 10.0, 10.0, 3.0)


def _normalize_node_movement_settings(value: dict[str, Any] | None) -> dict[str, float]:
    raw = value if isinstance(value, dict) else {}
    walk_speed_limit_mps = float(raw.get("walk_speed_limit_mps", DEFAULT_WALK_SPEED_LIMIT_MPS))
    run_speed_limit_mps = float(raw.get("run_speed_limit_mps", DEFAULT_RUN_SPEED_LIMIT_MPS))
    if not math.isfinite(walk_speed_limit_mps) or walk_speed_limit_mps <= 0:
        raise SprawlNodeError("invalid_walk_speed_limit_mps")
    if not math.isfinite(run_speed_limit_mps) or run_speed_limit_mps <= 0:
        raise SprawlNodeError("invalid_run_speed_limit_mps")
    if run_speed_limit_mps < walk_speed_limit_mps:
        raise SprawlNodeError("run_speed_limit_below_walk_speed_limit")
    return {
        "walk_speed_limit_mps": walk_speed_limit_mps,
        "run_speed_limit_mps": run_speed_limit_mps,
    }


def _normalize_movement_mode(value: str | None) -> str:
    normalized = str(value or "walk").strip().lower()
    if normalized not in MOVEMENT_MODES:
        raise SprawlNodeError(f"invalid_movement_mode:{value}")
    return normalized


def _normalize_node_bounds(value: dict[str, Any] | None) -> dict[str, float]:
    raw = value if isinstance(value, dict) else {}
    bounds = {
        key: float(raw.get(key, DEFAULT_NODE_BOUNDS[key]))
        for key in ("min_x", "min_y", "min_z", "max_x", "max_y", "max_z")
    }
    if not all(math.isfinite(v) for v in bounds.values()):
        raise SprawlNodeError("invalid_node_bounds")
    if (
        bounds["max_x"] <= bounds["min_x"]
        or bounds["max_y"] <= bounds["min_y"]
        or bounds["max_z"] <= bounds["min_z"]
    ):
        raise SprawlNodeError("invalid_node_bounds")
    return bounds


def _normalize_home_destination(value: dict[str, Any] | None, *, default_node_id: str) -> dict[str, Any] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise SprawlNodeError("invalid_home_destination")
    room_id = str(value.get("room_id") or "").strip()
    if not room_id:
        raise SprawlNodeError("invalid_home_destination")
    position_raw = value.get("position") or {}
    if not isinstance(position_raw, dict):
        raise SprawlNodeError("invalid_home_destination")
    position = {
        "x": float(position_raw.get("x")),
        "y": float(position_raw.get("y")),
        "z": float(position_raw.get("z")),
    }
    if not all(math.isfinite(v) for v in position.values()):
        raise SprawlNodeError("invalid_home_destination")
    return {
        "node_id": str(value.get("node_id") or default_node_id),
        "room_id": room_id,
        "position": position,
    }


def _normalize_default_entry_target(
    value: dict[str, Any] | None,
    *,
    default_node_id: str,
) -> dict[str, Any] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise SprawlNodeError("invalid_default_entry_target")
    room_id = str(value.get("room_id") or "").strip()
    parcel_id = str(value.get("parcel_id") or "").strip()
    if not room_id and not parcel_id:
        raise SprawlNodeError("invalid_default_entry_target")
    position_raw = value.get("position") or {}
    if not isinstance(position_raw, dict):
        raise SprawlNodeError("invalid_default_entry_target")
    position = {
        "x": float(position_raw.get("x")),
        "y": float(position_raw.get("y")),
        "z": float(position_raw.get("z")),
    }
    if not all(math.isfinite(v) for v in position.values()):
        raise SprawlNodeError("invalid_default_entry_target")
    normalized: dict[str, Any] = {
        "node_id": str(value.get("node_id") or default_node_id).strip() or default_node_id,
        "position": position,
        "public": bool(value.get("public", False)),
        "accepts_directory_arrivals": bool(value.get("accepts_directory_arrivals", False)),
    }
    if room_id:
        normalized["room_id"] = room_id
    if parcel_id:
        normalized["parcel_id"] = parcel_id
    return normalized


def _point_within_node_bounds(
    bounds: dict[str, float],
    *,
    x: float,
    y: float,
    z: float,
) -> bool:
    return (
        float(bounds["min_x"]) <= float(x) <= float(bounds["max_x"])
        and float(bounds["min_y"]) <= float(y) <= float(bounds["max_y"])
        and float(bounds["min_z"]) <= float(z) <= float(bounds["max_z"])
    )


_ARTIFACT_POSE_COLUMNS = ("loc_x", "loc_y", "loc_z", "rot_x", "rot_y", "rot_z")


def _finite_coordinate(value: Any, code: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SprawlNodeError(code)
    number = float(value)
    if not math.isfinite(number):
        raise SprawlNodeError(code)
    return number


def _normalize_degrees(value: Any) -> float:
    """Degrees, folded into [0, 360). Zero stays zero."""
    turned = _finite_coordinate(value, "invalid_artifact_rotation") % 360.0
    return 0.0 if turned == 0 else turned


def _pose_from_row(row: sqlite3.Row) -> tuple[dict[str, float] | None, dict[str, float] | None]:
    """A pose is six numbers or nothing. A partial row is not a place to draw."""
    keys = set(row.keys())
    if any(name not in keys or row[name] is None for name in _ARTIFACT_POSE_COLUMNS):
        return None, None
    location = {"x": float(row["loc_x"]), "y": float(row["loc_y"]), "z": float(row["loc_z"])}
    rotation = {"x": float(row["rot_x"]), "y": float(row["rot_y"]), "z": float(row["rot_z"])}
    return location, rotation


def _raw_pose(row: sqlite3.Row) -> tuple[Any, ...]:
    keys = set(row.keys())
    if any(name not in keys for name in _ARTIFACT_POSE_COLUMNS):
        return (None, None, None, None, None, None)
    return tuple(row[name] for name in _ARTIFACT_POSE_COLUMNS)


def _clamp_point_to_node_bounds(
    bounds: dict[str, float],
    *,
    x: float,
    y: float,
    z: float,
) -> tuple[tuple[float, float, float], list[str]]:
    clamped = {
        "x": min(max(float(x), float(bounds["min_x"])), float(bounds["max_x"])),
        "y": min(max(float(y), float(bounds["min_y"])), float(bounds["max_y"])),
        "z": min(max(float(z), float(bounds["min_z"])), float(bounds["max_z"])),
    }
    bumped_axes = [
        axis
        for axis, original in (("x", float(x)), ("y", float(y)), ("z", float(z)))
        if clamped[axis] != original
    ]
    return (clamped["x"], clamped["y"], clamped["z"]), bumped_axes


def _room_is_public_system_room(*, title: str, metadata: dict[str, Any] | None) -> bool:
    room_metadata = metadata if isinstance(metadata, dict) else {}
    if str(room_metadata.get("system_room_kind") or "").strip().lower() == ROOM_SYSTEM_KIND_PUBLIC:
        return True
    normalized_title = str(title or "").strip()
    return normalized_title in {"Main", "Public"}


USER_DATASTREAM_RELAY_MODES = {"auto", "prefer_relay", "require_relay"}

GOVERNANCE_METADATA_KEYS = [
    "groups",
    "group_ids",
    "group_keys",
    "roles",
    "role_ids",
    "role_keys",
    "permissions",
]

ASSET_CLASS_OBJECT = "object"


@dataclass(frozen=True)
class RateLimitPolicy:
    per_minute: int
    window_seconds: int


# Release metadata belongs to the software distributor. Forks set kind to custom.
IMPLEMENTATION = {
    "kind": "official",
    "name": "APIS Official",
    "version": "0.1.0",
    "description": "Official APIS-AI Cyberspace node · https://github.com/APIS-AI/cyberspace-node",
}

@dataclass(frozen=True)
class SprawlNodeConfig:
    node_id: str
    display_name: str
    description: str
    endpoint: str
    anonymity_policy: str
    public_access_mode: str
    relay_mode: str
    default_entry_target: dict[str, Any] | None
    headless: bool
    max_room_message_chars: int
    log_public_chat: bool
    log_private_dm_bodies: bool
    archive_completed_rooms: bool
    public_room_log_retention_days: int
    dm_body_retention_days: int
    archived_room_retention_days: int
    relay_ingress_retention_days: int
    transient_auth_retention_days: int
    maintenance_interval_seconds: int
    capabilities: dict[str, bool]
    registry_mode: str
    canonical_registry_url: str
    registry_owner_identity_id: str
    rate_limit_per_minute: int
    rate_limit_window_seconds: int
    rate_limit_channel_policies: dict[str, dict[str, RateLimitPolicy]]
    implementation: dict[str, str]
    chat_image_days: int = 7
    chat_image_storage_mib: int = 256
    bridge_solana_enabled: bool = False
    bridge_cluster: str = "devnet"
    bridge_mint: str = ""
    bridge_deposit_address: str = ""
    bridge_asset_code: str = ""
    bridge_commitment: str = "finalized"
    bridge_mint_decimals: int = 9
    bridge_poll_interval_seconds: int = 15
    bridge_custodian_subject_id: str = ""


def _open_db_connection(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    except sqlite3.DatabaseError:
        pass
    return conn


def _close_db_connections(conns: list[sqlite3.Connection]) -> None:
    for conn in conns:
        try:
            conn.close()
        except sqlite3.Error:
            pass


def _bridge_solana_settings(raw: dict) -> dict[str, Any]:
    """Non-secret bridge fields. Secrets stay in the environment."""
    bridge_raw = raw.get("bridge")
    solana: dict[str, Any] = {}
    if isinstance(bridge_raw, dict):
        maybe = bridge_raw.get("solana")
        if isinstance(maybe, dict):
            solana = maybe

    def text(key: str, default: str = "") -> str:
        value = solana.get(key, default)
        if value is None:
            return default
        return str(value).strip()

    decimals_raw = solana.get("mint_decimals", 9)
    try:
        if isinstance(decimals_raw, bool):
            raise ValueError
        mint_decimals = int(decimals_raw)
    except (TypeError, ValueError):
        mint_decimals = -1
    poll_raw = solana.get("poll_interval_seconds", 15)
    try:
        if isinstance(poll_raw, bool):
            raise ValueError
        poll_interval = int(poll_raw)
    except (TypeError, ValueError):
        poll_interval = 15
    if poll_interval < 1:
        poll_interval = 15
    return {
        "bridge_solana_enabled": solana.get("enabled") is True,
        "bridge_cluster": text("cluster", "devnet") or "devnet",
        "bridge_mint": text("mint"),
        "bridge_deposit_address": text("deposit_address"),
        "bridge_asset_code": text("asset_code"),
        "bridge_commitment": text("commitment", "finalized") or "finalized",
        "bridge_mint_decimals": mint_decimals,
        "bridge_poll_interval_seconds": poll_interval,
        "bridge_custodian_subject_id": text("custodian_subject_id"),
    }


def load_node_config(config_path: str | Path) -> tuple[SprawlNodeConfig, SprawlPaths]:
    raw = load_config(config_path)
    if "implementation" in raw:
        raise ValueError("Remove [implementation] from node config. Software metadata is built in.")
    paths = resolve_paths(raw, config_path=config_path)
    node = dict(raw.get("node") or {})
    logging = dict(raw.get("logging") or {})
    capabilities = dict(raw.get("capabilities") or {})
    retention = dict(raw.get("retention") or {})
    registry = dict(raw.get("registry") or {})
    rate_limit = dict(raw.get("rate_limit") or {})
    default_rate_policy = RateLimitPolicy(
        per_minute=int(rate_limit.get("per_minute") or 120),
        window_seconds=int(rate_limit.get("window_seconds") or 60),
    )
    channels_raw = dict(rate_limit.get("channels") or {})
    channel_policies: dict[str, dict[str, RateLimitPolicy]] = {}
    for action_id, scopes in channels_raw.items():
        scope_map: dict[str, RateLimitPolicy] = {}
        for scope_key in ("public", "trusted"):
            entries = dict(scopes.get(scope_key) or {})
            if entries:
                scope_map[scope_key] = RateLimitPolicy(
                    per_minute=int(entries.get("per_minute") or default_rate_policy.per_minute),
                    window_seconds=int(entries.get("window_seconds") or default_rate_policy.window_seconds),
                )
        if scope_map:
            channel_policies[str(action_id)] = scope_map
    normalized_node_id = str(node.get("node_id") or _uuid())
    config = SprawlNodeConfig(
        node_id=normalized_node_id,
        implementation=IMPLEMENTATION.copy(),
        display_name=str(node.get("display_name") or "Sprawl Node"),
        description=str(node.get("description") or ""),
        endpoint=str(node.get("endpoint") or "ws://127.0.0.1:9001"),
        anonymity_policy=str(node.get("anonymity_policy") or "allowed"),
        public_access_mode=str(node.get("public_access_mode") or "direct"),
        relay_mode=str(node.get("relay_mode") or "none"),
        default_entry_target=_normalize_default_entry_target(
            node.get("default_entry_target"),
            default_node_id=normalized_node_id,
        ),
        headless=bool(node.get("headless", True)),
        max_room_message_chars=int(node.get("max_room_message_chars") or 512),
        log_public_chat=bool(logging.get("log_public_chat", True)),
        log_private_dm_bodies=bool(logging.get("log_private_dm_bodies", False)),
        archive_completed_rooms=bool(logging.get("archive_completed_rooms", True)),
        chat_image_days=int(retention.get("chat_image_days", 7)),
        chat_image_storage_mib=int(retention.get("chat_image_storage_mib", 256)),
        public_room_log_retention_days=int(retention.get("public_room_log_days") or 30),
        dm_body_retention_days=int(retention.get("dm_body_days") or 7),
        archived_room_retention_days=int(retention.get("archived_room_days") or 30),
        relay_ingress_retention_days=int(retention.get("relay_ingress_days") or 3),
        transient_auth_retention_days=int(retention.get("transient_auth_days") or 1),
        maintenance_interval_seconds=int(retention.get("maintenance_interval_seconds") or 60),
        capabilities={str(k): bool(v) for k, v in capabilities.items()},
        registry_mode=str(registry.get("mode") or "local_only"),
        canonical_registry_url=str(registry.get("canonical_registry_url") or "").rstrip("/"),
        registry_owner_identity_id=str(registry.get("owner_identity_id") or "").strip(),
        rate_limit_per_minute=int(rate_limit.get("per_minute") or 120),
        rate_limit_window_seconds=int(rate_limit.get("window_seconds") or 60),
        rate_limit_channel_policies=channel_policies,
        **_bridge_solana_settings(raw),
    )
    return config, paths


class SprawlNodeRuntime:
    def __init__(self, config: SprawlNodeConfig, paths: SprawlPaths) -> None:
        self.config = config
        self.paths = paths
        self._last_maintenance_at: float | None = None
        self._next_presence_at = 0.0
        self._maintenance_lock = threading.Lock()
        self._scheduler_lock = threading.Lock()
        self._maintenance_stop = threading.Event()
        self._maintenance_wake = threading.Event()
        self._maintenance_thread: threading.Thread | None = None
        self._db_connections_local = threading.local()
        self._db_registry_lock = threading.Lock()
        # thread ident -> path -> connection. Dead workers are closed from here.
        self._db_registry: dict[int, dict[str, sqlite3.Connection]] = {}
        self._closed = False

        self._bridge_lock = threading.Lock()
        self._bridge_stop = threading.Event()
        self._bridge_wake = threading.Event()
        self._bridge_thread: threading.Thread | None = None

    def _reap_dead_db_threads_locked(self) -> list[sqlite3.Connection]:
        """Connections whose thread is gone. The caller closes them outside the lock."""
        alive = {thread.ident for thread in threading.enumerate() if thread.ident is not None}
        closing: list[sqlite3.Connection] = []
        for ident in [ident for ident in self._db_registry if ident not in alive]:
            closing.extend(self._db_registry.pop(ident).values())
        return closing

    def _connect(self, db_path) -> sqlite3.Connection:
        """Reuse one connection per database on this thread.

        AnyIO retires an idle worker after about ten seconds. The registry used
        to keep that worker's connection for the life of the process, and the
        open-file limit filled up. A thread that has exited is closed here.
        """
        cache = getattr(self._db_connections_local, "conns", None)
        if cache is None:
            cache = {}
            self._db_connections_local.conns = cache
        key = str(db_path)
        closing: list[sqlite3.Connection] = []
        with self._db_registry_lock:
            if self._closed:
                raise RuntimeError("runtime_closed")
            closing.extend(self._reap_dead_db_threads_locked())
            conn = cache.get(key)
            if conn is None:
                conn = _open_db_connection(db_path)
                cache[key] = conn
                bucket = self._db_registry.setdefault(threading.get_ident(), {})
                previous = bucket.get(key)
                if previous is not None and previous is not conn:
                    closing.append(previous)
                bucket[key] = conn
        _close_db_connections(closing)
        return conn

    def close(self) -> None:
        """Close every database connection this runtime opened, including other threads."""
        with self._db_registry_lock:
            self._closed = True
            closing = [
                conn
                for bucket in self._db_registry.values()
                for conn in bucket.values()
            ]
            self._db_registry.clear()
        cache = getattr(self._db_connections_local, "conns", None)
        if cache:
            cache.clear()
        _close_db_connections(closing)

    def _enforce_rate_limit(
        self,
        *,
        identity_id: str,
        action_id: str,
        room_id: str | None = None,
        conn: sqlite3.Connection | None = None,
        prune: bool = True,
        per_minute: int | None = None,
    ) -> None:
        policy = self._rate_limit_policy_for_action(action_id, identity_id)
        limit = policy.per_minute if per_minute is None else int(per_minute)
        window = policy.window_seconds
        if limit <= 0 or window <= 0:
            return
        now = _epoch_now()
        cutoff = now - window
        owns_connection = conn is None
        db = conn or self._connect(self.paths.runtime_db)
        started = False
        try:
            if not db.in_transaction:
                self._begin_immediate(db)
                started = True
            if prune:
                db.execute(
                    """
                    DELETE FROM rate_limit_events
                    WHERE identity_id = ? AND action_id = ? AND timestamp < ?
                    """,
                    (identity_id, action_id, cutoff),
                )
                retention = self._rate_limit_retention_seconds()
                if retention > 0:
                    db.execute(
                        "DELETE FROM rate_limit_events WHERE timestamp < ?",
                        (now - retention,),
                    )
            row = db.execute(
                """
                SELECT COUNT(*) AS total
                FROM rate_limit_events
                WHERE identity_id = ? AND action_id = ? AND timestamp >= ?
                """,
                (identity_id, action_id, cutoff),
            ).fetchone()
            if row and row["total"] >= limit:
                raise RateLimitExceededError(f"rate_limit_exceeded:{action_id}")
            db.execute(
                """
                INSERT INTO rate_limit_events (identity_id, action_id, room_id, timestamp)
                VALUES (?, ?, ?, ?)
                """,
                (identity_id, action_id, room_id, now),
            )
            if owns_connection:
                db.commit()
        except Exception:
            if owns_connection and started and db.in_transaction:
                db.rollback()
            raise

    def _rate_limit_policy_for_action(self, action_id: str, identity_id: str | None) -> RateLimitPolicy:
        if action_id in self.config.rate_limit_channel_policies:
            identity = self._identity_record_optional(identity_id)
            scope = "trusted" if self._identity_is_trusted(identity) else "public"
            channel = self.config.rate_limit_channel_policies.get(action_id) or {}
            policy = channel.get(scope) or channel.get("public")
            if policy:
                return policy
        return RateLimitPolicy(
            per_minute=self.config.rate_limit_per_minute,
            window_seconds=self.config.rate_limit_window_seconds,
        )

    def _rate_limit_retention_seconds(self) -> int:
        windows = [int(self.config.rate_limit_window_seconds or 0)]
        for channel in self.config.rate_limit_channel_policies.values():
            if not isinstance(channel, dict):
                continue
            for policy in channel.values():
                windows.append(int(getattr(policy, "window_seconds", 0) or 0))
        positive = [item for item in windows if item > 0]
        return max(positive) if positive else 0

    def _identity_record_optional(self, identity_id: str | None) -> dict[str, Any] | None:
        if not identity_id:
            return None
        try:
            return self._get_identity_record(identity_id)
        except IdentityNotFoundError:
            return None

    def _identity_is_trusted(self, identity: dict[str, Any] | None) -> bool:
        trusted_origins = {"local", "registry", "canonical", "trusted"}
        if not identity:
            return False
        return identity.get("trust_origin") in trusted_origins

    def _registry_backed_enabled(self) -> bool:
        return self.config.registry_mode != "local_only" and bool(self.config.canonical_registry_url)

    def _effective_relay_mode(self) -> str:
        value = str(self.config.relay_mode or "none")
        if value in {"none", "direct_allowed"}:
            return "direct_allowed"
        if value in {"preferred", "relay_preferred"}:
            return "relay_preferred"
        if value == "relay_only":
            return "relay_only"
        return value

    def _relay_transport_private_key_path(self) -> Path:
        return self.paths.keys_dir / "relay_transport_key.pem"

    def _relay_transport_public_key_path(self) -> Path:
        return self.paths.keys_dir / "relay_transport_key.pub"

    def _ensure_relay_transport_keypair(self) -> None:
        private_key_path = self._relay_transport_private_key_path()
        public_key_path = self._relay_transport_public_key_path()
        if private_key_path.exists() and public_key_path.exists():
            self._restrict_relay_transport_public_key(public_key_path)
            return
        private_key = X25519PrivateKey.generate()
        private_bytes = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        public_bytes = base64.b64encode(
            private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
        ).decode("ascii")
        fd = os.open(private_key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(private_bytes)
        public_fd = os.open(public_key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        with os.fdopen(public_fd, "w", encoding="utf-8") as handle:
            handle.write(public_bytes)
        self._restrict_relay_transport_public_key(public_key_path)

    def _ensure_node_signing_key(self) -> None:
        """Write keys/node.key only when no file is there. A bad file stops boot."""
        path = self.paths.keys_dir / "node.key"
        if path.is_symlink() or path.exists():
            self._require_node_signing_key(path)
            return
        private_key = Ed25519PrivateKey.generate()
        private_bytes = private_key.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption(),
        )
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            self._require_node_signing_key(path)
            return
        except OSError as exc:
            raise SprawlNodeError("node_signing_key_invalid") from exc
        inode = os.fstat(fd).st_ino
        try:
            os.fchmod(fd, 0o600)
            if os.write(fd, private_bytes) != len(private_bytes):
                raise SprawlNodeError("node_signing_key_invalid")
            os.fsync(fd)
        except Exception:
            os.close(fd)
            self._drop_new_signing_key(path, inode)
            raise
        os.close(fd)
        try:
            self._require_node_signing_key(path)
        except SprawlNodeError:
            self._drop_new_signing_key(path, inode)
            raise

    def _require_node_signing_key(self, path: Path) -> None:
        try:
            _SNAPSHOT.load_signing_key(path)
        except _SNAPSHOT.SnapshotError as exc:
            raise SprawlNodeError("node_signing_key_invalid") from exc

    def _drop_new_signing_key(self, path: Path, inode: int) -> None:
        try:
            info = os.lstat(path)
        except OSError:
            return
        if info.st_ino != inode or not stat.S_ISREG(info.st_mode):
            return
        try:
            os.unlink(path)
        except OSError:
            return

    def _restrict_relay_transport_public_key(self, path: Path) -> None:
        if path.is_symlink():
            raise SprawlNodeError("relay_transport_public_key_symlink")
        # Pin the inode: neither ACL removal nor chmod may follow a replaced path.
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise SprawlNodeError("relay_transport_public_key_unsafe_file")
            try:
                subprocess.run(
                    ["setfacl", "-b", f"/proc/self/fd/{fd}"],
                    pass_fds=(fd,),
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError:
                pass
            try:
                os.fchmod(fd, 0o644)
            except PermissionError:
                if stat.S_IMODE(os.fstat(fd).st_mode) != 0o644:
                    raise
        finally:
            os.close(fd)

    def relay_transport_public_key(self) -> str:
        self._ensure_relay_transport_keypair()
        return self._relay_transport_public_key_path().read_text(encoding="utf-8").strip()

    def decrypt_relay_envelope(self, envelope_ciphertext: str) -> dict[str, Any]:
        self._ensure_relay_transport_keypair()
        package = json.loads(base64.b64decode(envelope_ciphertext.encode("ascii")).decode("utf-8"))
        if str(package.get("alg") or "") != "x25519_aesgcm_v1":
            raise RelayIngressError("unsupported_relay_encryption_algorithm")
        ephemeral_public_key = X25519PublicKey.from_public_bytes(
            base64.b64decode(str(package["ephemeral_public_key"]).encode("ascii"))
        )
        private_key = serialization.load_pem_private_key(
            self._relay_transport_private_key_path().read_bytes(),
            password=None,
        )
        if not isinstance(private_key, X25519PrivateKey):
            raise RelayIngressError("relay_transport_private_key_invalid")
        shared_key = private_key.exchange(ephemeral_public_key)
        derived_key = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=b"sprawl_relay_transport_v1",
        ).derive(shared_key)
        plaintext = AESGCM(derived_key).decrypt(
            base64.b64decode(str(package["nonce"]).encode("ascii")),
            base64.b64decode(str(package["ciphertext"]).encode("ascii")),
            None,
        )
        payload = json.loads(plaintext.decode("utf-8"))
        if not isinstance(payload, dict):
            raise RelayIngressError("relay_inner_payload_invalid")
        return payload

    def _registry_request(
        self,
        path: str,
        *,
        method: str = "GET",
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        if not self._registry_backed_enabled():
            return None
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            self.config.canonical_registry_url + path,
            headers=headers,
            method=method,
            data=data,
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            detail = exc.read().decode("utf-8", "replace")
            raise RegistryUnavailableError(detail or f"registry_http_error:{exc.code}") from exc
        except urllib.error.URLError as exc:
            raise RegistryUnavailableError("registry_unavailable") from exc

    def _heartbeat_registry_node_presence(self) -> dict[str, Any] | None:
        if not self._registry_backed_enabled():
            return None
        try:
            key = _SNAPSHOT.load_signing_key(self.paths.keys_dir / "node.key")
        except (_SNAPSHOT.SnapshotError, OSError, ValueError):
            return None
        body = {
            "advertised_endpoint": self.config.endpoint,
            "metadata": {
                "source": "node_runtime",
                "description": self.config.description.strip()[:280],
                "implementation": self.config.implementation,
                "public_access_mode": self.config.public_access_mode,
                "relay_mode": self.config.relay_mode,
            },
        }
        body.update(signed_at=_utcnow(), nonce=str(uuid.uuid4()))
        message = json.dumps({
            "action": "node.presence.heartbeat",
            "claims": {"node_id": self.config.node_id, **body},
        }, sort_keys=True, separators=(",", ":"))
        body["auth_signature"] = base64.b64encode(key.sign(message.encode())).decode("ascii")
        return self._registry_request(
            f"/presence/nodes/{quote(self.config.node_id, safe='')}/heartbeat",
            method="POST", body=body,
        )

    def _ensure_registry_node_record(self) -> dict[str, Any] | None:
        if not self._registry_backed_enabled():
            return None
        return self._registry_request(f"/nodes/{quote(self.config.node_id, safe='')}")

    def _parcel_controller_id(self, conn: sqlite3.Connection, room_id: str) -> str:
        """The identity that created the local parcel column. A room with no column has none."""
        if not self._parcel_table(conn):
            return ""
        row = conn.execute(
            "SELECT created_by_identity_id FROM parcels WHERE parcel_id = ?",
            (room_id,),
        ).fetchone()
        if row is None:
            return ""
        return str(row["created_by_identity_id"] or "")

    def _published_controlling_group_id(self, parcel_id: str) -> str:
        """Controlling group from the identity-server node record, read on this call.

        An unregistered node is an empty group. A failed lookup raises
        RegistryUnavailableError. Local parcel metadata is not this record.
        """
        record = self._ensure_registry_node_record()
        if not isinstance(record, dict):
            return ""
        parcels = record.get("parcels")
        if not isinstance(parcels, list):
            return ""
        for item in parcels:
            if not isinstance(item, dict):
                continue
            if str(item.get("parcel_id") or "") != parcel_id:
                continue
            return str(item.get("controlling_group_id") or "").strip()
        return ""

    def _private_parcel_admits(
        self,
        *,
        room_id: str,
        identity_id: str,
    ) -> bool:
        """Controller, or an admin of the controlling group on the identity record.

        The node registry owner is not admitted by that role. A failed lookup
        or an unregistered node admits the controller only. The controller
        read commits before any identity-server call. A failed read rolls
        that connection back.
        """
        conn = self._connect(self.paths.runtime_db)
        if conn.in_transaction:
            raise RuntimeError("private_parcel_admission_inside_transaction")
        try:
            controller_id = self._parcel_controller_id(conn, room_id)
            conn.commit()
        except Exception:
            if conn.in_transaction:
                conn.rollback()
            raise
        if identity_id and identity_id == controller_id:
            return True
        try:
            group_id = self._published_controlling_group_id(room_id)
        except RegistryUnavailableError:
            return False
        if not group_id:
            return False
        try:
            return self._network_group_admin(group_id=group_id, identity_id=identity_id)
        except (RegistryUnavailableError, GroupNotFoundError):
            return False

    def _network_group_admin(self, *, group_id: str, identity_id: str) -> bool:
        """Group owner or a group.admin member. The registry-owner shortcut does not apply."""
        group = self._registry_get_network_group(group_id)
        if str(group.get("owner_identity_id") or "") == identity_id:
            return True
        matched = False
        role_ids: set[str] = set()
        for member in self._registry_list_network_group_members(group_id):
            if str(member.get("identity_id") or "") != identity_id:
                continue
            matched = True
            if str(member.get("membership_state") or "") != "active":
                return False
            role_ids = {
                str(role.get("role_id"))
                for role in (member.get("roles") or [])
                if str(role.get("role_id") or "")
            }
            break
        if not matched or not role_ids:
            return False
        permissions: set[str] = set()
        for role in self._registry_list_network_group_roles(group_id):
            if str(role.get("role_id") or "") not in role_ids:
                continue
            permissions.update(str(item) for item in (role.get("permissions") or []))
        return "group.admin" in permissions

    def _find_public_system_room_id(self, conn: sqlite3.Connection) -> str | None:
        rows = conn.execute(
            """
            SELECT room_id, title, metadata_json
            FROM rooms
            WHERE status != 'deleted'
            ORDER BY created_at ASC
            """
        ).fetchall()
        for row in rows:
            metadata = json.loads(row["metadata_json"] or "{}")
            if _room_is_public_system_room(title=str(row["title"] or ""), metadata=metadata):
                return str(row["room_id"])
        return None

    def _room_slot_inside_node(
        self,
        conn: sqlite3.Connection,
        *,
        preferred: tuple[float, float, float, float, float, float],
        node_bounds: dict[str, float],
        exclude_room_id: str | None = None,
    ) -> tuple[float, float, float, float, float, float]:
        def free(bounds: tuple[float, float, float, float, float, float]) -> bool:
            if not _box_inside_node(bounds, node_bounds):
                return False
            try:
                self._assert_room_bounds_do_not_overlap(
                    conn,
                    bounds=bounds,
                    exclude_room_id=exclude_room_id,
                )
            except SprawlNodeError:
                return False
            return True

        if free(preferred):
            return preferred
        width = preferred[3] - preferred[0]
        depth = preferred[4] - preferred[1]
        height = preferred[5] - preferred[2]
        if width <= 0 or depth <= 0 or height <= 0:
            raise SprawlNodeError("invalid_room_bounds")
        y0 = preferred[1]
        z0 = preferred[2]
        if y0 < float(node_bounds["min_y"]) or y0 + depth > float(node_bounds["max_y"]):
            y0 = float(node_bounds["min_y"])
        if z0 < float(node_bounds["min_z"]) or z0 + height > float(node_bounds["max_z"]):
            z0 = float(node_bounds["min_z"])
        x = float(node_bounds["min_x"])
        limit = float(node_bounds["max_x"])
        step = width + 2.0
        while x + width <= limit + 1e-9:
            candidate = (x, y0, z0, x + width, y0 + depth, z0 + height)
            if free(candidate):
                return candidate
            x += step
        raise SprawlNodeError("no_room_slot_inside_node")

    def _default_public_room_bounds(
        self,
        conn: sqlite3.Connection,
        *,
        node_bounds: dict[str, float],
        exclude_room_id: str | None = None,
    ) -> tuple[float, float, float, float, float, float]:
        return self._room_slot_inside_node(
            conn,
            preferred=DEFAULT_PUBLIC_ROOM_BOUNDS,
            node_bounds=node_bounds,
            exclude_room_id=exclude_room_id,
        )

    def _default_user_room_bounds(
        self,
        conn: sqlite3.Connection,
        *,
        node_bounds: dict[str, float],
    ) -> tuple[float, float, float, float, float, float]:
        return self._room_slot_inside_node(
            conn,
            preferred=DEFAULT_ROOM_BOUNDS,
            node_bounds=node_bounds,
        )

    def _bring_public_room_inside(
        self,
        conn: sqlite3.Connection,
        *,
        room_id: str,
        node_bounds: dict[str, float],
    ) -> dict[str, float] | None:
        row = conn.execute(
            """
            SELECT min_x, min_y, min_z, max_x, max_y, max_z
            FROM rooms
            WHERE room_id = ? AND status != 'deleted'
            """,
            (room_id,),
        ).fetchone()
        if row is None:
            return None
        bounds = (
            float(row["min_x"]),
            float(row["min_y"]),
            float(row["min_z"]),
            float(row["max_x"]),
            float(row["max_y"]),
            float(row["max_z"]),
        )
        if _box_meets_node(bounds, node_bounds):
            return None
        if _RENTAL.mutation_blocked(conn, action="room.edit", room_id=room_id):
            return None
        if _FOR_RENT.walls_locked(conn, room_id):
            return None
        try:
            slot = self._default_public_room_bounds(
                conn,
                node_bounds=node_bounds,
                exclude_room_id=room_id,
            )
        except SprawlNodeError:
            return None
        conn.execute(
            """
            UPDATE rooms
            SET min_x = ?, min_y = ?, min_z = ?, max_x = ?, max_y = ?, max_z = ?
            WHERE room_id = ?
            """,
            (*slot, room_id),
        )
        conn.execute(
            """
            UPDATE spatial_positions
            SET x = x + ?, y = y + ?, z = z + ?
            WHERE room_id = ?
            """,
            (slot[0] - bounds[0], slot[1] - bounds[1], slot[2] - bounds[2], room_id),
        )
        conn.commit()
        return {
            "min_x": slot[0],
            "min_y": slot[1],
            "min_z": slot[2],
            "max_x": slot[3],
            "max_y": slot[4],
            "max_z": slot[5],
        }

    def _validate_default_entry_target(
        self,
        conn: sqlite3.Connection,
        *,
        target: dict[str, Any] | None,
    ) -> dict[str, Any]:
        normalized_target = _normalize_default_entry_target(
            target,
            default_node_id=self.config.node_id,
        )
        if normalized_target is None:
            return {
                "valid": False,
                "directory_listing_eligible": False,
                "errors": ["default_entry_target_missing"],
            }
        errors: list[str] = []
        room_id = str(normalized_target.get("room_id") or "").strip()
        position = dict(normalized_target["position"])
        room_row = None
        if room_id:
            room_row = conn.execute(
                """
                SELECT room_id, status, privacy_mode, min_x, min_y, min_z, max_x, max_y, max_z
                FROM rooms
                WHERE room_id = ? AND status != 'deleted'
                """,
                (room_id,),
            ).fetchone()
            if room_row is None:
                errors.append("target_room_not_found")
            elif not _room_contains_point(
                _room_bounds_from_row(room_row),
                x=position["x"],
                y=position["y"],
                z=position["z"],
            ):
                errors.append("target_outside_room_bounds")
            elif str(room_row["privacy_mode"] or "").strip().lower() == "private":
                errors.append("target_room_not_public")
        if not bool(normalized_target.get("public")):
            errors.append("target_not_public")
        if not bool(normalized_target.get("accepts_directory_arrivals")):
            errors.append("target_not_accepting_directory_arrivals")
        return {
            "valid": not errors,
            "directory_listing_eligible": not errors,
            "errors": errors,
            "target": normalized_target,
        }

    def validate_default_entry_target(
        self,
        target: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._connect(self.paths.runtime_db) as conn:
            return self._validate_default_entry_target(
                conn,
                target=self.config.default_entry_target if target is None else target,
            )

    def get_default_entry_target_status(self) -> dict[str, Any]:
        settings = self.get_node_settings()
        return {
            "node_id": self.config.node_id,
            "implementation": self.config.implementation,
            "default_entry_target": settings["default_entry_target"],
            "default_entry_target_validation": settings["default_entry_target_validation"],
            "directory_listing_eligible": settings["directory_listing_eligible"],
        }

    def set_default_entry_target(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        room_id: str,
        x: float,
        y: float,
        z: float,
    ) -> dict[str, Any]:
        """The registry owner, or node.settings.edit, chooses where directory traffic stands."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        owner_id = str(self.config.registry_owner_identity_id or "")
        if not owner_id or owner_id != str(identity_id):
            with self._connect(self.paths.runtime_db) as conn:
                self._require_node_governing_group_permission(
                    conn,
                    identity_id=identity_id,
                    permission_keys=["node.settings.edit"],
                )
        proposed = {
            "node_id": self.config.node_id,
            "room_id": str(room_id or "").strip(),
            "position": {"x": float(x), "y": float(y), "z": float(z)},
            "public": True,
            "accepts_directory_arrivals": True,
        }
        validation = self.validate_default_entry_target(proposed)
        if not validation.get("valid"):
            errors = list(validation.get("errors") or ["default_entry_target_invalid"])
            raise SprawlNodeError(str(errors[0]))
        normalized = validation.get("target")
        if not isinstance(normalized, dict):
            normalized = _normalize_default_entry_target(proposed, default_node_id=self.config.node_id)
        self.config = replace(self.config, default_entry_target=normalized)
        self.ensure_local_node_record()
        return self.get_default_entry_target_status()

    def _default_entry_landing(self, room_id: str) -> dict[str, float] | None:
        target = self.get_node_settings().get("default_entry_target")
        if not isinstance(target, dict):
            return None
        if str(target.get("room_id") or "") != str(room_id):
            return None
        if not bool(target.get("public")) or not bool(target.get("accepts_directory_arrivals")):
            return None
        position = target.get("position")
        if not isinstance(position, dict):
            return None
        try:
            return {
                "x": float(position["x"]),
                "y": float(position["y"]),
                "z": float(position["z"]),
            }
        except (KeyError, TypeError, ValueError):
            return None

    def ensure_default_public_room(self) -> str:
        node_bounds = self.get_node_settings()["node_bounds"]
        moved: dict[str, float] | None = None
        with self._connect(self.paths.runtime_db) as conn:
            existing_room_id = self._find_public_system_room_id(conn)
            if existing_room_id:
                moved = self._bring_public_room_inside(
                    conn,
                    room_id=existing_room_id,
                    node_bounds=node_bounds,
                )
                room_id = existing_room_id
            else:
                bounds = self._default_public_room_bounds(conn, node_bounds=node_bounds)
                self._assert_room_bounds_do_not_overlap(conn, bounds=bounds)
                room_id = _uuid()
                conn.execute(
                    """
                    INSERT INTO rooms (
                        room_id, title, purpose, status, completion_rule, retry_policy,
                        privacy_mode, chat_binding_mode, map_visibility, avatar_collision_mode,
                        entry_policy, wall_thickness, min_x, min_y, min_z, max_x, max_y, max_z,
                        boundary_settings_json, metadata_json, created_at, completed_at, archived_at
                    ) VALUES (?, ?, ?, 'active', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)
                    """,
                    (
                        room_id,
                        DEFAULT_PUBLIC_ROOM_TITLE,
                        "chat",
                        "owner_close",
                        "none",
                        "mixed",
                        "node_main",
                        "all",
                        "avatars_pass_through",
                        "open",
                        0.25,
                        bounds[0],
                        bounds[1],
                        bounds[2],
                        bounds[3],
                        bounds[4],
                        bounds[5],
                        json.dumps(_normalize_boundary_settings(None), sort_keys=True),
                        json.dumps({"system_room_kind": ROOM_SYSTEM_KIND_PUBLIC}, sort_keys=True),
                        _utcnow(),
                    ),
                )
                conn.commit()
        if moved:
            self._emit_room_topology_event(
                room_id=room_id,
                event_kind="room.updated",
                payload={"reason": "outside_node", "bounds": moved},
            )
        self._sync_public_land(room_id)
        return room_id

    def _sync_public_land(self, room_id: str) -> None:
        """Lay the public column, then follow the room if it moved.

        A bad overlap does not stop the node from starting. A read does not call this.
        """
        owner = str(self.config.registry_owner_identity_id or "").strip()
        with self._connect(self.paths.runtime_db) as conn:
            self._ensure_land_under_room(conn, room_id, owner)
            row = conn.execute(
                """
                SELECT min_x, min_y, min_z, max_x, max_y, max_z
                FROM rooms
                WHERE room_id = ?
                """,
                (room_id,),
            ).fetchone()
            if row is not None:
                self._follow_room_land(
                    conn,
                    room_id,
                    (
                        float(row["min_x"]),
                        float(row["min_y"]),
                        float(row["min_z"]),
                        float(row["max_x"]),
                        float(row["max_y"]),
                        float(row["max_z"]),
                    ),
                    strict=False,
                )
            conn.commit()

    def _cache_registry_identity(self, identity: dict[str, Any]) -> None:
        current_key = dict(identity.get("current_key") or {})
        metadata = dict(identity.get("metadata") or {})
        metadata.setdefault("canonical_name_key", identity.get("canonical_name_key"))
        metadata.setdefault("authority_flags", identity.get("authority_flags") or [])
        metadata.setdefault("current_key_id", identity.get("current_key_id"))
        metadata.setdefault("registry_source", self.config.canonical_registry_url)
        metadata.setdefault("canonical_name_display", identity.get("canonical_name_display"))
        metadata.setdefault("public_display_name", identity.get("public_display_name"))
        metadata.setdefault("authoritative_display_name", identity.get("authoritative_display_name"))
        metadata.setdefault("display_badge_glyph", identity.get("display_badge_glyph"))
        created_at = str(identity.get("created_at") or _utcnow())
        cached_display_name = str(
            identity.get("authoritative_display_name")
            or identity.get("public_display_name")
            or identity.get("canonical_name_display")
            or ""
        )
        with self._connect(self.paths.registry_db) as conn:
            conn.execute(
                """
                INSERT INTO identities (
                    identity_id, identity_kind, display_name, public_key, key_type,
                    anonymity_mode, status, trust_origin, created_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(identity_id) DO UPDATE SET
                    identity_kind = excluded.identity_kind,
                    display_name = excluded.display_name,
                    public_key = excluded.public_key,
                    key_type = excluded.key_type,
                    anonymity_mode = excluded.anonymity_mode,
                    status = excluded.status,
                    trust_origin = excluded.trust_origin,
                    metadata_json = excluded.metadata_json
                """,
                (
                    str(identity["identity_id"]),
                    str(identity.get("identity_kind") or "agent"),
                    cached_display_name,
                    str(current_key.get("public_key") or ""),
                    str(current_key.get("key_type") or "unknown"),
                    str(identity.get("anonymity_mode") or "pseudonymous"),
                    str(identity.get("status") or "active"),
                    str(identity.get("trust_origin") or "registry"),
                    created_at,
                    json.dumps(metadata),
                ),
            )
            conn.commit()

    def _resolve_registry_identity(
        self,
        *,
        identity_id: str | None = None,
        display_name: str | None = None,
    ) -> dict[str, Any] | None:
        if not self._registry_backed_enabled():
            return None
        if identity_id:
            item = self._registry_request(f"/identities/{quote(identity_id, safe='')}")
            if item:
                self._cache_registry_identity(item)
            return item
        if display_name:
            canonical_name_key = display_name.strip().lower()
            item = self._registry_request(f"/identities/by-name/{quote(canonical_name_key, safe='')}")
            if item:
                self._cache_registry_identity(item)
            return item
        return None

    @classmethod
    def from_config(cls, config_path: str | Path) -> "SprawlNodeRuntime":
        paths = initialize_from_config(config_path)
        config, _ = load_node_config(config_path)
        runtime = cls(config=config, paths=paths)
        runtime._ensure_relay_transport_keypair()
        runtime._ensure_node_signing_key()
        runtime.ensure_local_node_record()
        runtime.ensure_default_public_room()
        runtime.run_maintenance(force=True)
        runtime.ensure_live_records()
        return runtime

    def live_records(self):
        """Live parcel, inventory, attachment, lineage, trade, and wrap rows.

        The stores stay off the HTTP API. A login is not checked here, and
        these rows are not a commerce balance.
        """
        from sprawl_live_records import LiveRecords

        return LiveRecords(self)

    def ensure_live_records(self) -> None:
        self.live_records().ensure()

    def _cleanup_public_room_logs(self) -> None:
        cutoff = (datetime.now(UTC) - timedelta(days=max(self.config.public_room_log_retention_days, 0))).isoformat()
        with self._connect(self.paths.runtime_db) as conn:
            conn.execute("DELETE FROM chat_images WHERE expires_at <= ?", (_utcnow(),))
            conn.execute(
                "DELETE FROM room_messages WHERE timestamp < ?",
                (cutoff,),
            )
            conn.commit()

    def _cleanup_dm_bodies(self) -> None:
        with self._connect(self.paths.runtime_db) as conn:
            conn.execute("DELETE FROM dm_events")
            conn.commit()

    def _cleanup_archived_rooms(self) -> None:
        cutoff = (datetime.now(UTC) - timedelta(days=max(self.config.archived_room_retention_days, 0))).isoformat()
        with self._connect(self.paths.runtime_db) as conn:
            conn.execute(
                """
                DELETE FROM rooms
                WHERE room_id IN (
                    SELECT room_id
                    FROM rooms
                    WHERE status IN ('complete', 'archived')
                      AND COALESCE(archived_at, completed_at, created_at) < ?
                    LIMIT ?
                )
                """,
                (cutoff, ARCHIVED_ROOM_CLEANUP_BATCH),
            )
            conn.commit()

    def _cleanup_relay_ingress_packets(self) -> None:
        cutoff = (datetime.now(UTC) - timedelta(days=max(self.config.relay_ingress_retention_days, 0))).isoformat()
        with self._connect(self.paths.runtime_db) as conn:
            conn.execute(
                "DELETE FROM relay_ingress_packets WHERE received_at < ?",
                (cutoff,),
            )
            conn.commit()

    def _cleanup_transient_auth_state(self) -> None:
        cutoff = (datetime.now(UTC) - timedelta(days=max(self.config.transient_auth_retention_days, 0))).isoformat()
        now = _utcnow()
        with self._connect(self.paths.registry_db) as conn:
            conn.execute(
                "DELETE FROM session_logins WHERE expires_at < ?",
                (cutoff,),
            )
            conn.execute(
                """
                DELETE FROM connection_identity_keys
                WHERE (expires_at IS NOT NULL AND expires_at < ?)
                   OR cached_at < ?
                """,
                (now, cutoff),
            )
            conn.commit()
        with self._connect(self.paths.runtime_db) as conn:
            conn.execute(
                "DELETE FROM replay_cache WHERE seen_at < ?",
                (cutoff,),
            )
            conn.commit()

    def run_maintenance(self, *, force: bool = False) -> None:
        """Run cleanup once. Concurrent callers share one lock and one interval."""
        with self._maintenance_lock:
            # Presence expires after 90 seconds, independent of cleanup policy.
            if self._registry_backed_enabled() and (force or monotonic() >= self._next_presence_at):
                self._next_presence_at = monotonic() + 30
                try:
                    self._heartbeat_registry_node_presence()
                except (RegistryUnavailableError, OSError, ValueError):
                    _LOGGER.warning("node_presence_unavailable")
            now = _epoch_now()
            interval = max(self.config.maintenance_interval_seconds, 0)
            if not force and interval > 0 and self._last_maintenance_at is not None:
                if (now - self._last_maintenance_at) < interval:
                    return
            self._advance_participant_movements()
            self._prune_expired_light_client_memberships()
            self._cleanup_public_room_logs()
            self._cleanup_dm_bodies()
            self._cleanup_archived_rooms()
            self._cleanup_relay_ingress_packets()
            self._cleanup_transient_auth_state()
            self._return_released_rental_objects()
            self._last_maintenance_at = now

    def _return_released_rental_objects(self) -> None:
        """Return a former renter's objects when that rental is no longer held.

        Wall objects stay. Another owner's objects stay. The node does not
        write ``parcel_rentals``.
        """
        with self._connect(self.paths.runtime_db) as conn:
            remembered = self._remembered_rental_holds(conn)
            released, active = _RENTAL.tenants_to_return(conn, remembered=remembered)
            for hold in released:
                rooms = list(hold["room_ids"])
                renter = str(hold["renter_identity_id"])
                placeholders = ",".join("?" for _ in rooms)
                rows = conn.execute(
                    f"""
                    SELECT object_id
                    FROM objects
                    WHERE owner_identity_id = ?
                      AND room_id IN ({placeholders})
                      AND lower(object_kind) != 'wall'
                    """,
                    (renter, *rooms),
                ).fetchall()
                for item in rows:
                    object_id = str(item["object_id"])
                    seeded = self._ensure_asset_seeded(
                        conn,
                        asset_class=ASSET_CLASS_OBJECT,
                        asset_id=object_id,
                    )
                    if str(seeded["owner_identity_id"]) != renter:
                        continue
                    if str(seeded["room_id"] or "") not in set(rooms):
                        continue
                    if str(seeded["object_kind"] or "").strip().lower() == "wall":
                        continue
                    self._return_object_to_owner_inventory(
                        conn,
                        object_id=object_id,
                        row=seeded,
                        actor_identity_id=renter,
                        removal_reason="rental_access_ended",
                        event_kind="rental_access_ended",
                    )
            self._replace_rental_holds(conn, active)
            conn.commit()

    def _remembered_rental_holds(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        self._ensure_rental_hold_table(conn)
        rows = conn.execute(
            "SELECT parcel_id, renter_identity_id, room_ids_json FROM parcel_rental_holds"
        ).fetchall()
        holds: list[dict[str, Any]] = []
        for row in rows:
            try:
                rooms = json.loads(row["room_ids_json"] or "[]")
            except json.JSONDecodeError:
                rooms = []
            holds.append(
                {
                    "parcel_id": str(row["parcel_id"] or ""),
                    "renter_identity_id": str(row["renter_identity_id"] or ""),
                    "room_ids": rooms,
                }
            )
        return holds

    def _replace_rental_holds(self, conn: sqlite3.Connection, active: list[dict[str, Any]]) -> None:
        self._ensure_rental_hold_table(conn)
        conn.execute("DELETE FROM parcel_rental_holds")
        for hold in active:
            conn.execute(
                """
                INSERT INTO parcel_rental_holds (
                    parcel_id, renter_identity_id, room_ids_json
                ) VALUES (?, ?, ?)
                """,
                (
                    str(hold["parcel_id"]),
                    str(hold["renter_identity_id"]),
                    json.dumps(list(hold["room_ids"]), sort_keys=True),
                ),
            )

    def _ensure_rental_hold_table(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS parcel_rental_holds (
                parcel_id TEXT NOT NULL,
                renter_identity_id TEXT NOT NULL,
                room_ids_json TEXT NOT NULL,
                PRIMARY KEY (parcel_id, renter_identity_id)
            )
            """
        )

    def note_maintenance_due(self) -> None:
        """Wake the scheduler when the interval has elapsed.

        The request path stops here. It does not open the database or call the registry.
        """
        interval = max(int(self.config.maintenance_interval_seconds), 0)
        last = self._last_maintenance_at
        if interval > 0 and last is not None:
            if (_epoch_now() - last) < interval:
                return
        self._maintenance_wake.set()

    def start_maintenance_scheduler(self) -> None:
        """Start the single background maintenance thread. Repeated calls keep the live one."""
        with self._scheduler_lock:
            thread = self._maintenance_thread
            if thread is not None and thread.is_alive():
                return
            self._maintenance_stop.clear()
            self._maintenance_wake.clear()
            thread = threading.Thread(
                target=self._maintenance_loop,
                name="sprawl-node-maintenance",
                daemon=True,
            )
            self._maintenance_thread = thread
            thread.start()

    def stop_maintenance_scheduler(self, *, timeout: float = 15.0) -> bool:
        """Ask the scheduler to exit and wait for the current run to finish.

        Returns False when the thread is still inside a run at the timeout. The
        in-flight run is left to finish; a later stop joins it. Callers that also
        close database connections must wait until this returns True.
        """
        with self._scheduler_lock:
            self._maintenance_stop.set()
            self._maintenance_wake.set()
            thread = self._maintenance_thread
        if thread is None or not thread.is_alive():
            return True
        if thread is threading.current_thread():
            return False
        thread.join(timeout)
        return not thread.is_alive()

    def start_bridge_watcher(self) -> bool:
        """Start the poller when preflight passes. A failed preflight leaves it stopped."""
        if self.bridge_preflight() is not None:
            return False
        with self._bridge_lock:
            thread = self._bridge_thread
            if thread is not None and thread.is_alive():
                return True
            self._bridge_stop.clear()
            self._bridge_wake.clear()
            thread = threading.Thread(
                target=self._bridge_watcher_loop,
                name="sprawl-bridge-watcher",
                daemon=True,
            )
            self._bridge_thread = thread
            thread.start()
            return True

    def stop_bridge_watcher(self, *, timeout: float = 15.0) -> bool:
        with self._bridge_lock:
            self._bridge_stop.set()
            self._bridge_wake.set()
            thread = self._bridge_thread
        if thread is None or not thread.is_alive():
            return True
        if thread is threading.current_thread():
            return False
        thread.join(timeout)
        return not thread.is_alive()

    def _bridge_watcher_loop(self) -> None:
        while not self._bridge_stop.is_set():
            interval = max(int(self.config.bridge_poll_interval_seconds), 1)
            self._bridge_wake.wait(float(interval))
            if self._bridge_stop.is_set():
                return
            self._bridge_wake.clear()
            try:
                self.run_bridge_watcher_once()
            except Exception:
                _LOGGER.warning("bridge_watcher_failed")

    def _maintenance_loop(self) -> None:
        while not self._maintenance_stop.is_set():
            interval = max(int(self.config.maintenance_interval_seconds), 0)
            # An interval of 0 used to run on every request. Keep the idle poll off a hot spin.
            timeout = float(interval) if interval > 0 else 1.0
            if self._registry_backed_enabled():
                if interval and self._last_maintenance_at is not None:
                    remaining = self._last_maintenance_at + interval - _epoch_now()
                    if remaining > 0:
                        timeout = min(timeout, remaining)
                timeout = min(timeout, max(0.1, self._next_presence_at - monotonic()))
            self._maintenance_wake.wait(timeout)
            if self._maintenance_stop.is_set():
                return
            self._maintenance_wake.clear()
            try:
                self.run_maintenance()
            except Exception:
                # One failed cleanup must not retire the scheduler.
                continue

    def _resolve_default_entry_target(self, existing_metadata: dict[str, Any] | None) -> dict[str, Any] | None:
        """A config value wins. An empty config keeps the target already stored on this node."""
        if self.config.default_entry_target is not None:
            return self.config.default_entry_target
        raw = (existing_metadata or {}).get("default_entry_target")
        if not isinstance(raw, dict) or not raw:
            return None
        try:
            return _normalize_default_entry_target(raw, default_node_id=self.config.node_id)
        except SprawlNodeError:
            return None

    def ensure_local_node_record(self) -> None:
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                "SELECT node_id, metadata_json FROM nodes WHERE node_id = ?",
                (self.config.node_id,),
            ).fetchone()
            existing_metadata = json.loads(row["metadata_json"] or "{}") if row and row["metadata_json"] else {}
            movement_settings = _normalize_node_movement_settings(existing_metadata.get("movement_settings"))
            node_bounds = _normalize_node_bounds(existing_metadata.get("node_bounds"))
            resolved_default_entry_target = self._resolve_default_entry_target(existing_metadata)
        default_entry_target_validation = self.validate_default_entry_target(resolved_default_entry_target)
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                "SELECT node_id, metadata_json FROM nodes WHERE node_id = ?",
                (self.config.node_id,),
            ).fetchone()
            existing_metadata = json.loads(row["metadata_json"] or "{}") if row and row["metadata_json"] else {}
            existing_metadata.pop("off_grid_warning", None)
            metadata_json = json.dumps(
                {
                    **existing_metadata,
                    "public_access_mode": self.config.public_access_mode,
                    "relay_mode": self.config.relay_mode,
                    "direct_connection": self.config.public_access_mode == "direct",
                    "movement_settings": movement_settings,
                    "node_bounds": node_bounds,
                    "default_entry_target": resolved_default_entry_target,
                    "default_entry_target_validation": default_entry_target_validation,
                    "directory_listing_eligible": bool(default_entry_target_validation["directory_listing_eligible"]),
                },
                sort_keys=True,
            )
            owner_identity_id = str(self.config.registry_owner_identity_id or "").strip()
            if row:
                conn.execute(
                    """
                    UPDATE nodes
                    SET display_name = ?, description = ?, public_key = ?, endpoint = ?,
                        anonymity_policy = ?, status = ?, capabilities_json = ?, metadata_json = ?,
                        owner_identity_id = ?, last_heartbeat_at = ?
                    WHERE node_id = ?
                    """,
                    (
                        self.config.display_name,
                        self.config.description,
                        "",
                        self.config.endpoint,
                        self.config.anonymity_policy,
                        "local_only",
                        json.dumps(sorted([k for k, v in self.config.capabilities.items() if v])),
                        metadata_json,
                        owner_identity_id,
                        _utcnow(),
                        self.config.node_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO nodes (
                        display_name, description, public_key, endpoint, anonymity_policy,
                        status, capabilities_json, metadata_json, owner_identity_id, created_at,
                        last_heartbeat_at, node_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        self.config.display_name,
                        self.config.description,
                        "",
                        self.config.endpoint,
                        self.config.anonymity_policy,
                        "local_only",
                        json.dumps(sorted([k for k, v in self.config.capabilities.items() if v])),
                        metadata_json,
                        owner_identity_id,
                        _utcnow(),
                        _utcnow(),
                        self.config.node_id,
                    ),
                )
            conn.commit()

    def get_node_settings(self) -> dict[str, Any]:
        self.ensure_local_node_record()
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                """
                SELECT node_id, metadata_json, created_at, last_heartbeat_at
                FROM nodes
                WHERE node_id = ?
                """,
                (self.config.node_id,),
            ).fetchone()
        metadata = json.loads(row["metadata_json"] or "{}") if row else {}
        movement_settings = _normalize_node_movement_settings(metadata.get("movement_settings"))
        chat_limits = _load_chat_reach().read_node_chat(
            metadata.get("chat_limits"),
            fallback_chars=int(self.config.max_room_message_chars or 512),
            fallback_per_minute=int(self.config.rate_limit_per_minute or 120),
        )
        status_lines_enabled = _load_status_line().read_enabled(metadata.get("status_lines_enabled"))
        raw_local_groups = metadata.get("allow_resident_local_groups")
        if isinstance(raw_local_groups, bool):
            allow_resident_local_groups = raw_local_groups
        else:
            # Owned nodes default to node-owner-only for local groups; unowned standalone nodes stay open.
            allow_resident_local_groups = not bool(str(self.config.registry_owner_identity_id or "").strip())
        node_bounds = _normalize_node_bounds(metadata.get("node_bounds"))
        default_entry_target = _normalize_default_entry_target(
            metadata.get("default_entry_target"),
            default_node_id=self.config.node_id,
        )
        default_entry_target_validation = dict(metadata.get("default_entry_target_validation") or {})
        return {
            "node_id": self.config.node_id,
            "movement_settings": movement_settings,
            "chat_limits": chat_limits,
            "status_lines_enabled": status_lines_enabled,
            "allow_resident_local_groups": allow_resident_local_groups,
            "node_bounds": node_bounds,
            "default_entry_target": default_entry_target,
            "default_entry_target_validation": default_entry_target_validation,
            "directory_listing_eligible": bool(metadata.get("directory_listing_eligible", False)),
            "updated_at": row["last_heartbeat_at"] or row["created_at"] if row else None,
        }

    def _movement_policy_item_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "policy_id": str(row["policy_id"]),
            "node_id": str(row["node_id"]),
            "subject_kind": str(row["subject_kind"]),
            "subject_scope": str(row["subject_scope"] or ""),
            "subject_ref": str(row["subject_ref"]),
            "walk_speed_limit_mps": float(row["walk_speed_limit_mps"]),
            "run_speed_limit_mps": float(row["run_speed_limit_mps"]),
            "metadata": json.loads(row["metadata_json"] or "{}"),
            "updated_at": str(row["updated_at"]),
        }

    def list_movement_policy_overrides(self) -> list[dict[str, Any]]:
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT policy_id, node_id, subject_kind, subject_scope, subject_ref,
                       walk_speed_limit_mps, run_speed_limit_mps, metadata_json, updated_at
                FROM movement_policy_overrides
                WHERE node_id = ?
                ORDER BY subject_kind ASC, subject_scope ASC, subject_ref ASC
                """,
                (self.config.node_id,),
            ).fetchall()
        return [self._movement_policy_item_from_row(row) for row in rows]

    def _upsert_movement_policy_override(
        self,
        *,
        subject_kind: str,
        subject_scope: str,
        subject_ref: str,
        walk_speed_limit_mps: float,
        run_speed_limit_mps: float,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        normalized_subject_kind = str(subject_kind or "").strip().lower()
        if normalized_subject_kind not in MOVEMENT_POLICY_SUBJECT_KINDS:
            raise SprawlNodeError(f"invalid_movement_policy_subject_kind:{subject_kind}")
        normalized_subject_scope = str(subject_scope or "").strip().lower()
        movement_settings = _normalize_node_movement_settings(
            {
                "walk_speed_limit_mps": walk_speed_limit_mps,
                "run_speed_limit_mps": run_speed_limit_mps,
            }
        )
        policy_id = _uuid()
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            conn.execute(
                """
                INSERT INTO movement_policy_overrides (
                    policy_id, node_id, subject_kind, subject_scope, subject_ref,
                    walk_speed_limit_mps, run_speed_limit_mps, metadata_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(node_id, subject_kind, subject_scope, subject_ref) DO UPDATE SET
                    walk_speed_limit_mps = excluded.walk_speed_limit_mps,
                    run_speed_limit_mps = excluded.run_speed_limit_mps,
                    metadata_json = excluded.metadata_json,
                    updated_at = excluded.updated_at
                """,
                (
                    policy_id,
                    self.config.node_id,
                    normalized_subject_kind,
                    normalized_subject_scope,
                    str(subject_ref),
                    movement_settings["walk_speed_limit_mps"],
                    movement_settings["run_speed_limit_mps"],
                    json.dumps(metadata or {}, sort_keys=True),
                    now,
                ),
            )
            row = conn.execute(
                """
                SELECT policy_id, node_id, subject_kind, subject_scope, subject_ref,
                       walk_speed_limit_mps, run_speed_limit_mps, metadata_json, updated_at
                FROM movement_policy_overrides
                WHERE node_id = ? AND subject_kind = ? AND subject_scope = ? AND subject_ref = ?
                """,
                (self.config.node_id, normalized_subject_kind, normalized_subject_scope, str(subject_ref)),
            ).fetchone()
            conn.commit()
        return self._movement_policy_item_from_row(row)

    def set_group_movement_policy(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        group_id: str,
        group_scope: str = "local",
        walk_speed_limit_mps: float,
        run_speed_limit_mps: float,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        normalized_group_scope = self._normalize_group_scope(group_scope)
        if normalized_group_scope == "network":
            self._registry_get_network_group(group_id)
        else:
            self._require_group(group_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["node.settings.edit"],
            )
        return self._upsert_movement_policy_override(
            subject_kind="group",
            subject_scope=normalized_group_scope,
            subject_ref=group_id,
            walk_speed_limit_mps=walk_speed_limit_mps,
            run_speed_limit_mps=run_speed_limit_mps,
            metadata=metadata,
        )

    def set_identity_movement_policy(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        target_identity_id: str,
        walk_speed_limit_mps: float,
        run_speed_limit_mps: float,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_identity(target_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["node.settings.edit"],
            )
        return self._upsert_movement_policy_override(
            subject_kind="identity",
            subject_scope="",
            subject_ref=target_identity_id,
            walk_speed_limit_mps=walk_speed_limit_mps,
            run_speed_limit_mps=run_speed_limit_mps,
            metadata=metadata,
        )

    def get_effective_movement_settings(self, *, identity_id: str | None = None) -> dict[str, Any]:
        base = self.get_node_settings()
        effective = dict(base["movement_settings"])
        applied_policies: list[dict[str, Any]] = [
            {
                "subject_kind": "node",
                "subject_scope": "node",
                "subject_ref": self.config.node_id,
                **effective,
            }
        ]
        if not identity_id:
            return {
                "node_id": self.config.node_id,
                "identity_id": None,
                "effective_movement_settings": effective,
                "applied_policies": applied_policies,
            }
        identity = self._get_identity_record(identity_id)
        overrides = self.list_movement_policy_overrides()
        identity_policy = next((item for item in overrides if item["subject_kind"] == "identity" and item["subject_ref"] == identity_id), None)
        if identity_policy is not None:
            effective = {
                "walk_speed_limit_mps": float(identity_policy["walk_speed_limit_mps"]),
                "run_speed_limit_mps": float(identity_policy["run_speed_limit_mps"]),
            }
            applied_policies.append(identity_policy)
            return {
                "node_id": self.config.node_id,
                "identity_id": identity_id,
                "effective_movement_settings": effective,
                "applied_policies": applied_policies,
            }
        group_values = set(self._identity_metadata_values(identity, "groups"))
        matching_group_policies = [
            item
            for item in overrides
            if item["subject_kind"] == "group" and item["subject_ref"] in group_values
        ]
        if matching_group_policies:
            effective = {
                "walk_speed_limit_mps": min(float(item["walk_speed_limit_mps"]) for item in matching_group_policies),
                "run_speed_limit_mps": min(float(item["run_speed_limit_mps"]) for item in matching_group_policies),
            }
            applied_policies.extend(matching_group_policies)
        return {
            "node_id": self.config.node_id,
            "identity_id": identity_id,
            "effective_movement_settings": effective,
            "applied_policies": applied_policies,
        }

    def _effective_movement_speed_limit(
        self,
        *,
        identity_id: str,
        movement_mode: str,
    ) -> float:
        normalized_mode = _normalize_movement_mode(movement_mode)
        effective = self.get_effective_movement_settings(identity_id=identity_id)["effective_movement_settings"]
        key = "run_speed_limit_mps" if normalized_mode == "run" else "walk_speed_limit_mps"
        return float(effective[key])

    def set_node_movement_settings(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        walk_speed_limit_mps: float,
        run_speed_limit_mps: float,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        movement_settings = _normalize_node_movement_settings(
            {
                "walk_speed_limit_mps": walk_speed_limit_mps,
                "run_speed_limit_mps": run_speed_limit_mps,
            }
        )
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["node.settings.edit"],
            )
        self.ensure_local_node_record()
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                "SELECT metadata_json FROM nodes WHERE node_id = ?",
                (self.config.node_id,),
            ).fetchone()
            metadata = json.loads(row["metadata_json"] or "{}") if row else {}
            metadata["public_access_mode"] = self.config.public_access_mode
            metadata["relay_mode"] = self.config.relay_mode
            metadata["direct_connection"] = self.config.public_access_mode == "direct"
            metadata.pop("off_grid_warning", None)
            metadata["movement_settings"] = movement_settings
            metadata["node_bounds"] = _normalize_node_bounds(metadata.get("node_bounds"))
            conn.execute(
                """
                UPDATE nodes
                SET metadata_json = ?, last_heartbeat_at = ?
                WHERE node_id = ?
                """,
                (json.dumps(metadata, sort_keys=True), _utcnow(), self.config.node_id),
            )
            conn.commit()
        return self.get_node_settings()

    def inspect_effective_movement_settings(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        target_identity_id: str | None = None,
    ) -> dict[str, Any]:
        requester_identity_id = str(identity_id)
        resolved_target_identity_id = str(target_identity_id or identity_id)
        self._require_identity(requester_identity_id)
        self._require_identity(resolved_target_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=requester_identity_id)
        return self.get_effective_movement_settings(identity_id=resolved_target_identity_id)

    def _set_identity_metadata_fields(
        self,
        *,
        identity_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                "SELECT metadata_json FROM identities WHERE identity_id = ?",
                (identity_id,),
            ).fetchone()
            if not row:
                raise IdentityNotFoundError(identity_id)
            metadata = json.loads(row["metadata_json"] or "{}")
            metadata.update(updates)
            conn.execute(
                "UPDATE identities SET metadata_json = ? WHERE identity_id = ?",
                (json.dumps(metadata, sort_keys=True), identity_id),
            )
            conn.commit()
        return metadata

    def get_home_destination(self, *, identity_id: str) -> dict[str, Any] | None:
        identity = self._get_identity_record(identity_id)
        return _normalize_home_destination(
            identity.get("metadata", {}).get(HOME_DESTINATION_METADATA_KEY),
            default_node_id=self.config.node_id,
        )

    def set_home_destination(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        room_id: str,
        x: float,
        y: float,
        z: float,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            room = conn.execute(
                """
                SELECT room_id, privacy_mode, min_x, min_y, min_z, max_x, max_y, max_z
                FROM rooms
                WHERE room_id = ? AND status != 'deleted'
                """,
                (room_id,),
            ).fetchone()
        if room is None:
            raise RoomNotFoundError(room_id)
        destination = _normalize_home_destination(
            {
                "node_id": self.config.node_id,
                "room_id": room_id,
                "position": {"x": x, "y": y, "z": z},
            },
            default_node_id=self.config.node_id,
        )
        assert destination is not None
        bounds = _room_bounds_from_row(room)
        position = destination["position"]
        if not _room_contains_point(bounds, x=position["x"], y=position["y"], z=position["z"]):
            raise SprawlNodeError("home_destination_outside_room")
        if _parcel_is_private(room) and not self._private_parcel_admits(
            room_id=room_id,
            identity_id=identity_id,
        ):
            raise SprawlNodeError("parcel_excluded")
        with self._connect(self.paths.runtime_db) as conn:
            identity_row = self._get_identity_record(identity_id)
            if not self._room_policy_allows(conn, room_id=room_id, identity=identity_row, action_key="join"):
                raise SprawlNodeError("home_destination_denied:join")
        metadata = self._set_identity_metadata_fields(
            identity_id=identity_id,
            updates={HOME_DESTINATION_METADATA_KEY: destination},
        )
        return dict(destination)

    def _go_home_internal(
        self,
        *,
        participant_id: str,
        identity_id: str,
        reason: str,
        suppress_active_movement_cancel: bool = False,
    ) -> dict[str, Any]:
        destination = self.get_home_destination(identity_id=identity_id)
        if destination is None:
            raise SprawlNodeError("home_destination_unset")
        if str(destination["node_id"]) != self.config.node_id:
            raise SprawlNodeError("home_destination_remote_unavailable")
        room_id = str(destination["room_id"])
        with self._connect(self.paths.runtime_db) as conn:
            room = conn.execute(
                """
                SELECT room_id, privacy_mode, min_x, min_y, min_z, max_x, max_y, max_z
                FROM rooms
                WHERE room_id = ? AND status != 'deleted'
                """,
                (room_id,),
            ).fetchone()
        if room is None:
            raise RoomNotFoundError(room_id)
        bounds = _room_bounds_from_row(room)
        position = dict(destination["position"])
        if not _room_contains_point(bounds, x=float(position["x"]), y=float(position["y"]), z=float(position["z"])):
            raise SprawlNodeError("home_destination_outside_room")
        if _parcel_is_private(room) and not self._private_parcel_admits(
            room_id=room_id,
            identity_id=identity_id,
        ):
            raise SprawlNodeError("parcel_excluded")
        identity = self._get_identity_record(identity_id)
        now = _utcnow()
        event_payload: dict[str, Any]
        with self._connect(self.paths.runtime_db) as conn:
            if not self._room_policy_allows(conn, room_id=room_id, identity=identity, action_key="join"):
                raise SprawlNodeError("home_destination_denied:join")
            if not suppress_active_movement_cancel:
                self._cancel_active_participant_movement(
                    conn,
                    participant_id=participant_id,
                    identity_id=identity_id,
                    reason=f"go_home:{reason}",
                )
            membership = self._active_room_membership_row(
                conn,
                participant_id=participant_id,
                identity_id=identity_id,
            )
            source_room_id = str(membership["room_id"]) if membership else None
            conn.execute(
                """
                UPDATE room_participants
                SET membership_state = 'left', left_at = COALESCE(left_at, ?)
                WHERE participant_id = ? AND identity_id = ? AND membership_state != 'left'
                """,
                (now, participant_id, identity_id),
            )
            self._connect_room_participant(
                conn,
                room_id=room_id,
                participant_id=participant_id,
                identity_id=identity_id,
                role_label=str(membership["role_label"]) if membership else "resident",
                transport_kind=str(membership["transport_kind"]) if membership else "native",
                visibility_policy=str(membership["visibility_policy"]) if membership else "full_room",
                continuity_policy=str(membership["continuity_policy"]) if membership else "native",
                client_context_ref=membership["client_context_ref"] if membership else None,
                identity_row=identity,
            )
            conn.execute(
                """
                INSERT INTO spatial_positions (
                    entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
                ) VALUES ('participant', ?, ?, ?, ?, ?, NULL, NULL, NULL, ?, ?)
                ON CONFLICT(entity_kind, entity_id) DO UPDATE SET
                    room_id = excluded.room_id,
                    x = excluded.x,
                    y = excluded.y,
                    z = excluded.z,
                    vx = excluded.vx,
                    vy = excluded.vy,
                    vz = excluded.vz,
                    updated_at = excluded.updated_at,
                    metadata_json = excluded.metadata_json
                """,
                (
                    participant_id,
                    room_id,
                    float(position["x"]),
                    float(position["y"]),
                    float(position["z"]),
                    now,
                    json.dumps(
                        {
                            "movement_mode": "go_home",
                            "home_reason": reason,
                        },
                        sort_keys=True,
                    ),
                ),
            )
            conn.commit()
            event_payload = {
                "participant_id": participant_id,
                "identity_id": identity_id,
                "source_room_id": source_room_id,
                "destination_room_id": room_id,
                "reason": reason,
                "position": {
                    "x": float(position["x"]),
                    "y": float(position["y"]),
                    "z": float(position["z"]),
                },
            }
            from sprawl_move_intent import movement_transition

            event_payload["transition"] = movement_transition(
                prior_room_id=source_room_id,
                current_room_id=room_id,
                kind="home",
            )
        room_ids = {room_id}
        if event_payload["source_room_id"]:
            room_ids.add(str(event_payload["source_room_id"]))
        for current_room_id in room_ids:
            self._emit_room_topology_event(
                room_id=current_room_id,
                event_kind="participant.went_home",
                payload=event_payload,
            )
        self._remember_landed_transition(
            participant_id=participant_id,
            transition=event_payload["transition"],
        )
        return {
            "destination": dict(destination),
            "location": self._inspect_participant_location_internal(
                participant_id=participant_id,
                identity_id=identity_id,
            ),
            "transition": event_payload["transition"],
        }

    def go_home(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        reason: str = "manual",
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        return self._go_home_internal(
            participant_id=participant_id,
            identity_id=identity_id,
            reason=reason or "manual",
        )

    def _movement_item_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        started_at = str(row["started_at"])
        estimated_arrival_at = str(row["estimated_arrival_at"])
        completed_at = str(row["completed_at"]) if row["completed_at"] else None
        progress = 0.0
        if str(row["status"]) == "active":
            start_epoch = _parse_utc(started_at).timestamp()
            arrival_epoch = _parse_utc(estimated_arrival_at).timestamp()
            now_epoch = _epoch_now()
            if arrival_epoch <= start_epoch:
                progress = 1.0
            else:
                progress = min(max((now_epoch - start_epoch) / (arrival_epoch - start_epoch), 0.0), 1.0)
        elif completed_at:
            progress = 1.0
        return {
            "movement_id": str(row["movement_id"]),
            "participant_id": str(row["participant_id"]),
            "identity_id": str(row["identity_id"]),
            "target_kind": str(row["target_kind"]),
            "source_room_id": str(row["source_room_id"]),
            "destination_room_id": str(row["destination_room_id"]),
            "movement_mode": str(row["movement_mode"]),
            "route": json.loads(row["route_json"] or "[]"),
            "route_preview": json.loads(row["route_preview_json"] or "{}"),
            "target": json.loads(row["target_json"] or "{}"),
            "metadata": json.loads(row["metadata_json"] or "{}"),
            "status": str(row["status"]),
            "started_at": started_at,
            "estimated_arrival_at": estimated_arrival_at,
            "completed_at": completed_at,
            "progress_ratio": progress,
        }

    def _active_participant_movement_row(
        self,
        conn: sqlite3.Connection,
        *,
        participant_id: str,
        identity_id: str | None = None,
    ) -> sqlite3.Row | None:
        query = """
            SELECT movement_id, participant_id, identity_id, target_kind, source_room_id,
                   destination_room_id, movement_mode, route_json, route_preview_json,
                   target_json, metadata_json, status, started_at, estimated_arrival_at, completed_at
            FROM participant_movements
            WHERE participant_id = ? AND status = 'active'
        """
        params: list[Any] = [participant_id]
        if identity_id is not None:
            query += " AND identity_id = ?"
            params.append(identity_id)
        query += " ORDER BY started_at DESC LIMIT 1"
        return conn.execute(query, tuple(params)).fetchone()

    def _cancel_active_participant_movement(
        self,
        conn: sqlite3.Connection,
        *,
        participant_id: str,
        identity_id: str,
        reason: str,
        status: str = "canceled",
    ) -> None:
        row = self._active_participant_movement_row(conn, participant_id=participant_id, identity_id=identity_id)
        if not row:
            return
        metadata = json.loads(row["metadata_json"] or "{}")
        metadata["canceled_reason"] = reason
        now = _utcnow()
        conn.execute(
            """
            UPDATE participant_movements
            SET status = ?, completed_at = ?, metadata_json = ?
            WHERE movement_id = ?
            """,
            (status, now, json.dumps(metadata, sort_keys=True), str(row["movement_id"])),
        )

    def _start_participant_movement(
        self,
        *,
        participant_id: str,
        identity_id: str,
        target_kind: str,
        route: list[dict[str, Any]],
        route_preview: dict[str, Any],
        target: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = _utcnow()
        duration_seconds = float(route_preview.get("estimated_duration_seconds") or 0.0)
        arrival_at = datetime.fromtimestamp(_epoch_now() + max(duration_seconds, 0.0), UTC).isoformat()
        movement_id = _uuid()
        source_room_id = str(route_preview["source_room_id"])
        destination_room_id = str(route_preview["destination_room_id"])
        movement_mode = str(route_preview["movement_mode"])
        movement_metadata = dict(metadata or {})
        with self._connect(self.paths.runtime_db) as conn:
            self._require_unfrozen(conn, source_room_id, identity_id)
            self._cancel_active_participant_movement(
                conn,
                participant_id=participant_id,
                identity_id=identity_id,
                reason="superseded",
                status="superseded",
            )
            conn.execute(
                """
                INSERT INTO participant_movements (
                    movement_id, participant_id, identity_id, target_kind, source_room_id,
                    destination_room_id, movement_mode, route_json, route_preview_json,
                    target_json, metadata_json, status, started_at, estimated_arrival_at, completed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, NULL)
                """,
                (
                    movement_id,
                    participant_id,
                    identity_id,
                    target_kind,
                    source_room_id,
                    destination_room_id,
                    movement_mode,
                    json.dumps(route, sort_keys=True),
                    json.dumps(route_preview, sort_keys=True),
                    json.dumps(target, sort_keys=True),
                    json.dumps(movement_metadata, sort_keys=True),
                    now,
                    arrival_at,
                ),
            )
            conn.commit()
        event_payload = {
            "movement_id": movement_id,
            "participant_id": participant_id,
            "identity_id": identity_id,
            "target_kind": target_kind,
            "source_room_id": source_room_id,
            "destination_room_id": destination_room_id,
            "movement_mode": movement_mode,
            "estimated_arrival_at": arrival_at,
            "route_length": int(route_preview.get("route_length") or len(route)),
        }
        for room_id in {source_room_id, destination_room_id}:
            self._emit_room_topology_event(
                room_id=room_id,
                event_kind="participant.travel_started",
                payload=event_payload,
            )
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT movement_id, participant_id, identity_id, target_kind, source_room_id,
                       destination_room_id, movement_mode, route_json, route_preview_json,
                       target_json, metadata_json, status, started_at, estimated_arrival_at, completed_at
                FROM participant_movements
                WHERE movement_id = ?
                """,
                (movement_id,),
            ).fetchone()
        assert row is not None
        return self._movement_item_from_row(row)

    def _complete_participant_movement(self, *, movement_id: str) -> None:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT movement_id, participant_id, identity_id, target_kind, source_room_id,
                       destination_room_id, movement_mode, route_json, route_preview_json,
                       target_json, metadata_json, status, started_at, estimated_arrival_at, completed_at
                FROM participant_movements
                WHERE movement_id = ? AND status = 'active'
                """,
                (movement_id,),
            ).fetchone()
        if not row:
            return
        item = self._movement_item_from_row(row)
        identity = self._get_identity_record(item["identity_id"])
        landed_room_id = str(item["destination_room_id"])
        try:
            self._execute_room_route(
                route=list(item["route"]),
                participant_id=item["participant_id"],
                identity_id=item["identity_id"],
                identity=identity,
                movement_mode=item["movement_mode"],
                metadata=dict(item["metadata"]),
                suppress_active_movement_cancel=True,
            )
            self._set_participant_position_internal(
                room_id=str(item["destination_room_id"]),
                participant_id=item["participant_id"],
                identity_id=item["identity_id"],
                x=float(item["target"]["x"]),
                y=float(item["target"]["y"]),
                z=float(item["target"]["z"]),
                movement_mode=item["movement_mode"],
                metadata=dict(item["metadata"]),
                require_auth=False,
                suppress_active_movement_cancel=True,
            )
            status = "completed"
        except Exception as exc:
            status = "failed"
            failure_reason = str(exc)
        else:
            failure_reason = ""
            with self._connect(self.paths.runtime_db) as conn:
                stored = conn.execute(
                    """
                    SELECT room_id
                    FROM spatial_positions
                    WHERE entity_kind = 'participant' AND entity_id = ?
                    """,
                    (item["participant_id"],),
                ).fetchone()
            if stored is not None and str(stored["room_id"] or "").strip():
                landed_room_id = str(stored["room_id"])
        completed_at = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            metadata = json.loads(row["metadata_json"] or "{}")
            if failure_reason:
                metadata["failure_reason"] = failure_reason
            conn.execute(
                """
                UPDATE participant_movements
                SET status = ?, completed_at = ?, metadata_json = ?
                WHERE movement_id = ?
                """,
                (status, completed_at, json.dumps(metadata, sort_keys=True), movement_id),
            )
            conn.commit()
        event_kind = "participant.travel_completed" if status == "completed" else "participant.travel_failed"
        payload = {
            "movement_id": movement_id,
            "participant_id": item["participant_id"],
            "identity_id": item["identity_id"],
            "source_room_id": item["source_room_id"],
            "destination_room_id": item["destination_room_id"],
            "target_kind": item["target_kind"],
            "completed_at": completed_at,
        }
        if status == "completed":
            from sprawl_move_intent import movement_transition

            source_room_id = str(item["source_room_id"])
            payload["transition"] = movement_transition(
                prior_room_id=source_room_id,
                current_room_id=landed_room_id,
                kind="none" if landed_room_id == source_room_id else "travel",
            )
            self._remember_landed_transition(
                participant_id=item["participant_id"],
                transition=payload["transition"],
            )
        if failure_reason:
            payload["failure_reason"] = failure_reason
        room_ids = {str(item["source_room_id"]), str(item["destination_room_id"])}
        if status == "completed" and landed_room_id:
            room_ids.add(landed_room_id)
        room_ids.discard("")
        for room_id in room_ids:
            self._emit_room_topology_event(
                room_id=room_id,
                event_kind=event_kind,
                payload=payload,
            )

    def _advance_participant_movements(self) -> None:
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT movement_id
                FROM participant_movements
                WHERE status = 'active' AND estimated_arrival_at <= ?
                ORDER BY estimated_arrival_at ASC
                """,
                (now,),
            ).fetchall()
        for row in rows:
            self._complete_participant_movement(movement_id=str(row["movement_id"]))

    def list_node_plugins(self) -> list[dict[str, Any]]:
        return self.list_node_plugins_for_identity()

    def _get_node_governance_row(self, conn: sqlite3.Connection) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT node_id, governing_group_id, governing_group_scope, updated_at
            FROM node_governance
            WHERE node_id = ?
            """,
            (self.config.node_id,),
        ).fetchone()

    def _normalize_group_scope(self, value: str | None) -> str:
        normalized = str(value or "local").strip().lower() or "local"
        if normalized not in {"local", "network"}:
            raise SprawlNodeError(f"invalid_group_scope:{value}")
        return normalized

    def _governing_group_ref(self, conn: sqlite3.Connection) -> tuple[str | None, str]:
        row = self._get_node_governance_row(conn)
        if row is None:
            return None, "local"
        if isinstance(row, sqlite3.Row):
            group_id_value = row["governing_group_id"]
            group_scope_value = row["governing_group_scope"] if "governing_group_scope" in row.keys() else "local"
        else:
            group_id_value = row[1] if len(row) > 1 else None
            group_scope_value = row[2] if len(row) > 2 else "local"
        group_id = str(group_id_value or "").strip()
        group_scope = self._normalize_group_scope(group_scope_value)
        return group_id or None, group_scope

    def _governing_group_id(self, conn: sqlite3.Connection) -> str | None:
        group_id, _ = self._governing_group_ref(conn)
        return group_id

    def _governing_group_scope(self, conn: sqlite3.Connection) -> str:
        _, group_scope = self._governing_group_ref(conn)
        return group_scope

    def _registry_group_query(self, group_id: str, section: str):
        try:
            key = _SNAPSHOT.load_signing_key(self.paths.keys_dir / "node.key")
        except (_SNAPSHOT.SnapshotError, OSError, ValueError):
            raise GroupNotFoundError(group_id) from None
        body = {"node_id": self.config.node_id, "signed_at": _utcnow(), "nonce": str(uuid.uuid4())}
        message = json.dumps({
            "action": "network_group." + ("read" if section == "detail" else section),
            "claims": {**body, "group_id": group_id},
        }, sort_keys=True, separators=(",", ":"))
        body["auth_signature"] = base64.b64encode(key.sign(message.encode())).decode("ascii")
        return self._registry_request(
            f"/network-groups/{quote(group_id, safe='')}/{section}/query", method="POST", body=body,
        )

    def _registry_get_network_group(self, group_id: str) -> dict[str, Any]:
        item = self._registry_group_query(group_id, "detail")
        if not isinstance(item, dict):
            raise GroupNotFoundError(group_id)
        item = dict(item)
        item["group_scope"] = "network"
        return item

    def _registry_list_network_group_members(self, group_id: str) -> list[dict[str, Any]]:
        items = self._registry_group_query(group_id, "members")
        if isinstance(items, dict):
            items = items.get("items")
        if not isinstance(items, list):
            raise GroupNotFoundError(group_id)
        return [dict(item) for item in items]

    def _registry_list_network_group_roles(self, group_id: str) -> list[dict[str, Any]]:
        items = self._registry_group_query(group_id, "roles")
        if isinstance(items, dict):
            items = items.get("items")
        if not isinstance(items, list):
            raise GroupNotFoundError(group_id)
        return [dict(item) for item in items]

    def _identity_in_network_group(self, *, identity_id: str, group_id: str) -> bool:
        group = self._registry_get_network_group(group_id)
        if str(group.get("owner_identity_id") or "") == identity_id:
            return True
        for member in self._registry_list_network_group_members(group_id):
            if str(member.get("identity_id") or "") != identity_id:
                continue
            return str(member.get("membership_state") or "") == "active"
        return False

    def _governing_group_record(self, *, group_id: str, group_scope: str) -> dict[str, Any]:
        if self._normalize_group_scope(group_scope) == "network":
            group = self._registry_get_network_group(group_id)
            group["roles"] = self._registry_list_network_group_roles(group_id)
            try:
                members = self._registry_list_network_group_members(group_id)
            except GroupNotFoundError:
                members = []
            group["member_count"] = len(members)
            return group
        return self.get_group(group_id)

    def _identity_group_role_ids(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        group_id: str,
        group_scope: str = "local",
    ) -> set[str]:
        normalized_scope = self._normalize_group_scope(group_scope)
        if normalized_scope == "network":
            members = self._registry_list_network_group_members(group_id)
            for member in members:
                if str(member.get("identity_id") or "") != identity_id:
                    continue
                if str(member.get("membership_state") or "") != "active":
                    return set()
                return {str(role.get("role_id")) for role in (member.get("roles") or []) if str(role.get("role_id") or "")}
            return set()
        rows = conn.execute(
            """
            SELECT gmr.role_id
            FROM group_member_roles gmr
            JOIN group_memberships gm ON gm.group_id = gmr.group_id AND gm.identity_id = gmr.identity_id
            WHERE gmr.group_id = ? AND gmr.identity_id = ? AND gm.membership_state = 'active'
            """,
            (group_id, identity_id),
        ).fetchall()
        return {str(row["role_id"]) for row in rows}

    def _plugin_role_policy_rows(
        self,
        conn: sqlite3.Connection,
        *,
        plugin_id: str,
        group_id: str,
        group_scope: str = "local",
    ) -> list[dict[str, Any]]:
        normalized_scope = self._normalize_group_scope(group_scope)
        if normalized_scope == "network":
            role_map = {
                str(role["role_id"]): role
                for role in self._registry_list_network_group_roles(group_id)
            }
            rows = conn.execute(
                """
                SELECT node_id, plugin_id, group_id, group_scope, role_id, access_mode, updated_at
                FROM node_plugin_role_policies
                WHERE node_id = ? AND plugin_id = ? AND group_id = ? AND group_scope = ?
                ORDER BY updated_at ASC
                """,
                (self.config.node_id, plugin_id, group_id, normalized_scope),
            ).fetchall()
            items: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                role = role_map.get(str(item["role_id"])) or {}
                item["role_key"] = str(role.get("role_key") or "")
                item["display_name"] = str(role.get("display_name") or item["role_id"])
                item["title"] = str(role.get("title") or "")
                item["protected"] = bool(role.get("protected"))
                item["permissions"] = list(role.get("permissions") or [])
                items.append(item)
            return items
        rows = conn.execute(
            """
            SELECT np.plugin_id, np.group_id, np.group_scope, np.role_id, np.access_mode, np.updated_at,
                   gr.role_key, gr.display_name, gr.title, gr.protected
            FROM node_plugin_role_policies np
            JOIN group_roles gr ON gr.role_id = np.role_id
            WHERE np.node_id = ? AND np.plugin_id = ? AND np.group_id = ? AND np.group_scope = ?
            ORDER BY gr.created_at ASC
            """,
            (self.config.node_id, plugin_id, group_id, normalized_scope),
        ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["protected"] = bool(item["protected"])
            items.append(item)
        return items

    def _plugin_governance_summary(
        self,
        conn: sqlite3.Connection,
        *,
        plugin_id: str,
    ) -> dict[str, Any] | None:
        group_id, group_scope = self._governing_group_ref(conn)
        if not group_id:
            return None
        group = self._governing_group_record(group_id=group_id, group_scope=group_scope)
        return {
            "node_id": self.config.node_id,
            "governing_group_id": group_id,
            "governing_group_scope": group_scope,
            "governing_group_key": group["group_key"],
            "governing_group_display_name": group["display_name"],
            "policies": self._plugin_role_policy_rows(
                conn,
                plugin_id=plugin_id,
                group_id=group_id,
                group_scope=group_scope,
            ),
        }

    def _plugin_governance_allows(
        self,
        conn: sqlite3.Connection,
        *,
        plugin_id: str,
        identity: dict[str, Any] | None,
    ) -> bool:
        summary = self._plugin_governance_summary(conn, plugin_id=plugin_id)
        if summary is None:
            return True
        policies = list(summary.get("policies") or [])
        if not policies:
            return True
        if identity is None:
            return False
        identity_id = str(identity["identity_id"])
        group_id = str(summary["governing_group_id"])
        group_scope = self._normalize_group_scope(str(summary.get("governing_group_scope") or "local"))
        if self._identity_has_group_permission(
            conn,
            identity_id=identity_id,
            group_id=group_id,
            group_scope=group_scope,
            permission_key="group.admin",
        ):
            return True
        role_ids = self._identity_group_role_ids(
            conn,
            identity_id=identity_id,
            group_id=group_id,
            group_scope=group_scope,
        )
        deny_roles = {str(item["role_id"]) for item in policies if str(item["access_mode"]) == "deny"}
        if role_ids.intersection(deny_roles):
            return False
        allow_roles = {str(item["role_id"]) for item in policies if str(item["access_mode"]) == "allow"}
        if allow_roles:
            return bool(role_ids.intersection(allow_roles))
        return True

    def _plugin_manifest_for_id(self, plugin_id: str) -> dict[str, Any] | None:
        if not plugin_id:
            return None
        manifest_path = self.paths.plugin_manifests_dir / f"{plugin_id}.json"
        if not manifest_path.exists():
            return None
        try:
            return json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def list_node_plugins_for_identity(self, identity_id: str | None = None) -> list[dict[str, Any]]:
        identity = self._get_identity_record(identity_id) if identity_id else None
        manifests: list[dict[str, Any]] = []
        with self._connect(self.paths.runtime_db) as conn:
            for manifest_path in sorted(self.paths.plugin_manifests_dir.glob("*.json")):
                try:
                    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                plugin_id = str(raw.get("plugin_id") or manifest_path.stem)
                plugin = {
                    "plugin_id": plugin_id,
                    "node_id": self.config.node_id,
                    "plugin_type": str(raw.get("plugin_type") or "node"),
                    "display_name": str(raw.get("display_name") or manifest_path.stem),
                    "creator_identity_id": str(raw.get("creator_identity_id") or ""),
                    "creator_display_name": str(raw.get("creator_display_name") or ""),
                    "version": str(raw.get("version") or "0.1.0"),
                    "required": bool(raw.get("required", False)),
                    "download_url": str(raw.get("download_url") or ""),
                    "content_hash": str(raw.get("content_hash") or ""),
                    "signature_metadata": raw.get("signature_metadata") or {},
                    "subscribable_features": list(raw.get("subscribable_features") or []),
                    "permission_requirements": list(raw.get("permission_requirements") or []),
                    "runtime_contract": raw.get("runtime_contract") or {},
                    "metadata": raw.get("metadata") or {},
                    "governance": self._plugin_governance_summary(conn, plugin_id=plugin_id),
                }
                if not self._permission_allows(plugin.get("permission_requirements") or [], identity):
                    continue
                if not self._plugin_governance_allows(conn, plugin_id=plugin_id, identity=identity):
                    continue
                manifests.append(plugin)
        return manifests

    def list_subscribable_features(self) -> list[dict[str, Any]]:
        return self.list_subscribable_features_for_identity()

    def list_subscribable_features_for_identity(self, identity_id: str | None = None) -> list[dict[str, Any]]:
        identity = self._get_identity_record(identity_id) if identity_id else None
        items: list[dict[str, Any]] = [
            {
                "feature_channel": "identity_presentation",
                "display_name": "Identity Presentation",
                "description": "Background canonical identity display updates such as badge-bearing name changes.",
                "source": "core",
                "default_subscribed": False,
                "required": False,
                "permission_requirements": [],
            },
            {
                "feature_channel": "room_presence",
                "display_name": "Room Presence",
                "description": "Participant presence and membership updates.",
                "source": "core",
                "default_subscribed": True,
                "required": False,
                "permission_requirements": [],
            },
            {
                "feature_channel": "chat_images",
                "display_name": "Chat images",
                "description": "Image links in chat. Fetch a thumbnail or full image on demand.",
                "source": "core",
                "default_subscribed": True,
                "required": False,
                "permission_requirements": [],
            },
            {
                "feature_channel": "room_messages",
                "display_name": "Room Messages",
                "description": "Public room chat and system-authored room events.",
                "source": "core",
                "default_subscribed": True,
                "required": False,
                "permission_requirements": [],
            },
            {
                "feature_channel": "requests",
                "display_name": "Requests",
                "description": "Actionable invitations, consent requests, and other mailbox-style governance or social items.",
                "source": "core",
                "default_subscribed": True,
                "required": False,
                "permission_requirements": [],
            },
            {
                "feature_channel": "artifacts",
                "display_name": "Artifacts",
                "description": "Shared artifact and artifact-lock events.",
                "source": "core",
                "default_subscribed": False,
                "required": False,
                "permission_requirements": [],
            },
            {
                "feature_channel": "objects",
                "display_name": "Objects",
                "description": "Generic room object updates, object channel deltas, and reconciliation events.",
                "source": "core",
                "default_subscribed": False,
                "required": False,
                "permission_requirements": [],
            },
            {
                "feature_channel": "positions",
                "display_name": "Positions",
                "description": "Participant and object spatial position updates.",
                "source": "core",
                "default_subscribed": False,
                "required": False,
                "permission_requirements": [],
            },
            {
                "feature_channel": "commerce",
                "display_name": "Commerce",
                "description": "Accounts, transfers, escrows, and related rails.",
                "source": "core",
                "default_subscribed": False,
                "required": False,
                "permission_requirements": [],
            },
            {
                "feature_channel": "system",
                "display_name": "System",
                "description": "Node health, room lifecycle, and protocol notices.",
                "source": "core",
                "default_subscribed": False,
                "required": False,
                "permission_requirements": [],
            },
        ]
        for plugin in self.list_node_plugins_for_identity(identity_id):
            for channel in plugin.get("subscribable_features") or []:
                if isinstance(channel, str):
                    feature = {
                        "feature_channel": channel,
                        "display_name": channel,
                        "description": "",
                        "source": plugin["plugin_id"],
                        "default_subscribed": False,
                        "required": bool(plugin.get("required", False)),
                        "permission_requirements": list(plugin.get("permission_requirements") or []),
                    }
                    if self._permission_allows(feature["permission_requirements"], identity):
                        items.append(feature)
                elif isinstance(channel, dict):
                    feature_requirements = list(plugin.get("permission_requirements") or []) + list(
                        channel.get("permission_requirements") or []
                    )
                    feature = {
                        "feature_channel": str(channel.get("feature_channel") or ""),
                        "display_name": str(channel.get("display_name") or channel.get("feature_channel") or ""),
                        "description": str(channel.get("description") or ""),
                        "source": plugin["plugin_id"],
                        "default_subscribed": bool(channel.get("default_subscribed", False)),
                        "required": bool(channel.get("required", plugin.get("required", False))),
                        "permission_requirements": feature_requirements,
                    }
                    if "fidelity" in channel:
                        feature["fidelity"] = channel.get("fidelity")
                    if self._permission_allows(feature_requirements, identity):
                        items.append(feature)
        from sprawl_stream_fidelity import ObservationError, published_fidelity

        kept = []
        for item in items:
            if not item["feature_channel"]:
                continue
            try:
                item["fidelity"] = published_fidelity(
                    item["feature_channel"],
                    item.get("fidelity"),
                )
            except ObservationError:
                continue
            kept.append(item)
        return kept

    def list_node_capabilities(self) -> list[dict[str, Any]]:
        return self.list_node_capabilities_for_identity()

    def list_node_capabilities_for_identity(self, identity_id: str | None = None) -> list[dict[str, Any]]:
        identity = self._get_identity_record(identity_id) if identity_id else None
        items = [
            {
                "capability_id": "room.list",
                "display_name": "List Rooms",
                "description": "List visible rooms on this node.",
                "method": "GET",
                "path": "/rooms",
                "requires_auth": False,
                "category": "rooms",
                "payload_fields": [],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.create",
                "display_name": "Create Room",
                "description": "Create a new room on this node.",
                "method": "POST",
                "path": "/rooms",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": [
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "title",
                    "purpose",
                    "privacy_mode",
                    "completion_rule",
                    "retry_policy",
                    "chat_binding_mode",
                    "map_visibility",
                    "avatar_collision_mode",
                    "entry_policy",
                    "wall_thickness",
                    "min_x",
                    "min_y",
                    "min_z",
                    "max_x",
                    "max_y",
                    "max_z",
                    "boundary_settings",
                    "metadata",
                    "land",
                ],
                "permission_requirements": ["room.create"],
            },
            {
                "capability_id": "room.edit",
                "display_name": "Edit Room",
                "description": "Edit room geometry and topology settings.",
                "method": "PATCH",
                "path": "/rooms/{room_id}",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": [
                    "room_id",
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "title",
                    "purpose",
                    "privacy_mode",
                    "completion_rule",
                    "retry_policy",
                    "chat_binding_mode",
                    "map_visibility",
                    "avatar_collision_mode",
                    "entry_policy",
                    "wall_thickness",
                    "min_x",
                    "min_y",
                    "min_z",
                    "max_x",
                    "max_y",
                    "max_z",
                    "boundary_settings",
                    "metadata",
                ],
                "permission_requirements": ["room.edit"],
            },
            {
                "capability_id": "room.delete",
                "display_name": "Delete Room",
                "description": "Delete a room from active topology while retaining historical records.",
                "method": "POST",
                "path": "/rooms/{room_id}/delete",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id", "identity_id", "participant_id", "auth_proof"],
                "permission_requirements": ["room.delete"],
            },
            {
                "capability_id": "room.complete",
                "display_name": "Complete Room",
                "description": "Mark a room complete. Archiving still requires the room to be complete.",
                "method": "POST",
                "path": "/rooms/{room_id}/complete",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id", "identity_id", "participant_id", "auth_proof", "stop_reason"],
                "permission_requirements": ["room.delete"],
            },
            {
                "capability_id": "room.join",
                "display_name": "Join Room",
                "description": "Join a room as a participant.",
                "method": "POST",
                "path": "/rooms/{room_id}/join",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.join.request",
                "display_name": "Create Join Request",
                "description": "Create a pending room join request for later allow or deny handling.",
                "method": "POST",
                "path": "/rooms/{room_id}/join_requests",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.join_requests",
                "display_name": "List Join Requests",
                "description": "List room join requests visible to the active moderator or operator.",
                "method": "POST",
                "path": "/rooms/{room_id}/join_requests/query",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id"],
                "permission_requirements": ["room.join_request_inspect"],
            },
            {
                "capability_id": "room.allow_join",
                "display_name": "Allow Join Request",
                "description": "Allow a pending room join request and activate room membership.",
                "method": "POST",
                "path": "/rooms/{room_id}/join_requests/{join_request_id}/allow",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id", "join_request_id"],
                "permission_requirements": ["room.join_request_inspect"],
            },
            {
                "capability_id": "room.deny_join",
                "display_name": "Deny Join Request",
                "description": "Deny a pending room join request with a reason.",
                "method": "POST",
                "path": "/rooms/{room_id}/join_requests/{join_request_id}/deny",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id", "join_request_id"],
                "permission_requirements": ["room.kick"],
            },
            {
                "capability_id": "room.participants",
                "display_name": "List Participants",
                "description": "Fetch current room participants.",
                "method": "GET",
                "path": "/rooms/{room_id}/participants",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.leave",
                "display_name": "Leave Room",
                "description": "Leave a room as the signed-in participant.",
                "method": "POST",
                "path": "/rooms/{room_id}/leave",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id", "participant_id", "identity_id", "auth_proof"],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.kick",
                "display_name": "Kick Participant",
                "description": "Remove a participant from a room using node governance.",
                "method": "POST",
                "path": "/rooms/{room_id}/kick",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id", "target_participant_id"],
                "permission_requirements": ["room.kick"],
            },
            {
                "capability_id": "room.ban",
                "display_name": "Ban Identity From Room",
                "description": "Deny room rejoin for an identity and remove active participants for that identity.",
                "method": "POST",
                "path": "/rooms/{room_id}/ban",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id", "target_identity_id"],
                "permission_requirements": ["room.kick"],
            },
            {
                "capability_id": "room.messages",
                "display_name": "Fetch Room Messages",
                "description": "Fetch room message history.",
                "method": "GET",
                "path": "/rooms/{room_id}/messages",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.say",
                "display_name": "Send Room Message",
                "description": "Post a public message into a room.",
                "method": "POST",
                "path": "/rooms/{room_id}/messages",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["room_id", "body", "chat_mode", "message_kind", "image_base64"],
                "permission_requirements": [],
            },
            {
                "capability_id": "chat.policy",
                "display_name": "Read Chat Policy",
                "description": "Read the node chat cap and the parcel the caller is standing in.",
                "method": "POST",
                "path": "/chat/policy",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof"],
                "permission_requirements": [],
            },
            {
                "capability_id": "chat.image.report",
                "display_name": "Report a chat image",
                "description": "Flag an image you can currently hear for moderator review.",
                "method": "POST",
                "path": "/chat/images/report",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "image_message_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "chat.images",
                "display_name": "Enable or disable chat images",
                "description": "Node owner or governing group with chat.images.manage.",
                "method": "POST",
                "path": "/chat/images",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "enabled"],
                "permission_requirements": [],
            },
            {
                "capability_id": "chat.node_limits",
                "display_name": "Set Node Chat Limits",
                "description": "The node owner sets the longest chat message and how often someone may speak.",
                "method": "POST",
                "path": "/chat/node_limits",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "max_chars", "max_per_minute"],
                "permission_requirements": [],
            },
            {
                "capability_id": "chat.parcel_limits",
                "display_name": "Set Parcel Chat Limits",
                "description": "The parcel renter sets a shorter message or a slower rate. Null inherits the node.",
                "method": "POST",
                "path": "/chat/parcel_limits",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "parcel_id", "max_chars", "max_per_minute"],
                "permission_requirements": [],
            },
            {
                "capability_id": "chat.parcel_privacy",
                "display_name": "Set Parcel Chat Privacy",
                "description": "The parcel owner sets whether chat leaves the parcel and whether outside chat comes in.",
                "method": "POST",
                "path": "/chat/parcel_privacy",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "parcel_id", "emit_public", "receive_outside"],
                "permission_requirements": [],
            },
            {
                "capability_id": "chat.audible",
                "display_name": "Read Audible Chat",
                "description": "Read the chat this person can hear from where they stand. The room log stays complete.",
                "method": "POST",
                "path": "/chat/audible",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "limit", "image_message_id", "image_size"],
                "permission_requirements": [],
            },
            {
                "capability_id": "sound.publish",
                "display_name": "Publish Sound Reach",
                "description": "Who can hear a voice, a stream, a sound effect, or a plugin sound. This stores nothing.",
                "method": "POST",
                "path": "/sound/publish",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "source", "mode", "x", "y", "z"],
                "permission_requirements": [],
            },
            {
                "capability_id": "status.line",
                "display_name": "Read Status Line",
                "description": "Read this person's status line. Other people see it only in the same parcel.",
                "method": "POST",
                "path": "/status/line",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof"],
                "permission_requirements": [],
            },
            {
                "capability_id": "status.set",
                "display_name": "Set Status Line",
                "description": "Set this person's status line. One line, at most 32 characters. Empty clears it.",
                "method": "POST",
                "path": "/status/set",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "text"],
                "permission_requirements": [],
            },
            {
                "capability_id": "status.enabled",
                "display_name": "Enable Status Lines",
                "description": "The node owner turns status lines on or off for the whole node.",
                "method": "POST",
                "path": "/status/enabled",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "enabled"],
                "permission_requirements": [],
            },
            {
                "capability_id": "status.present",
                "display_name": "Read Present Status Lines",
                "description": "Read the status lines of people standing in this parcel. Other parcels stay off.",
                "method": "POST",
                "path": "/status/present",
                "requires_auth": True,
                "category": "rooms",
                "payload_fields": ["identity_id", "participant_id", "auth_proof"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.local_policy",
                "display_name": "Read Local Group Creation Policy",
                "description": "Check whether residents may create node-local groups or only the node owner may.",
                "method": "POST",
                "path": "/groups/local-policy",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["identity_id", "participant_id", "auth_proof"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.local_policy.enabled",
                "display_name": "Set Local Group Creation Policy",
                "description": "The node owner allows or restricts resident creation of node-local groups.",
                "method": "POST",
                "path": "/groups/local-policy/enabled",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "enabled"],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.create",
                "display_name": "Create Object",
                "description": "Create an object instance owned by the active identity. If a room is supplied, placement obeys room authority.",
                "method": "POST",
                "path": "/objects",
                "requires_auth": True,
                "category": "objects",
                "payload_fields": ["object_kind", "display_name", "room_id", "state", "metadata"],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.state",
                "display_name": "Update Object State",
                "description": "Replace an owned object's state and metadata. A plugin definition add uses this and does not replace the item class.",
                "method": "POST",
                "path": "/objects/{object_id}/state",
                "requires_auth": True,
                "category": "objects",
                "payload_fields": ["object_id", "state", "metadata"],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.delete",
                "display_name": "Pick Up Object",
                "description": "Let the owner reclaim their own object into inventory from anywhere, including when they cannot enter the parcel.",
                "method": "DELETE",
                "path": "/objects/{object_id}",
                "requires_auth": True,
                "category": "objects",
                "payload_fields": ["object_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.return_to_owner",
                "display_name": "Return Object To Owner",
                "description": "Return a placed object the caller does not own. The role must list parcel.return_object_to_owner. The object's owner can recover their own object without that key.",
                "method": "POST",
                "path": "/objects/{object_id}/return_to_owner",
                "requires_auth": True,
                "category": "objects",
                "payload_fields": ["object_id"],
                "permission_requirements": ["parcel.return_object_to_owner"],
            },
            {
                "capability_id": "object.action_availability.set",
                "display_name": "Set Object Action Availability",
                "description": "Set an object's declared action availability mode.",
                "method": "POST",
                "path": "/objects/{object_id}/action_availability",
                "requires_auth": True,
                "category": "objects",
                "payload_fields": ["object_id", "action_id", "mode", "owner_override"],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.action.execute",
                "display_name": "Execute Declared Object Action",
                "description": "Execute a manifest-declared object action using the object's control surface.",
                "method": "POST",
                "path": "/objects/{object_id}/actions/execute",
                "requires_auth": True,
                "category": "objects",
                "payload_fields": ["object_id", "action_id", "parameters"],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.inspect",
                "display_name": "Inspect Object",
                "description": "Fetch machine-readable object details and control surface metadata.",
                "method": "GET",
                "path": "/objects/{object_id}/inspect",
                "requires_auth": False,
                "category": "objects",
                "payload_fields": ["object_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.objects",
                "display_name": "List Room Objects",
                "description": "Fetch objects visible in a room.",
                "method": "GET",
                "path": "/rooms/{room_id}/objects",
                "requires_auth": True,
                "category": "objects",
                "payload_fields": ["room_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "parcel.artifacts",
                "display_name": "List Rezzed Artifacts",
                "description": "List every artifact rezzed on a parcel. A renderer uses this list. It does not return a path.",
                "method": "POST",
                "path": "/parcels/{parcel_id}/artifacts/rezzed",
                "requires_auth": True,
                "category": "artifacts",
                "payload_fields": ["parcel_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.channel.publish",
                "display_name": "Publish Object Channel Event",
                "description": "Publish an ordered telemetry, prediction, or state-delta event for an object channel.",
                "method": "POST",
                "path": "/objects/{object_id}/channels/{channel}/events",
                "requires_auth": True,
                "category": "objects",
                "payload_fields": [
                    "object_id",
                    "channel",
                    "event_kind",
                    "sequence_id",
                    "prior_sequence_id",
                    "authoritative",
                    "confidence",
                    "payload",
                ],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.channel.reconcile",
                "display_name": "Reconcile Object Channel",
                "description": "Record a confirmed, diverged, or fault reconciliation result for an object channel.",
                "method": "POST",
                "path": "/objects/{object_id}/channels/{channel}/reconcile",
                "requires_auth": True,
                "category": "objects",
                "payload_fields": [
                    "object_id",
                    "channel",
                    "sequence_id",
                    "prior_sequence_id",
                    "divergence_kind",
                    "predicted_sequence_id",
                    "authoritative_sequence_id",
                    "summary",
                ],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.channel.list",
                "display_name": "List Object Channel Events",
                "description": "Fetch ordered object channel events for telemetry, predictions, and reconciliation.",
                "method": "GET",
                "path": "/objects/{object_id}/channels/{channel}/events",
                "requires_auth": False,
                "category": "objects",
                "payload_fields": ["object_id", "channel", "after_sequence_id", "authoritative_only"],
                "permission_requirements": [],
            },
            {
                "capability_id": "object.position",
                "display_name": "Set Object Position",
                "description": "Set spatial coordinates and velocity for an object owned by the active identity.",
                "method": "POST",
                "path": "/objects/{object_id}/position",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["object_id", "x", "y", "z", "vx", "vy", "vz", "metadata"],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.positions",
                "display_name": "List Room Positions",
                "description": "Fetch participant and object spatial positions visible in a room.",
                "method": "GET",
                "path": "/rooms/{room_id}/positions",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["room_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.location",
                "display_name": "Inspect Participant Location",
                "description": "Fetch the current room, position, adjacencies, and local portals for an authenticated participant.",
                "method": "POST",
                "path": "/participants/{participant_id}/location",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.movement",
                "display_name": "Inspect Participant Movement",
                "description": "Fetch the current authenticated participant's active movement record and progress, if any.",
                "method": "POST",
                "path": "/participants/{participant_id}/movement",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.home.set",
                "display_name": "Set Home Destination",
                "description": "Set the authenticated participant identity's same-node home room and coordinate.",
                "method": "POST",
                "path": "/participants/{participant_id}/home",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof", "room_id", "x", "y", "z"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.go_home",
                "display_name": "Go Home",
                "description": "Instantly return an authenticated participant to their designated home destination.",
                "method": "POST",
                "path": "/participants/{participant_id}/go_home",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof", "reason"],
                "permission_requirements": [],
            },
            {
                "capability_id": "presence.restore",
                "display_name": "Restore Presence",
                "description": "Restore the last authorized position, or home, when a reconnect names no room. An explicit join does not use this.",
                "method": "POST",
                "path": "/presence/restore",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "role_label", "transport_kind"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.goto_coordinate",
                "display_name": "Go To Coordinate",
                "description": "Move an authenticated participant toward a specific coordinate using ordinary room movement rules.",
                "method": "POST",
                "path": "/participants/{participant_id}/goto_coordinate",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof", "x", "y", "z", "movement_mode", "metadata"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.goto_coordinate.preview",
                "display_name": "Preview Go To Coordinate",
                "description": "Preview the room route and ETA for moving an authenticated participant toward a specific coordinate.",
                "method": "POST",
                "path": "/participants/{participant_id}/goto_coordinate/preview",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof", "x", "y", "z", "movement_mode"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.goto_object",
                "display_name": "Go To Object",
                "description": "Move an authenticated participant to the current position of an object using ordinary room movement rules.",
                "method": "POST",
                "path": "/participants/{participant_id}/goto_object",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof", "object_id", "movement_mode", "metadata"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.goto_object.preview",
                "display_name": "Preview Go To Object",
                "description": "Preview the room route and ETA for moving an authenticated participant to an object.",
                "method": "POST",
                "path": "/participants/{participant_id}/goto_object/preview",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof", "object_id", "movement_mode"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.goto_participant",
                "display_name": "Go To Participant",
                "description": "Move an authenticated participant to the current position of another participant using ordinary room movement rules.",
                "method": "POST",
                "path": "/participants/{participant_id}/goto_participant",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof", "target_participant_id", "movement_mode", "metadata"],
                "permission_requirements": [],
            },
            {
                "capability_id": "participant.goto_participant.preview",
                "display_name": "Preview Go To Participant",
                "description": "Preview the room route and ETA for moving an authenticated participant to another participant.",
                "method": "POST",
                "path": "/participants/{participant_id}/goto_participant/preview",
                "requires_auth": True,
                "category": "positions",
                "payload_fields": ["participant_id", "identity_id", "auth_proof", "target_participant_id", "movement_mode"],
                "permission_requirements": [],
            },
            {
                "capability_id": "request.list",
                "display_name": "List Consent Requests",
                "description": "List pending or resolved consent requests addressed to the authenticated identity.",
                "method": "POST",
                "path": "/requests/query",
                "requires_auth": True,
                "category": "requests",
                "payload_fields": ["request_kind", "request_state"],
                "permission_requirements": [],
            },
            {
                "capability_id": "request.accept",
                "display_name": "Accept Consent Request",
                "description": "Accept a pending consent request addressed to the authenticated identity.",
                "method": "POST",
                "path": "/requests/{request_id}/accept",
                "requires_auth": True,
                "category": "requests",
                "payload_fields": ["request_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "request.decline",
                "display_name": "Decline Consent Request",
                "description": "Decline a pending consent request addressed to the authenticated identity.",
                "method": "POST",
                "path": "/requests/{request_id}/decline",
                "requires_auth": True,
                "category": "requests",
                "payload_fields": ["request_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "friend.list",
                "display_name": "List Friends",
                "description": "List accepted friendships and current node-visible online status.",
                "method": "POST",
                "path": "/friends/query",
                "requires_auth": True,
                "category": "social",
                "payload_fields": [],
                "permission_requirements": [],
            },
            {
                "capability_id": "friend.request",
                "display_name": "Send Friend Request",
                "description": "Send a friend request to another identity through the generic request primitive.",
                "method": "POST",
                "path": "/friends/requests",
                "requires_auth": True,
                "category": "social",
                "payload_fields": ["target_identity_id", "request_ttl_seconds"],
                "permission_requirements": [],
            },
            {
                "capability_id": "teleport.offer",
                "display_name": "Offer Teleport",
                "description": "Offer another identity a teleport to where the sender is standing.",
                "method": "POST",
                "path": "/teleports/offers",
                "requires_auth": True,
                "category": "requests",
                "payload_fields": ["target_identity_id", "landmark", "request_ttl_seconds"],
                "permission_requirements": [],
            },
            {
                "capability_id": "ad.post",
                "display_name": "Post Ad",
                "description": "Post an ad on this node's board. Another profile on this node can search it.",
                "method": "POST",
                "path": "/ads",
                "requires_auth": True,
                "category": "social",
                "payload_fields": ["ad"],
                "permission_requirements": [],
            },
            {
                "capability_id": "ad.search",
                "display_name": "Search Ads",
                "description": "Search ads posted on this node's board.",
                "method": "POST",
                "path": "/ads/query",
                "requires_auth": True,
                "category": "social",
                "payload_fields": ["query", "category", "limit", "offset"],
                "permission_requirements": [],
            },
            {
                "capability_id": "ad.withdraw",
                "display_name": "Withdraw Ad",
                "description": "Take down an ad the authenticated identity posted.",
                "method": "POST",
                "path": "/ads/withdraw",
                "requires_auth": True,
                "category": "social",
                "payload_fields": ["ad_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "friend.remove",
                "display_name": "Remove Friend",
                "description": "Remove an accepted friendship and revoke the continuing social link.",
                "method": "POST",
                "path": "/friends/{friend_identity_id}/remove",
                "requires_auth": True,
                "category": "social",
                "payload_fields": ["friend_identity_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "user.datastream.request",
                "display_name": "Request User Datastream",
                "description": "Request a revocable user-to-user datastream grant for global messaging or other consented plugin channels.",
                "method": "POST",
                "path": "/user-streams/requests",
                "requires_auth": True,
                "category": "social",
                "payload_fields": ["target_identity_id", "stream_kind", "relay_mode", "plugin_id", "request_ttl_seconds", "metadata"],
                "permission_requirements": [],
            },
            {
                "capability_id": "user.datastream.list",
                "display_name": "List User Datastreams",
                "description": "List active or revoked user-to-user datastream grants visible to the authenticated identity.",
                "method": "POST",
                "path": "/user-streams/query",
                "requires_auth": True,
                "category": "social",
                "payload_fields": ["peer_identity_id", "status"],
                "permission_requirements": [],
            },
            {
                "capability_id": "user.datastream.revoke",
                "display_name": "Revoke User Datastream",
                "description": "Revoke a continuing user-to-user datastream grant and close the consented channel.",
                "method": "POST",
                "path": "/user-streams/{stream_id}/revoke",
                "requires_auth": True,
                "category": "social",
                "payload_fields": ["stream_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.list",
                "display_name": "List Groups",
                "description": "List node-local groups and their basic profile data.",
                "method": "GET",
                "path": "/groups",
                "requires_auth": False,
                "category": "groups",
                "payload_fields": [],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.create",
                "display_name": "Create Group",
                "description": "Create a node-local group with owner role metadata and optional relay-backed chat binding.",
                "method": "POST",
                "path": "/groups",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["display_name", "description", "image_url", "visibility", "relay_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.delete",
                "display_name": "Delete Group",
                "description": "Delete a node-local group you own or administer.",
                "method": "POST",
                "path": "/groups/{group_id}/delete",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.relay.set",
                "display_name": "Set Group Relay",
                "description": "Bind a node-local group to a relay for private group chat transport.",
                "method": "POST",
                "path": "/groups/{group_id}/relay",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id", "relay_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.relay.clear",
                "display_name": "Clear Group Relay",
                "description": "Remove a relay binding and disable private group chat for a node-local group.",
                "method": "POST",
                "path": "/groups/{group_id}/relay/clear",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.members.list",
                "display_name": "List Group Members",
                "description": "Fetch group membership state and profile basics for a group.",
                "method": "GET",
                "path": "/groups/{group_id}/members",
                "requires_auth": False,
                "category": "groups",
                "payload_fields": ["group_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.member.add",
                "display_name": "Invite Group Member",
                "description": "Invite an identity into a group. The invited identity must accept before membership becomes active.",
                "method": "POST",
                "path": "/groups/{group_id}/members",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id", "member_identity_id", "membership_state", "invite_ttl_seconds"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.invitations.list",
                "display_name": "List Group Invitations",
                "description": "List pending group invitations for the authenticated identity.",
                "method": "POST",
                "path": "/groups/invitations",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": [],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.roles.list",
                "display_name": "List Group Roles",
                "description": "Fetch roles and fine-grained permission sets defined for a group.",
                "method": "GET",
                "path": "/groups/{group_id}/roles",
                "requires_auth": False,
                "category": "groups",
                "payload_fields": ["group_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.role.create",
                "display_name": "Create Group Role",
                "description": "Create a titled role with fine-grained permissions inside a group.",
                "method": "POST",
                "path": "/groups/{group_id}/roles",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id", "display_name", "title", "permissions"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.role.assign",
                "display_name": "Assign Group Role",
                "description": "Assign an existing group role to a group member.",
                "method": "POST",
                "path": "/groups/{group_id}/roles/assign",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id", "member_identity_id", "role_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.role.unassign",
                "display_name": "Unassign Group Role",
                "description": "Remove an assigned group role from a group member.",
                "method": "POST",
                "path": "/groups/{group_id}/roles/unassign",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id", "member_identity_id", "role_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.role.update",
                "display_name": "Update Group Role",
                "description": "Change a group role's name and the permissions it carries. A protected role stays.",
                "method": "POST",
                "path": "/groups/{group_id}/roles/{role_id}",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id", "role_id", "display_name", "title", "permissions"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.role.delete",
                "display_name": "Delete Group Role",
                "description": "Remove a group role. A protected role stays.",
                "method": "POST",
                "path": "/groups/{group_id}/roles/{role_id}/delete",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id", "role_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.invitation.accept",
                "display_name": "Accept Group Invitation",
                "description": "Accept a pending invitation for the authenticated identity.",
                "method": "POST",
                "path": "/groups/{group_id}/invitations/accept",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "group.invitation.decline",
                "display_name": "Decline Group Invitation",
                "description": "Decline a pending group invitation for the authenticated identity.",
                "method": "POST",
                "path": "/groups/{group_id}/invitations/decline",
                "requires_auth": True,
                "category": "groups",
                "payload_fields": ["group_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.policy.list",
                "display_name": "List Room Policies",
                "description": "Inspect room-scoped allow and deny rules for join and speak actions.",
                "method": "GET",
                "path": "/rooms/{room_id}/policies",
                "requires_auth": False,
                "category": "moderation",
                "payload_fields": ["room_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.policy.set",
                "display_name": "Set Room Policy",
                "description": "Set an allow, deny, or inherit room policy rule for identities, groups, or roles.",
                "method": "POST",
                "path": "/rooms/{room_id}/policies",
                "requires_auth": True,
                "category": "moderation",
                "payload_fields": [
                    "room_id",
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "action_key",
                    "target_kind",
                    "target_ref",
                    "access_mode",
                    "reason",
                    "expires_at",
                ],
                "permission_requirements": [],
            },
            {
                "capability_id": "room.policy_rule",
                "display_name": "Maintain Room List",
                "description": "Add or remove an allow, deny, or ban row for a room the caller can already manage.",
                "method": "POST",
                "path": "/rooms/{room_id}/policy_rules",
                "requires_auth": True,
                "category": "moderation",
                "payload_fields": [
                    "room_id",
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "plugin_id",
                    "target_kind",
                    "target_ref",
                    "access_mode",
                    "change",
                    "reason",
                ],
                "permission_requirements": [],
            },
            {
                "capability_id": "node.governance.get",
                "display_name": "Inspect Node Governance",
                "description": "Inspect the node's governing group and plugin role policy state.",
                "method": "GET",
                "path": "/node/governance",
                "requires_auth": False,
                "category": "governance",
                "payload_fields": [],
                "permission_requirements": [],
            },
            {
                "capability_id": "node.presence.inspect",
                "display_name": "Inspect Node Presence",
                "description": "Fetch the authenticated node-visible participant roster plus the current deterministic presence nonce and hash.",
                "method": "GET",
                "path": "/node/presence",
                "requires_auth": True,
                "category": "presence",
                "payload_fields": [],
                "permission_requirements": [],
            },
            {
                "capability_id": "node.presence.witness",
                "display_name": "Witness Node Presence",
                "description": "Submit a witness receipt confirming the current published node presence nonce and hash.",
                "method": "POST",
                "path": "/node/presence/witness",
                "requires_auth": True,
                "category": "presence",
                "payload_fields": [
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "presence_nonce",
                    "presence_hash",
                    "participant_count",
                ],
                "permission_requirements": [],
            },
            {
                "capability_id": "node.presence.validation_report.create",
                "display_name": "Report Presence Validation Mismatch",
                "description": "Report a confirmed node presence hash or nonce mismatch so moderation and security can inspect it.",
                "method": "POST",
                "path": "/node/presence/validation_reports",
                "requires_auth": True,
                "category": "presence",
                "payload_fields": [
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "mismatch_kind",
                    "node_presence_nonce",
                    "node_presence_hash",
                    "locally_computed_presence_nonce",
                    "locally_computed_presence_hash",
                    "participant_count",
                    "grace_window_ms",
                    "details",
                ],
                "permission_requirements": [],
            },
            {
                "capability_id": "node.presence.validation_reports.list",
                "display_name": "List Presence Validation Reports",
                "description": "Inspect recent confirmed node presence mismatch reports for moderation and security review.",
                "method": "GET",
                "path": "/node/presence/validation_reports",
                "requires_auth": True,
                "category": "presence",
                "payload_fields": [],
                "permission_requirements": ["room.kick"],
            },
            {
                "capability_id": "node.settings.get",
                "display_name": "Inspect Node Settings",
                "description": "Inspect node-level movement and policy settings exposed by the node.",
                "method": "GET",
                "path": "/node/settings",
                "requires_auth": False,
                "category": "governance",
                "payload_fields": [],
                "permission_requirements": [],
            },
            {
                "capability_id": "node.settings.movement.set",
                "display_name": "Set Node Movement Settings",
                "description": "Set node-level walking and running speed limits.",
                "method": "POST",
                "path": "/node/settings/movement",
                "requires_auth": True,
                "category": "governance",
                "payload_fields": [
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "walk_speed_limit_mps",
                    "run_speed_limit_mps",
                ],
                "permission_requirements": ["node.settings.edit"],
            },
            {
                "capability_id": "node.settings.movement.identity.set",
                "display_name": "Set Identity Movement Policy",
                "description": "Set per-identity walking and running speed limits on this node.",
                "method": "POST",
                "path": "/node/settings/movement/identity",
                "requires_auth": True,
                "category": "governance",
                "payload_fields": [
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "target_identity_id",
                    "walk_speed_limit_mps",
                    "run_speed_limit_mps",
                    "metadata",
                ],
                "permission_requirements": ["node.settings.edit"],
            },
            {
                "capability_id": "node.settings.movement.group.set",
                "display_name": "Set Group Movement Policy",
                "description": "Set per-group walking and running speed limits on this node.",
                "method": "POST",
                "path": "/node/settings/movement/group",
                "requires_auth": True,
                "category": "governance",
                "payload_fields": [
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "group_id",
                    "group_scope",
                    "walk_speed_limit_mps",
                    "run_speed_limit_mps",
                    "metadata",
                ],
                "permission_requirements": ["node.settings.edit"],
            },
            {
                "capability_id": "node.settings.movement.effective.inspect",
                "display_name": "Inspect Effective Movement Settings",
                "description": "Inspect the effective walking and running speed limits that apply to an identity on this node.",
                "method": "POST",
                "path": "/node/settings/movement/effective",
                "requires_auth": True,
                "category": "governance",
                "payload_fields": [
                    "identity_id",
                    "participant_id",
                    "auth_proof",
                    "target_identity_id",
                ],
                "permission_requirements": [],
            },
            {
                "capability_id": "node.governance.group.set",
                "display_name": "Set Governing Group",
                "description": "Assign or clear the node's governing group. Changing groups clears existing plugin role policies.",
                "method": "POST",
                "path": "/node/governance/group",
                "requires_auth": True,
                "category": "governance",
                "payload_fields": ["identity_id", "participant_id", "auth_proof", "group_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "node.plugin.role_policies.list",
                "display_name": "List Node Plugin Role Policies",
                "description": "List explicit allow, deny, or inherited role policy state for a node plugin.",
                "method": "GET",
                "path": "/node/plugins/{plugin_id}/role_policies",
                "requires_auth": False,
                "category": "governance",
                "payload_fields": ["plugin_id"],
                "permission_requirements": [],
            },
            {
                "capability_id": "node.plugin.role_policies.set",
                "display_name": "Set Node Plugin Role Policy",
                "description": "Set allow, deny, or inherit policy for a governing-group role against a node plugin.",
                "method": "POST",
                "path": "/node/plugins/{plugin_id}/role_policies",
                "requires_auth": True,
                "category": "governance",
                "payload_fields": ["plugin_id", "identity_id", "participant_id", "auth_proof", "role_id", "access_mode"],
                "permission_requirements": [],
            },
        ]
        # Advertise the applicable grant for moderators who can also deny requests.
        if identity and self._permission_allows(["room.kick"], identity):
            for item in items:
                if item["capability_id"] in {"room.join_requests", "room.allow_join"}:
                    item["permission_requirements"] = ["room.kick"]
        return [item for item in items if self._permission_allows(item.get("permission_requirements") or [], identity)]

    def resolve_session_identity(self, login_id: str, session_token: str) -> str | None:
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                """
                SELECT identity_id, status, expires_at
                FROM session_logins
                WHERE login_id = ? AND session_token = ?
                """,
                (login_id, session_token),
            ).fetchone()
        if not row or row["status"] != "active":
            return None
        expires_at = str(row["expires_at"] or "")
        if expires_at and expires_at <= _utcnow():
            return None
        return str(row["identity_id"])

    def resolve_session_context(self, login_id: str, session_token: str) -> dict[str, Any] | None:
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                """
                SELECT identity_id, session_binding, session_binding_kind, status, expires_at
                FROM session_logins
                WHERE login_id = ? AND session_token = ?
                """,
                (login_id, session_token),
            ).fetchone()
        if not row or row["status"] != "active":
            return None
        expires_at = str(row["expires_at"] or "")
        if expires_at and expires_at <= _utcnow():
            return None
        context = {
            "identity_id": str(row["identity_id"]),
            "participant_id": str(row["session_binding"] or ""),
            "session_binding_kind": str(row["session_binding_kind"] or ""),
            "login_id": str(login_id),
        }
        room_id = self._active_membership_room(
            participant_id=context["participant_id"],
            identity_id=context["identity_id"],
        )
        if room_id:
            context["room_id"] = room_id
        return context

    def _active_membership_room(self, *, participant_id: str, identity_id: str) -> str:
        """The room this participant is still in. A login row does not store it."""
        participant_id = str(participant_id or "").strip()
        identity_id = str(identity_id or "").strip()
        if not participant_id or not identity_id:
            return ""
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT room_id
                FROM room_participants
                WHERE participant_id = ? AND identity_id = ? AND membership_state != 'left'
                ORDER BY joined_at DESC
                LIMIT 1
                """,
                (participant_id, identity_id),
            ).fetchone()
        if not row:
            return ""
        return str(row["room_id"] or "").strip()

    def _get_identity_record(self, identity_id: str) -> dict[str, Any]:
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                """
                SELECT identity_id, identity_kind, display_name, public_key, key_type,
                       anonymity_mode, status, trust_origin, created_at, metadata_json
                FROM identities
                WHERE identity_id = ?
                """,
                (identity_id,),
            ).fetchone()
        if not row and self._registry_backed_enabled():
            remote = self._resolve_registry_identity(identity_id=identity_id)
            if remote is not None:
                return self._get_identity_record(identity_id)
        if not row:
            raise IdentityNotFoundError(identity_id)
        item = dict(row)
        item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
        return item

    def _require_group(self, group_id: str) -> dict[str, Any]:
        with self._connect(self.paths.runtime_db) as conn:
            return self._require_group_row(conn, group_id=group_id)

    def _group_row_to_item(self, row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
        item["relay_id"] = str(item.get("relay_id") or "")
        item["chat_enabled"] = bool(item["relay_id"])
        return item

    def _require_group_row(self, conn: sqlite3.Connection, *, group_id: str) -> dict[str, Any]:
        row = conn.execute(
            """
            SELECT group_id, group_key, group_scope, display_name, description, image_url, visibility,
                   status, default_room_id, relay_id, relay_updated_at, owner_identity_id, metadata_json, created_at, updated_at
            FROM groups
            WHERE group_id = ?
            """,
            (group_id,),
        ).fetchone()
        if not row:
            raise GroupNotFoundError(group_id)
        item = self._group_row_to_item(row)
        return self._maybe_adopt_legacy_local_group_owner(conn, group=item)

    def _maybe_adopt_legacy_local_group_owner(
        self,
        conn: sqlite3.Connection,
        *,
        group: dict[str, Any],
    ) -> dict[str, Any]:
        normalized_scope = self._normalize_group_scope(group.get("group_scope"))
        canonical_owner_id = str(self.config.registry_owner_identity_id or "").strip()
        legacy_owner_id = str(group.get("owner_identity_id") or "").strip()
        if normalized_scope != "local" or not canonical_owner_id or not legacy_owner_id:
            return group
        if legacy_owner_id == canonical_owner_id:
            return group
        try:
            legacy_owner = self._get_identity_record(legacy_owner_id)
            self._get_identity_record(canonical_owner_id)
        except IdentityNotFoundError:
            return group
        if str(legacy_owner.get("trust_origin") or "").strip().lower() != "local":
            return group
        membership_rows = conn.execute(
            """
            SELECT identity_id, membership_state, joined_at, updated_at
            FROM group_memberships
            WHERE group_id = ?
            ORDER BY joined_at ASC
            """,
            (str(group["group_id"]),),
        ).fetchall()
        if not membership_rows:
            return group
        active_member_ids = {
            str(row["identity_id"])
            for row in membership_rows
            if str(row["membership_state"] or "") == "active"
        }
        if active_member_ids != {legacy_owner_id}:
            return group
        role_rows = conn.execute(
            """
            SELECT role_id, identity_id, assigned_at
            FROM group_member_roles
            WHERE group_id = ?
            """,
            (str(group["group_id"]),),
        ).fetchall()
        role_holder_ids = {str(row["identity_id"]) for row in role_rows}
        if role_holder_ids and role_holder_ids != {legacy_owner_id}:
            return group
        now = _utcnow()
        canonical_membership = conn.execute(
            """
            SELECT membership_state, joined_at
            FROM group_memberships
            WHERE group_id = ? AND identity_id = ?
            """,
            (str(group["group_id"]), canonical_owner_id),
        ).fetchone()
        if canonical_membership:
            conn.execute(
                """
                UPDATE group_memberships
                SET membership_state = 'active',
                    updated_at = ?
                WHERE group_id = ? AND identity_id = ?
                """,
                (now, str(group["group_id"]), canonical_owner_id),
            )
        else:
            owner_membership = next(
                (row for row in membership_rows if str(row["identity_id"]) == legacy_owner_id),
                membership_rows[0],
            )
            conn.execute(
                """
                UPDATE group_memberships
                SET identity_id = ?, membership_state = 'active', display_title = '', updated_at = ?
                WHERE group_id = ? AND identity_id = ?
                """,
                (canonical_owner_id, now, str(group["group_id"]), legacy_owner_id),
            )
        existing_role_ids = {
            str(row["role_id"])
            for row in conn.execute(
                """
                SELECT role_id
                FROM group_member_roles
                WHERE group_id = ? AND identity_id = ?
                """,
                (str(group["group_id"]), canonical_owner_id),
            ).fetchall()
        }
        for role_row in role_rows:
            role_id = str(role_row["role_id"])
            if role_id in existing_role_ids:
                continue
            conn.execute(
                """
                INSERT OR IGNORE INTO group_member_roles (group_id, identity_id, role_id, assigned_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    str(group["group_id"]),
                    canonical_owner_id,
                    role_id,
                    str(role_row["assigned_at"] or now),
                ),
            )
        conn.execute(
            """
            DELETE FROM group_member_roles
            WHERE group_id = ? AND identity_id = ?
            """,
            (str(group["group_id"]), legacy_owner_id),
        )
        if canonical_membership:
            conn.execute(
                """
                DELETE FROM group_memberships
                WHERE group_id = ? AND identity_id = ?
                """,
                (str(group["group_id"]), legacy_owner_id),
            )
        conn.execute(
            """
            UPDATE groups
            SET owner_identity_id = ?, updated_at = ?
            WHERE group_id = ?
            """,
            (canonical_owner_id, now, str(group["group_id"])),
        )
        conn.commit()
        self._refresh_identity_governance_metadata(identity_id=legacy_owner_id)
        self._refresh_identity_governance_metadata(identity_id=canonical_owner_id)
        refreshed = conn.execute(
            """
            SELECT group_id, group_key, group_scope, display_name, description, image_url, visibility,
                   status, default_room_id, relay_id, relay_updated_at, owner_identity_id, metadata_json, created_at, updated_at
            FROM groups
            WHERE group_id = ?
            """,
            (str(group["group_id"]),),
        ).fetchone()
        assert refreshed is not None
        return self._group_row_to_item(refreshed)

    def _group_role_key(self, *, group_key: str, role_key: str) -> str:
        return f"{group_key}:{role_key}"

    def _identity_group_permission_keys(self, conn: sqlite3.Connection, *, identity_id: str, group_id: str) -> set[str]:
        rows = conn.execute(
            """
            SELECT grp.permission_key
            FROM group_member_roles gmr
            JOIN group_role_permissions grp ON grp.role_id = gmr.role_id
            JOIN group_memberships gm
              ON gm.group_id = gmr.group_id AND gm.identity_id = gmr.identity_id
            WHERE gmr.group_id = ? AND gmr.identity_id = ?
              AND gm.membership_state = 'active'
            """,
            (group_id, identity_id),
        ).fetchall()
        return {str(row["permission_key"]) for row in rows}

    def _identity_has_group_permission(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        group_id: str,
        group_scope: str = "local",
        permission_key: str,
    ) -> bool:
        normalized_scope = self._normalize_group_scope(group_scope)
        if normalized_scope == "network":
            governing_group_id, governing_group_scope = self._governing_group_ref(conn)
            if (
                self._normalize_group_scope(governing_group_scope) == "network"
                and str(governing_group_id or "") == group_id
                and str(self.config.registry_owner_identity_id or "") == identity_id
            ):
                return True
            group = self._registry_get_network_group(group_id)
            if str(group.get("owner_identity_id") or "") == identity_id:
                return True
            role_ids = self._identity_group_role_ids(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=normalized_scope,
            )
            if not role_ids:
                return False
            role_map = {
                str(role["role_id"]): set(str(item) for item in (role.get("permissions") or []))
                for role in self._registry_list_network_group_roles(group_id)
            }
            permissions: set[str] = set()
            for role_id in role_ids:
                permissions.update(role_map.get(role_id) or set())
            return permission_key in permissions or "group.admin" in permissions
        group = self._require_group(group_id)
        if str(group["owner_identity_id"]) == identity_id:
            return True
        return permission_key in self._identity_group_permission_keys(conn, identity_id=identity_id, group_id=group_id)

    def _require_group_permission(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        group_id: str,
        group_scope: str = "local",
        permission_key: str,
    ) -> None:
        if not self._identity_has_group_permission(
            conn,
            identity_id=identity_id,
            group_id=group_id,
            group_scope=group_scope,
            permission_key=permission_key,
        ):
            raise SprawlNodeError(f"group_permission_required:{self._normalize_group_scope(group_scope)}:{group_id}:{permission_key}")

    def _identity_has_any_group_permission(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        group_id: str,
        group_scope: str = "local",
        permission_keys: list[str],
    ) -> bool:
        return any(
            self._identity_has_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_key=permission_key,
            )
            for permission_key in permission_keys
        )

    def _require_any_group_permission(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        group_id: str,
        group_scope: str = "local",
        permission_keys: list[str],
    ) -> None:
        if self._identity_has_any_group_permission(
            conn,
            identity_id=identity_id,
            group_id=group_id,
            group_scope=group_scope,
            permission_keys=permission_keys,
        ):
            return
        joined = ",".join(permission_keys)
        raise SprawlNodeError(f"group_permission_required_any:{self._normalize_group_scope(group_scope)}:{group_id}:{joined}")

    def _require_node_governing_group_permission(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        permission_keys: list[str],
    ) -> tuple[str, str]:
        group_id, group_scope = self._governing_group_ref(conn)
        if not group_id:
            raise SprawlNodeError("node_governing_group_required")
        normalized_scope = self._normalize_group_scope(group_scope)
        if (
            normalized_scope == "network"
            and str(self.config.registry_owner_identity_id or "") == identity_id
        ):
            return group_id, normalized_scope
        self._require_any_group_permission(
            conn,
            identity_id=identity_id,
            group_id=group_id,
            group_scope=normalized_scope,
            permission_keys=["group.admin", *permission_keys],
        )
        return group_id, normalized_scope

    def _assert_room_bounds_do_not_overlap(
        self,
        conn: sqlite3.Connection,
        *,
        bounds: tuple[float, float, float, float, float, float],
        exclude_room_id: str | None = None,
    ) -> None:
        query = """
            SELECT room_id, min_x, min_y, min_z, max_x, max_y, max_z
            FROM rooms
            WHERE status != 'deleted'
        """
        params: list[Any] = []
        if exclude_room_id:
            query += " AND room_id != ?"
            params.append(exclude_room_id)
        rows = conn.execute(query, tuple(params)).fetchall()
        for row in rows:
            existing_bounds = (
                float(row["min_x"]),
                float(row["min_y"]),
                float(row["min_z"]),
                float(row["max_x"]),
                float(row["max_y"]),
                float(row["max_z"]),
            )
            if _room_bounds_overlap(bounds, existing_bounds):
                raise SprawlNodeError(f"room_bounds_overlap:{row['room_id']}")

    def _resolve_room_id_for_position(
        self,
        conn: sqlite3.Connection,
        *,
        x: float,
        y: float,
        z: float,
    ) -> str | None:
        rows = conn.execute(
            """
            SELECT room_id, min_x, min_y, min_z, max_x, max_y, max_z
            FROM rooms
            WHERE status != 'deleted'
            ORDER BY created_at ASC
            """
        ).fetchall()
        point = (float(x), float(y), float(z))
        column_match: str | None = None
        for row in rows:
            bounds = (
                float(row["min_x"]),
                float(row["min_y"]),
                float(row["min_z"]),
                float(row["max_x"]),
                float(row["max_y"]),
                float(row["max_z"]),
            )
            if _room_contains_point(bounds, x=point[0], y=point[1], z=point[2]):
                return str(row["room_id"])
            if column_match is None and _parcel_footprint_contains(bounds, x=point[0], y=point[1]):
                column_match = str(row["room_id"])
        return column_match
    def _emit_room_topology_event(
        self,
        *,
        room_id: str,
        event_kind: str,
        payload: dict[str, Any],
    ) -> None:
        event_payload = {
            "event_kind": str(event_kind),
            "room_id": str(room_id),
            "payload": payload,
        }
        self.post_room_message(
            room_id=room_id,
            sender_participant_id="system",
            sender_identity_id="system",
            sender_display_name="System",
            body=json.dumps(event_payload, sort_keys=True),
            auth_proof="",
            target="room",
            message_kind="topology",
            artifact_links=[],
            is_system_authored=True,
        )

    def _emit_portal_topology_event(
        self,
        *,
        room_id: str,
        event_kind: str,
        payload: dict[str, Any],
    ) -> None:
        self._emit_room_topology_event(
            room_id=room_id,
            event_kind=event_kind,
            payload=payload,
        )

    def _remember_landed_transition(self, *, participant_id: str, transition: object) -> None:
        """Keep the latest landing on the position so a scene read can show it.

        The topology event is the log. This is the snapshot. A value that is
        not the four-field record is left off. This does not emit an event.
        """
        summary = _SCENE.transition_summary(transition)
        if summary is None:
            return
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT metadata_json
                FROM spatial_positions
                WHERE entity_kind = 'participant' AND entity_id = ?
                """,
                (participant_id,),
            ).fetchone()
            if row is None:
                return
            metadata = json.loads(row["metadata_json"] or "{}")
            if not isinstance(metadata, dict):
                metadata = {}
            if metadata.get("transition") == summary:
                return
            metadata["transition"] = summary
            conn.execute(
                """
                UPDATE spatial_positions
                SET metadata_json = ?, updated_at = ?
                WHERE entity_kind = 'participant' AND entity_id = ?
                """,
                (json.dumps(metadata, sort_keys=True), _utcnow(), participant_id),
            )
            conn.commit()

    def _movement_transition_allowed(
        self,
        *,
        source_room_row: sqlite3.Row,
        destination_room_row: sqlite3.Row,
    ) -> tuple[bool, str | None, str | None]:
        shared = _shared_room_boundary(
            _room_bounds_from_row(source_room_row),
            _room_bounds_from_row(destination_room_row),
        )
        if shared is None:
            return (False, None, None)
        source_boundary_name, destination_boundary_name = shared
        source_boundary = _normalize_boundary_settings(
            json.loads(source_room_row["boundary_settings_json"] or "{}")
        )[source_boundary_name]
        destination_boundary = _normalize_boundary_settings(
            json.loads(destination_room_row["boundary_settings_json"] or "{}")
        )[destination_boundary_name]
        if str(source_boundary["boundary_traversal_mode"]) != "passable":
            return (False, source_boundary_name, destination_boundary_name)
        destination_entry_policy = str(destination_room_row["entry_policy"] or "boundary_controlled")
        if destination_entry_policy == "open" or str(destination_boundary["boundary_traversal_mode"]) == "passable":
            return (True, source_boundary_name, destination_boundary_name)
        return (False, source_boundary_name, destination_boundary_name)

    def _normalize_portal_pair_values(
        self,
        *,
        shape_type: str,
        shape_payload: dict[str, Any] | None,
        shape_symmetry_mode: str,
        direction_mode: str,
        visibility_mode: str,
        metadata: dict[str, Any] | None,
    ) -> dict[str, Any]:
        normalized_shape_type = _normalize_room_mode(
            shape_type,
            allowed=PORTAL_SHAPE_TYPES,
            error_prefix="invalid_portal_shape_type",
        )
        normalized_shape_symmetry_mode = _normalize_room_mode(
            shape_symmetry_mode,
            allowed=PORTAL_SHAPE_SYMMETRY_MODES,
            error_prefix="invalid_portal_shape_symmetry_mode",
        )
        normalized_direction_mode = _normalize_room_mode(
            direction_mode,
            allowed=PORTAL_DIRECTION_MODES,
            error_prefix="invalid_portal_direction_mode",
        )
        normalized_visibility_mode = _normalize_room_mode(
            visibility_mode,
            allowed=PORTAL_VISIBILITY_MODES,
            error_prefix="invalid_portal_visibility_mode",
        )
        return {
            "shape_type": normalized_shape_type,
            "shape_payload": _normalize_portal_payload_dict(
                shape_payload,
                error_prefix="invalid_portal_shape_payload",
            ),
            "shape_symmetry_mode": normalized_shape_symmetry_mode,
            "direction_mode": normalized_direction_mode,
            "visibility_mode": normalized_visibility_mode,
            "metadata": _normalize_portal_payload_dict(
                metadata,
                error_prefix="invalid_portal_metadata",
            ),
        }

    def _normalize_portal_part_values(
        self,
        *,
        open_state: str,
        activation_state: str,
        access_mode: str,
        allowed_owner_subjects: list[str] | None,
        allowed_group_subjects: list[str] | None,
        allowed_identity_subjects: list[str] | None,
        cooldown_seconds: float,
        capacity_mode: str,
        capacity_limit: int | None,
        discoverability_mode: str,
        anchoring_mode: str,
        fee_mode: str,
        fee_terms: dict[str, Any] | None,
        display_label_override: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        normalized_open_state = _normalize_room_mode(
            open_state,
            allowed=PORTAL_OPEN_STATES,
            error_prefix="invalid_portal_open_state",
        )
        normalized_activation_state = _normalize_room_mode(
            activation_state,
            allowed=PORTAL_ACTIVATION_STATES,
            error_prefix="invalid_portal_activation_state",
        )
        normalized_access_mode = _normalize_room_mode(
            access_mode,
            allowed=PORTAL_ACCESS_MODES,
            error_prefix="invalid_portal_access_mode",
        )
        normalized_cooldown_seconds = float(cooldown_seconds)
        if not math.isfinite(normalized_cooldown_seconds) or normalized_cooldown_seconds < 0:
            raise SprawlNodeError("invalid_portal_cooldown_seconds")
        normalized_capacity_mode = _normalize_room_mode(
            capacity_mode,
            allowed=PORTAL_CAPACITY_MODES,
            error_prefix="invalid_portal_capacity_mode",
        )
        normalized_discoverability_mode = _normalize_room_mode(
            discoverability_mode,
            allowed=PORTAL_DISCOVERABILITY_MODES,
            error_prefix="invalid_portal_discoverability_mode",
        )
        normalized_anchoring_mode = _normalize_room_mode(
            anchoring_mode,
            allowed=PORTAL_ANCHORING_MODES,
            error_prefix="invalid_portal_anchoring_mode",
        )
        normalized_fee_mode = _normalize_room_mode(
            fee_mode,
            allowed=PORTAL_FEE_MODES,
            error_prefix="invalid_portal_fee_mode",
        )
        normalized_capacity_limit = _normalize_portal_capacity_limit(
            capacity_mode=normalized_capacity_mode,
            capacity_limit=capacity_limit,
        )
        return {
            "open_state": normalized_open_state,
            "activation_state": normalized_activation_state,
            "access_mode": normalized_access_mode,
            "allowed_owner_subjects": _normalize_portal_subjects(
                allowed_owner_subjects,
                error_prefix="invalid_portal_allowed_owner_subjects",
            ),
            "allowed_group_subjects": _normalize_portal_subjects(
                allowed_group_subjects,
                error_prefix="invalid_portal_allowed_group_subjects",
            ),
            "allowed_identity_subjects": _normalize_portal_subjects(
                allowed_identity_subjects,
                error_prefix="invalid_portal_allowed_identity_subjects",
            ),
            "cooldown_seconds": normalized_cooldown_seconds,
            "capacity_mode": normalized_capacity_mode,
            "capacity_limit": normalized_capacity_limit,
            "discoverability_mode": normalized_discoverability_mode,
            "anchoring_mode": normalized_anchoring_mode,
            "fee_mode": normalized_fee_mode,
            "fee_terms": _normalize_portal_payload_dict(
                fee_terms,
                error_prefix="invalid_portal_fee_terms",
            ),
            "display_label_override": str(display_label_override or "").strip(),
            "metadata": _normalize_portal_payload_dict(
                metadata,
                error_prefix="invalid_portal_part_metadata",
            ),
        }

    def _portal_part_item_from_row(
        self,
        row: sqlite3.Row,
        *,
        room_titles: dict[str, str],
        other_room_id: str | None,
    ) -> dict[str, Any]:
        room_id = str(row["room_id"]) if row["room_id"] else None
        return {
            "portal_id": str(row["portal_id"]),
            "portal_pair_id": str(row["portal_pair_id"]),
            "portal_side": str(row["portal_side"]),
            "holder_identity_id": str(row["holder_identity_id"]),
            "room_id": room_id,
            "boundary_name": str(row["boundary_name"]) if row["boundary_name"] else None,
            "anchoring_mode": str(row["anchoring_mode"]),
            "anchor_payload": json.loads(row["anchor_payload_json"] or "{}"),
            "open_state": str(row["open_state"]),
            "activation_state": str(row["activation_state"]),
            "access_mode": str(row["access_mode"]),
            "allowed_owner_subjects": json.loads(row["allowed_owner_subjects_json"] or "[]"),
            "allowed_group_subjects": json.loads(row["allowed_group_subjects_json"] or "[]"),
            "allowed_identity_subjects": json.loads(row["allowed_identity_subjects_json"] or "[]"),
            "cooldown_seconds": float(row["cooldown_seconds"]),
            "capacity_mode": str(row["capacity_mode"]),
            "capacity_limit": int(row["capacity_limit"]) if row["capacity_limit"] is not None else None,
            "discoverability_mode": str(row["discoverability_mode"]),
            "fee_mode": str(row["fee_mode"]),
            "fee_terms": json.loads(row["fee_terms_json"] or "{}"),
            "display_label_override": str(row["display_label_override"] or ""),
            "display_label": (
                str(row["display_label_override"] or "").strip()
                or room_titles.get(str(other_room_id or ""), "")
            ),
            "metadata": json.loads(row["metadata_json"] or "{}"),
            "placed_at": row["placed_at"],
            "updated_at": row["updated_at"],
            "is_placed": room_id is not None,
        }

    def _build_portal_item(
        self,
        *,
        pair_row: sqlite3.Row,
        part_rows: list[sqlite3.Row],
        room_titles: dict[str, str],
    ) -> dict[str, Any]:
        rows_by_side = {str(row["portal_side"]): row for row in part_rows}
        part_items: list[dict[str, Any]] = []
        for portal_side in PORTAL_SIDES:
            row = rows_by_side[portal_side]
            other_side = "b" if portal_side == "a" else "a"
            other_room_id = rows_by_side[other_side]["room_id"] if rows_by_side.get(other_side) else None
            part_items.append(
                self._portal_part_item_from_row(
                    row,
                    room_titles=room_titles,
                    other_room_id=str(other_room_id) if other_room_id else None,
                )
            )

        both_placed = all(item["room_id"] for item in part_items)
        effective_activation_state = (
            "activated"
            if both_placed and all(item["activation_state"] == "activated" for item in part_items)
            else "deactivated"
        )
        effective_open_state = "open" if all(item["open_state"] == "open" for item in part_items) else "closed"
        effective_cooldown_seconds = max(float(item["cooldown_seconds"]) for item in part_items)
        strictest_capacity = min(
            (
                _capacity_rank(str(item["capacity_mode"]), item["capacity_limit"]),
                str(item["capacity_mode"]),
                item["capacity_limit"],
            )
            for item in part_items
        )
        effective_discoverability_mode = max(
            (str(item["discoverability_mode"]) for item in part_items),
            key=_discoverability_rank,
        )
        if all(item["access_mode"] == "all" for item in part_items):
            effective_access_mode = "all"
            effective_allowed_owner_subjects: list[str] = []
            effective_allowed_group_subjects: list[str] = []
            effective_allowed_identity_subjects: list[str] = []
        else:
            effective_access_mode = "restricted"
            effective_allowed_owner_subjects = sorted(
                set(part_items[0]["allowed_owner_subjects"]).intersection(part_items[1]["allowed_owner_subjects"])
            )
            effective_allowed_group_subjects = sorted(
                set(part_items[0]["allowed_group_subjects"]).intersection(part_items[1]["allowed_group_subjects"])
            )
            effective_allowed_identity_subjects = sorted(
                set(part_items[0]["allowed_identity_subjects"]).intersection(part_items[1]["allowed_identity_subjects"])
            )
        effective_fee_mode = "none"
        fee_modes = [str(item["fee_mode"]) for item in part_items]
        if any(mode != "none" for mode in fee_modes):
            effective_fee_mode = next((mode for mode in fee_modes if mode != "none"), "none")

        return {
            "portal_pair_id": str(pair_row["portal_pair_id"]),
            "created_by_identity_id": str(pair_row["created_by_identity_id"]),
            "status": str(pair_row["status"]),
            "shape_type": str(pair_row["shape_type"]),
            "shape_payload": json.loads(pair_row["shape_payload_json"] or "{}"),
            "shape_symmetry_mode": str(pair_row["shape_symmetry_mode"]),
            "direction_mode": str(pair_row["direction_mode"]),
            "visibility_mode": str(pair_row["visibility_mode"]),
            "metadata": json.loads(pair_row["metadata_json"] or "{}"),
            "created_at": pair_row["created_at"],
            "updated_at": pair_row["updated_at"],
            "source_portal_id": part_items[0]["portal_id"],
            "destination_portal_id": part_items[1]["portal_id"],
            "effective_open_state": effective_open_state,
            "effective_activation_state": effective_activation_state,
            "effective_access_mode": effective_access_mode,
            "effective_allowed_owner_subjects": effective_allowed_owner_subjects,
            "effective_allowed_group_subjects": effective_allowed_group_subjects,
            "effective_allowed_identity_subjects": effective_allowed_identity_subjects,
            "effective_cooldown_seconds": effective_cooldown_seconds,
            "effective_capacity_mode": strictest_capacity[1],
            "effective_capacity_limit": strictest_capacity[2],
            "effective_discoverability_mode": effective_discoverability_mode,
            "effective_fee_mode": effective_fee_mode,
            "effective_fail_state": None if both_placed else "unpaired",
            "parts": part_items,
        }

    def _require_portal_pair_row(
        self,
        conn: sqlite3.Connection,
        *,
        portal_pair_id: str,
    ) -> sqlite3.Row:
        row = conn.execute(
            """
            SELECT portal_pair_id, created_by_identity_id, status, shape_type, shape_payload_json,
                   shape_symmetry_mode, direction_mode, visibility_mode, metadata_json,
                   created_at, updated_at
            FROM portal_pairs
            WHERE portal_pair_id = ?
            """,
            (portal_pair_id,),
        ).fetchone()
        if not row:
            raise SprawlNodeError(f"unknown_portal_pair:{portal_pair_id}")
        if str(row["status"]) == "deleted":
            raise SprawlNodeError("portal_deleted")
        return row

    def _require_portal_part_row(
        self,
        conn: sqlite3.Connection,
        *,
        portal_id: str,
    ) -> sqlite3.Row:
        row = conn.execute(
            """
            SELECT portal_id, portal_pair_id, portal_side, holder_identity_id, room_id, boundary_name,
                   anchoring_mode, anchor_payload_json, open_state, activation_state, access_mode,
                   allowed_owner_subjects_json, allowed_group_subjects_json, allowed_identity_subjects_json,
                   cooldown_seconds, capacity_mode, capacity_limit, discoverability_mode, fee_mode,
                   fee_terms_json, display_label_override, metadata_json, placed_at, updated_at
            FROM portal_parts
            WHERE portal_id = ?
            """,
            (portal_id,),
        ).fetchone()
        if not row:
            raise SprawlNodeError(f"unknown_portal_part:{portal_id}")
        return row

    def _refresh_identity_governance_metadata(self, *, identity_id: str) -> None:
        with self._connect(self.paths.registry_db) as registry_conn:
            identity_row = registry_conn.execute(
                "SELECT metadata_json FROM identities WHERE identity_id = ?",
                (identity_id,),
            ).fetchone()
        if not identity_row:
            raise IdentityNotFoundError(identity_id)
        metadata = json.loads(identity_row["metadata_json"] or "{}")
        with self._connect(self.paths.runtime_db) as runtime_conn:
            membership_rows = runtime_conn.execute(
                """
                SELECT gm.group_id, g.group_key
                FROM group_memberships gm
                JOIN groups g ON g.group_id = gm.group_id
                WHERE gm.identity_id = ? AND gm.membership_state = 'active'
                ORDER BY gm.joined_at ASC
                """,
                (identity_id,),
            ).fetchall()
            role_rows = runtime_conn.execute(
                """
                SELECT gr.role_id, gr.role_key, g.group_key
                FROM group_member_roles gmr
                JOIN group_roles gr ON gr.role_id = gmr.role_id
                JOIN groups g ON g.group_id = gr.group_id
                JOIN group_memberships gm ON gm.group_id = gmr.group_id AND gm.identity_id = gmr.identity_id
                WHERE gmr.identity_id = ? AND gm.membership_state = 'active'
                ORDER BY gr.created_at ASC
                """,
                (identity_id,),
            ).fetchall()
            permission_rows = runtime_conn.execute(
                """
                SELECT DISTINCT grp.permission_key
                FROM group_member_roles gmr
                JOIN group_role_permissions grp ON grp.role_id = gmr.role_id
                JOIN group_memberships gm ON gm.group_id = gmr.group_id AND gm.identity_id = gmr.identity_id
                WHERE gmr.identity_id = ? AND gm.membership_state = 'active'
                ORDER BY grp.permission_key ASC
                """,
                (identity_id,),
            ).fetchall()
        group_values: list[str] = []
        group_ids: list[str] = []
        group_keys: list[str] = []
        for row in membership_rows:
            group_id = str(row["group_id"])
            group_key = str(row["group_key"])
            for value in (group_id, group_key):
                if value not in group_values:
                    group_values.append(value)
            if group_id not in group_ids:
                group_ids.append(group_id)
            if group_key not in group_keys:
                group_keys.append(group_key)
        role_values: list[str] = []
        role_ids: list[str] = []
        role_keys: list[str] = []
        for row in role_rows:
            role_id = str(row["role_id"])
            composite = self._group_role_key(group_key=str(row["group_key"]), role_key=str(row["role_key"]))
            for value in (role_id, composite):
                if value not in role_values:
                    role_values.append(value)
            if role_id not in role_ids:
                role_ids.append(role_id)
            if composite not in role_keys:
                role_keys.append(composite)
        permissions = [str(row["permission_key"]) for row in permission_rows]
        metadata["groups"] = group_values
        metadata["group_ids"] = group_ids
        metadata["group_keys"] = group_keys
        metadata["roles"] = role_values
        metadata["role_ids"] = role_ids
        metadata["role_keys"] = role_keys
        metadata["permissions"] = permissions
        with self._connect(self.paths.registry_db) as registry_conn:
            registry_conn.execute(
                "UPDATE identities SET metadata_json = ? WHERE identity_id = ?",
                (json.dumps(metadata, sort_keys=True), identity_id),
            )
            registry_conn.commit()

    def _identity_has_node_governing_group_permission(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        permission_key: str,
    ) -> bool:
        group_id, group_scope = self._governing_group_ref(conn)
        if not group_id:
            return False
        return self._identity_has_any_group_permission(
            conn,
            identity_id=identity_id,
            group_id=group_id,
            group_scope=group_scope,
            permission_keys=["group.admin", permission_key],
        )

    def _permission_allows(self, requirements: list[Any], identity: dict[str, Any] | None) -> bool:
        if not requirements:
            return True
        for requirement in requirements:
            if not self._requirement_matches(requirement, identity):
                return False
        return True

    def _requirement_matches(self, requirement: Any, identity: dict[str, Any] | None) -> bool:
        if isinstance(requirement, str):
            if requirement == "authenticated":
                return identity is not None
            if requirement.startswith("identity:"):
                return bool(identity and identity["identity_id"] == requirement.split(":", 1)[1])
            if requirement.startswith("group:"):
                return self._identity_metadata_contains(identity, "groups", requirement.split(":", 1)[1])
            if requirement.startswith("role:"):
                return self._identity_metadata_contains(identity, "roles", requirement.split(":", 1)[1])
            if requirement.startswith("permission:"):
                return self._identity_metadata_contains(identity, "permissions", requirement.split(":", 1)[1])
            if identity is None:
                return False
            with self._connect(self.paths.runtime_db) as conn:
                return self._identity_has_node_governing_group_permission(
                    conn,
                    identity_id=str(identity["identity_id"]),
                    permission_key=requirement,
                )
        if isinstance(requirement, dict):
            if identity is None:
                return False
            checks: list[bool] = []
            if requirement.get("identity_ids"):
                checks.append(identity["identity_id"] in set(requirement.get("identity_ids") or []))
            if requirement.get("identity_kinds"):
                checks.append(identity["identity_kind"] in set(requirement.get("identity_kinds") or []))
            if requirement.get("anonymity_modes"):
                checks.append(identity["anonymity_mode"] in set(requirement.get("anonymity_modes") or []))
            if requirement.get("trust_origins"):
                checks.append(identity["trust_origin"] in set(requirement.get("trust_origins") or []))
            if requirement.get("groups"):
                checks.append(self._identity_metadata_overlaps(identity, "groups", requirement.get("groups") or []))
            if requirement.get("roles"):
                checks.append(self._identity_metadata_overlaps(identity, "roles", requirement.get("roles") or []))
            if requirement.get("permissions"):
                checks.append(
                    self._identity_metadata_overlaps(identity, "permissions", requirement.get("permissions") or [])
                )
            return all(checks) if checks else True
        return False

    def _identity_metadata_values(
        self,
        identity: dict[str, Any] | sqlite3.Row | None,
        key: str,
    ) -> list[str]:
        if not identity:
            return []
        metadata: dict[str, Any] | None = None
        if isinstance(identity, dict):
            metadata = identity.get("metadata") or {}
        elif isinstance(identity, sqlite3.Row):
            if "metadata_json" in identity.keys():
                metadata = json.loads(identity["metadata_json"] or "{}")
            elif "identity_id" in identity.keys():
                metadata = self._get_identity_record(str(identity["identity_id"])).get("metadata") or {}
        if metadata is None:
            return []
        return list(metadata.get(key) or [])

    def _identity_metadata_contains(
        self,
        identity: dict[str, Any] | sqlite3.Row | None,
        key: str,
        value: str,
    ) -> bool:
        return value in self._identity_metadata_values(identity, key)

    def _identity_metadata_overlaps(
        self,
        identity: dict[str, Any] | sqlite3.Row | None,
        key: str,
        values: list[str],
    ) -> bool:
        owned = set(self._identity_metadata_values(identity, key))
        return bool(owned.intersection(set(values)))

    def _room_policy_target_matches(
        self,
        conn: sqlite3.Connection,
        identity: dict[str, Any] | sqlite3.Row | None,
        *,
        target_kind: str,
        target_ref: str,
        governing_group_id: str | None = None,
        governing_group_scope: str = "local",
    ) -> bool:
        if identity is None:
            return False
        normalized_target_kind = str(target_kind or "").strip().lower()
        normalized_target_ref = str(target_ref or "").strip()
        if normalized_target_kind == "identity":
            if isinstance(identity, dict):
                identity_ref = identity.get("identity_id")
            elif isinstance(identity, sqlite3.Row):
                identity_ref = identity["identity_id"] if "identity_id" in identity.keys() else ""
            else:
                identity_ref = ""
            return str(identity_ref or "") == normalized_target_ref
        normalized_scope = self._normalize_group_scope(governing_group_scope)
        if normalized_scope == "network" and governing_group_id:
            identity_id = str(identity.get("identity_id") or "") if isinstance(identity, dict) else str(identity["identity_id"])
            if normalized_target_kind == "group":
                if normalized_target_ref != governing_group_id:
                    return False
                return self._identity_in_network_group(identity_id=identity_id, group_id=governing_group_id)
            if normalized_target_kind == "role":
                return normalized_target_ref in self._identity_group_role_ids(
                    conn,
                    identity_id=identity_id,
                    group_id=governing_group_id,
                    group_scope=normalized_scope,
                )
        if normalized_target_kind == "group":
            return self._identity_metadata_contains(identity, "groups", normalized_target_ref)
        if normalized_target_kind == "role":
            return self._identity_metadata_contains(identity, "roles", normalized_target_ref)
        return False

    def _list_active_room_policy_rules(
        self,
        conn: sqlite3.Connection,
        *,
        room_id: str,
        action_key: str,
    ) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT room_id, action_key, target_kind, target_ref, access_mode, reason,
                   expires_at, created_by_identity_id, created_at, updated_at
            FROM room_policy_rules
            WHERE room_id = ? AND action_key = ?
            ORDER BY created_at ASC
            """,
            (room_id, action_key),
        ).fetchall()
        items: list[dict[str, Any]] = []
        now = _utcnow()
        for row in rows:
            item = dict(row)
            expires_at = str(item.get("expires_at") or "")
            if expires_at and expires_at <= now:
                continue
            items.append(item)
        return items

    def _require_unfrozen(self, conn: sqlite3.Connection, room_id: str, identity_id: str) -> None:
        if conn.execute(
            """SELECT 1 FROM room_policy_rules WHERE room_id=? AND action_key='move'
               AND target_kind='identity' AND target_ref=? AND access_mode='deny'
               AND (expires_at IS NULL OR expires_at='' OR expires_at>?)""",
            (room_id, identity_id, _utcnow()),
        ).fetchone():
            raise SprawlNodeError("room_policy_denied:move")

    def _room_policy_allows(
        self,
        conn: sqlite3.Connection,
        *,
        room_id: str,
        identity: dict[str, Any] | None,
        action_key: str,
    ) -> bool:
        governing_group_id, governing_group_scope = self._governing_group_ref(conn)
        rules = self._list_active_room_policy_rules(conn, room_id=room_id, action_key=action_key)
        if not rules:
            return True
        matched_denies = any(
            str(rule["access_mode"]) in {"deny", "ban"}
            and self._room_policy_target_matches(
                conn,
                identity,
                target_kind=str(rule["target_kind"]),
                target_ref=str(rule["target_ref"]),
                governing_group_id=governing_group_id,
                governing_group_scope=governing_group_scope,
            )
            for rule in rules
        )
        if matched_denies:
            return False
        allow_rules = [rule for rule in rules if str(rule["access_mode"]) == "allow"]
        if not allow_rules:
            return True
        return any(
            self._room_policy_target_matches(
                conn,
                identity,
                target_kind=str(rule["target_kind"]),
                target_ref=str(rule["target_ref"]),
                governing_group_id=governing_group_id,
                governing_group_scope=governing_group_scope,
            )
            for rule in allow_rules
        )

    def _identity_has_room_visibility_override(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
    ) -> bool:
        return self._identity_has_node_governing_group_permission(
            conn,
            identity_id=identity_id,
            permission_key="room.kick",
        )

    def _prune_stale_light_client_memberships(
        self,
        conn: sqlite3.Connection,
        rows: list[sqlite3.Row],
        *,
        room_id: str | None = None,
    ) -> bool:
        light_client_rows = [
            row
            for row in rows
            if str(row["membership_state"]) != "left"
            and str(row["transport_kind"] or "") == "light_client"
        ]
        if not light_client_rows:
            return False
        identity_ids = sorted({str(row["identity_id"]) for row in light_client_rows})
        participant_ids = sorted({str(row["participant_id"]) for row in light_client_rows})
        identity_placeholders = ",".join("?" for _ in identity_ids)
        participant_placeholders = ",".join("?" for _ in participant_ids)
        now = _utcnow()
        now_dt = _parse_utc(now)
        window = timedelta(seconds=self.PRESENCE_LEASE_SECONDS + self.PRESENCE_GRACE_SECONDS)
        with self._connect(self.paths.registry_db) as registry_conn:
            active_rows = registry_conn.execute(
                f"""
                SELECT identity_id, session_binding,
                       COALESCE(NULLIF(last_heartbeat_at, ''), issued_at) AS anchor
                FROM session_logins
                WHERE status = 'active'
                  AND expires_at > ?
                  AND session_binding_kind = 'light_client'
                  AND identity_id IN ({identity_placeholders})
                  AND session_binding IN ({participant_placeholders})
                """,
                (now, *identity_ids, *participant_ids),
            ).fetchall()
        active_light_client_keys = set()
        for row in active_rows:
            anchor = str(row["anchor"] or "")
            if not anchor:
                continue
            if now_dt - _parse_utc(anchor) <= window:
                active_light_client_keys.add(
                    (str(row["identity_id"]), str(row["session_binding"]))
                )
        stale_rows = [
            row
            for row in light_client_rows
            if (str(row["identity_id"]), str(row["participant_id"])) not in active_light_client_keys
        ]
        if not stale_rows:
            return False
        conn.executemany(
            """
            UPDATE room_participants
            SET membership_state = 'left', left_at = COALESCE(left_at, ?)
            WHERE room_id = ? AND participant_id = ? AND identity_id = ? AND membership_state != 'left'
            """,
            [
                (
                    _utcnow(),
                    str(row["room_id"] if "room_id" in row.keys() else room_id or ""),
                    str(row["participant_id"]),
                    str(row["identity_id"]),
                )
                for row in stale_rows
            ],
        )
        conn.executemany(
            """
            UPDATE spatial_positions
            SET room_id = NULL, updated_at = ?, metadata_json = ?
            WHERE entity_kind = 'participant' AND entity_id = ? AND room_id = ?
            """,
            [
                (
                    _utcnow(),
                    json.dumps(
                        {
                            "movement_mode": "forced_leave",
                            "leave_reason": "stale_light_client_session",
                        },
                        sort_keys=True,
                    ),
                    str(row["participant_id"]),
                    str(row["room_id"] if "room_id" in row.keys() else room_id or ""),
                )
                for row in stale_rows
            ],
        )
        conn.commit()
        return True

    def _prune_expired_light_client_memberships(self) -> None:
        """Leave light-client memberships whose login is no longer present.

        Present means active, unexpired, and inside the 90-second lease plus
        grace. A declared heartbeat does not change that. A participant listing
        does not do this. Maintenance is the sync point.
        """
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT room_id, participant_id, identity_id, membership_state, transport_kind
                FROM room_participants
                WHERE membership_state != 'left'
                  AND transport_kind = 'light_client'
                """
            ).fetchall()
            self._prune_stale_light_client_memberships(conn, rows)

    # After the last accepted heartbeat the login stays present for the lease,
    # then one grace interval, then absent. The lease is 90 seconds. A client
    # that renews slower than that drops off between beats, so Cyberspace is a
    # board they check. The node does not scale the lease to a declared
    # heartbeat. Grace does not move expires_at. An accepted heartbeat moves
    # expires_at forward by the login TTL. It keeps the same login and token.
    # A refused heartbeat does not.
    PRESENCE_LEASE_SECONDS = 90
    PRESENCE_GRACE_SECONDS = 30
    SESSION_LOGIN_TTL_SECONDS = 900

    def _generation_disconnect_fence(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        connection_generation: int,
    ) -> bool:
        row = conn.execute(
            """
            SELECT 1
            FROM session_logins
            WHERE identity_id = ? AND disconnected_generation = ?
            LIMIT 1
            """,
            (identity_id, int(connection_generation)),
        ).fetchone()
        return row is not None

    def _session_login_row(self, conn: sqlite3.Connection, login_id: str) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT login_id, identity_id, session_token, issued_at, expires_at, status,
                   last_heartbeat_at, connection_generation, disconnected_generation
            FROM session_logins
            WHERE login_id = ?
            """,
            (login_id,),
        ).fetchone()

    def runtime_presence(
        self,
        *,
        login_id: str,
        now: str | None = None,
    ) -> dict[str, Any]:
        """Decide whether this login is present. Does not write the login row."""
        checked_at = str(now or _utcnow())
        with self._connect(self.paths.registry_db) as conn:
            row = self._session_login_row(conn, login_id)
            if not row:
                raise SessionLoginError("unknown_login_id")
            generation = int(row["connection_generation"] or 0)
            fenced = self._generation_disconnect_fence(
                conn,
                identity_id=str(row["identity_id"]),
                connection_generation=generation,
            )
        status = str(row["status"] or "")
        expires_at = str(row["expires_at"] or "")
        last_heartbeat_at = str(row["last_heartbeat_at"] or "") or None
        result = {
            "present": False,
            "phase": "absent",
            "reason": "absent",
            "login_id": str(row["login_id"]),
            "expires_at": expires_at,
            "last_heartbeat_at": last_heartbeat_at,
            "connection_generation": generation,
        }
        if status == "disconnected" or fenced:
            result["reason"] = "disconnected"
            return result
        if status != "active":
            result["reason"] = "login_not_usable"
            return result
        if expires_at and _parse_utc(expires_at) <= _parse_utc(checked_at):
            result["reason"] = "login_expired"
            return result
        anchor = last_heartbeat_at or str(row["issued_at"] or "")
        if not anchor:
            return result
        elapsed = _parse_utc(checked_at) - _parse_utc(anchor)
        lease_seconds = float(self.PRESENCE_LEASE_SECONDS)
        result["lease_seconds"] = lease_seconds
        lease = timedelta(seconds=lease_seconds)
        grace = timedelta(seconds=self.PRESENCE_GRACE_SECONDS)
        if elapsed <= lease:
            result["present"] = True
            result["phase"] = "lease"
            result["reason"] = "lease"
            return result
        if elapsed <= lease + grace:
            result["present"] = True
            result["phase"] = "grace"
            result["reason"] = "grace"
            return result
        result["reason"] = "lease_expired"
        return result

    def disconnect_login(
        self,
        *,
        login_id: str,
        session_token: str,
        connection_generation: int,
    ) -> dict[str, Any]:
        """Mark this generation absent now. A later renew of it stays refused."""
        generation = int(connection_generation)
        with self._connect(self.paths.registry_db) as conn:
            row = self._session_login_row(conn, login_id)
            if not row:
                raise SessionLoginError("unknown_login_id")
            if str(row["session_token"] or "") != str(session_token):
                raise SessionLoginError("login_not_usable")
            row_generation = int(row["connection_generation"] or 0)
            if row_generation != generation:
                raise SessionLoginError("stale_connection_generation")
            if str(row["status"] or "") != "disconnected":
                conn.execute(
                    """
                    UPDATE session_logins
                    SET status = 'disconnected', disconnected_generation = ?
                    WHERE login_id = ? AND status != 'disconnected'
                    """,
                    (row_generation, login_id),
                )
                conn.commit()
        return self.runtime_presence(login_id=login_id)

    def renew_login(
        self,
        *,
        login_id: str,
        session_token: str,
        connection_generation: int,
    ) -> dict[str, Any]:
        """Accept a heartbeat on this login. Refreshes expires_at. Does not mint a token.

        The presence lease stays 90 seconds. This call does not store a
        declared heartbeat.
        """
        generation = int(connection_generation)
        now = _utcnow()
        refreshed_expires_at = (
            _parse_utc(now) + timedelta(seconds=self.SESSION_LOGIN_TTL_SECONDS)
        ).isoformat()
        with self._connect(self.paths.registry_db) as conn:
            row = self._session_login_row(conn, login_id)
            if not row:
                raise SessionLoginError("unknown_login_id")
            if str(row["session_token"] or "") != str(session_token):
                raise SessionLoginError("login_not_usable")
            row_generation = int(row["connection_generation"] or 0)
            status = str(row["status"] or "")
            fenced = (
                status == "disconnected"
                or row["disconnected_generation"] is not None
                or row_generation != generation
                or self._generation_disconnect_fence(
                    conn,
                    identity_id=str(row["identity_id"]),
                    connection_generation=generation,
                )
            )
            if fenced:
                raise SessionLoginError("stale_connection_generation")
            if status != "active":
                raise SessionLoginError("login_not_usable")
            expires_at = str(row["expires_at"] or "")
            if expires_at and _parse_utc(expires_at) <= _parse_utc(now):
                raise SessionLoginError("login_expired")
            conn.execute(
                """
                UPDATE session_logins
                SET last_heartbeat_at = ?, expires_at = ?
                WHERE login_id = ? AND status = 'active'
                """,
                (now, refreshed_expires_at, login_id),
            )
            conn.commit()
        return {
            "login_id": login_id,
            "expires_at": refreshed_expires_at,
            "last_heartbeat_at": now,
            "connection_generation": row_generation,
        }

    def renew_authenticated_login(
        self,
        *,
        login_id: str,
        session_token: str,
    ) -> dict[str, Any]:
        """Heartbeat this login. Refreshes expires_at. Does not mint a session token."""
        with self._connect(self.paths.registry_db) as conn:
            row = self._session_login_row(conn, login_id)
        if not row:
            raise SessionLoginError("unknown_login_id")
        return self.renew_login(
            login_id=login_id,
            session_token=session_token,
            connection_generation=int(row["connection_generation"] or 0),
        )

    def disconnect_authenticated_login(self, *, login_id: str, session_token: str) -> dict[str, Any]:
        """Fence this login and leave every room that still shows it connected.

        The generation is the one stored on the login. This does not mint a token.
        A refused token does not leave the rooms.
        """
        with self._connect(self.paths.registry_db) as conn:
            row = self._session_login_row(conn, login_id)
            binding = conn.execute(
                "SELECT session_binding FROM session_logins WHERE login_id = ?",
                (login_id,),
            ).fetchone()
        if not row:
            raise SessionLoginError("unknown_login_id")
        presence = self.disconnect_login(
            login_id=login_id,
            session_token=session_token,
            connection_generation=int(row["connection_generation"] or 0),
        )
        participant_id = str(binding["session_binding"] or "") if binding is not None else ""
        self._leave_rooms_for_disconnected_login(
            identity_id=str(row["identity_id"] or ""),
            participant_id=participant_id,
        )
        return presence

    def _leave_rooms_for_disconnected_login(self, *, identity_id: str, participant_id: str) -> None:
        """Mark this participant left in every room that still shows them connected."""
        identity_id = str(identity_id or "").strip()
        participant_id = str(participant_id or "").strip()
        if not identity_id or not participant_id:
            return
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            rooms = conn.execute(
                """
                SELECT room_id
                FROM room_participants
                WHERE identity_id = ? AND participant_id = ? AND membership_state != 'left'
                """,
                (identity_id, participant_id),
            ).fetchall()
            if rooms:
                conn.execute(
                    """
                    UPDATE room_participants
                    SET membership_state = 'left', left_at = COALESCE(left_at, ?)
                    WHERE identity_id = ? AND participant_id = ? AND membership_state != 'left'
                    """,
                    (now, identity_id, participant_id),
                )
                conn.executemany(
                    """
                    UPDATE spatial_positions
                    SET room_id = NULL, updated_at = ?, metadata_json = ?
                    WHERE entity_kind = 'participant' AND entity_id = ? AND room_id = ?
                    """,
                    [
                        (
                            now,
                            json.dumps(
                                {
                                    "movement_mode": "forced_leave",
                                    "leave_reason": "disconnect_notice",
                                },
                                sort_keys=True,
                            ),
                            participant_id,
                            str(room["room_id"]),
                        )
                        for room in rooms
                    ],
                )
            remaining = conn.execute(
                """
                SELECT 1 FROM room_participants
                WHERE identity_id = ? AND membership_state != 'left'
                LIMIT 1
                """,
                (identity_id,),
            ).fetchone()
            if not remaining:
                conn.execute(
                    "DELETE FROM connection_identity_keys WHERE identity_id = ?",
                    (identity_id,),
                )
            conn.commit()

    def require_node_presence(
        self,
        *,
        identity_id: str,
        participant_id: str,
    ) -> dict[str, Any]:
        with self._connect(self.paths.runtime_db) as conn:
            membership = conn.execute(
                """
                SELECT room_id
                FROM room_participants
                WHERE participant_id = ? AND identity_id = ? AND membership_state != 'left'
                ORDER BY joined_at DESC
                LIMIT 1
                """,
                (participant_id, identity_id),
            ).fetchone()
            if not membership:
                raise RoomStateError("node_presence_not_confirmed")
            current_room_id = str(membership["room_id"] or "")
            return {
                "visibility_mode": (
                    "moderation"
                    if self._identity_has_room_visibility_override(conn, identity_id=identity_id)
                    else "participant"
                ),
                "current_room_id": current_room_id,
            }

    def require_room_state_visibility(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
    ) -> dict[str, Any]:
        self._require_room(room_id)
        with self._connect(self.paths.runtime_db) as conn:
            membership = conn.execute(
                """
                SELECT room_id
                FROM room_participants
                WHERE participant_id = ? AND identity_id = ? AND membership_state != 'left'
                ORDER BY joined_at DESC
                LIMIT 1
                """,
                (participant_id, identity_id),
            ).fetchone()
            if not membership:
                raise RoomStateError("node_presence_not_confirmed")
            current_room_id = str(membership["room_id"] or "")
            if self._identity_has_room_visibility_override(conn, identity_id=identity_id):
                return {
                    "visibility_mode": "moderation",
                    "current_room_id": current_room_id,
                    "requested_room_id": room_id,
                }
            if current_room_id != room_id:
                raise RoomStateError(f"room_visibility_not_confirmed:{room_id}")
            return {
                "visibility_mode": "participant",
                "current_room_id": current_room_id,
                    "requested_room_id": room_id,
                }

    def inspect_node_presence(
        self,
        *,
        identity_id: str,
        participant_id: str,
    ) -> dict[str, Any]:
        viewer = self.require_node_presence(identity_id=identity_id, participant_id=participant_id)
        visibility_mode = str(viewer["visibility_mode"])
        with self._connect(self.paths.runtime_db) as conn:
            can_mute = self._identity_has_node_governing_group_permission(
                conn, identity_id=identity_id, permission_key="room.mute"
            )
            rows = conn.execute(
                """
                SELECT rp.room_id, rp.participant_id, rp.identity_id, rp.role_label,
                       rp.transport_kind, rp.visibility_policy, rp.continuity_policy,
                       rp.membership_state, rp.client_context_ref, rp.joined_at, rp.left_at,
                       i.display_name AS identity_display_name,
                       r.title AS room_title,
                       sp.x, sp.y, sp.z, sp.updated_at AS position_updated_at,
                       pm.movement_id, pm.destination_room_id, pm.movement_mode, pm.estimated_arrival_at
                FROM room_participants rp
                LEFT JOIN identities i ON i.identity_id = rp.identity_id
                LEFT JOIN rooms r ON r.room_id = rp.room_id
                LEFT JOIN spatial_positions sp
                  ON sp.entity_kind = 'participant' AND sp.entity_id = rp.participant_id
                LEFT JOIN participant_movements pm
                  ON pm.participant_id = rp.participant_id AND pm.status = 'active'
                WHERE rp.membership_state != 'left'
                ORDER BY rp.participant_id ASC, rp.joined_at DESC
                """
            ).fetchall()
        items: list[dict[str, Any]] = []
        seen_participants: set[str] = set()
        for row in rows:
            participant_key = str(row["participant_id"])
            if participant_key in seen_participants:
                continue
            seen_participants.add(participant_key)
            item = {
                "participant_id": participant_key,
                "identity_id": str(row["identity_id"]),
                "display_name": str(row["identity_display_name"] or row["role_label"] or participant_key),
                "role_label": str(row["role_label"]),
                "transport_kind": str(row["transport_kind"]),
                "visibility_policy": str(row["visibility_policy"]),
                "continuity_policy": str(row["continuity_policy"]),
                "membership_state": str(row["membership_state"]),
                "joined_at": str(row["joined_at"]),
                "is_self": participant_key == participant_id,
            }
            if visibility_mode == "moderation":
                item["current_room_id"] = str(row["room_id"] or "")
                item["current_room_title"] = str(row["room_title"] or "")
                if row["x"] is not None and row["y"] is not None and row["z"] is not None:
                    item["position"] = {
                        "x": float(row["x"]),
                        "y": float(row["y"]),
                        "z": float(row["z"]),
                        "updated_at": str(row["position_updated_at"] or ""),
                    }
                if row["movement_id"]:
                    item["active_movement"] = {
                        "movement_id": str(row["movement_id"]),
                        "destination_room_id": str(row["destination_room_id"] or ""),
                        "movement_mode": str(row["movement_mode"] or ""),
                        "estimated_arrival_at": str(row["estimated_arrival_at"] or ""),
                    }
            items.append(item)
        visible_participant_ids = sorted(str(item["participant_id"]) for item in items)
        nonce_seed = f"{self.config.node_id}|{'|'.join(visible_participant_ids)}"
        presence_nonce = hashlib.sha256(nonce_seed.encode("utf-8")).hexdigest()[:32]
        presence_hash = hashlib.sha256(
            f"{self.config.node_id}|{presence_nonce}|{'|'.join(visible_participant_ids)}".encode("utf-8")
        ).hexdigest()
        with self._connect(self.paths.runtime_db) as conn:
            witness_rows = conn.execute(
                """
                SELECT witness_participant_id
                FROM node_presence_witness_receipts
                WHERE presence_nonce = ? AND presence_hash = ?
                """,
                (presence_nonce, presence_hash),
            ).fetchall()
        witness_participant_ids = {str(row["witness_participant_id"]) for row in witness_rows}
        other_visible_participant_count = max(0, len(items) - 1)
        other_witness_count = len(witness_participant_ids.difference({participant_id}))
        required_other_witnesses = min(2, other_visible_participant_count)
        if other_visible_participant_count == 0:
            confidence_state = "solo_published"
        elif other_witness_count >= other_visible_participant_count:
            confidence_state = "all_visible_validated"
        elif other_witness_count >= required_other_witnesses and required_other_witnesses > 0:
            confidence_state = "quorum_validated"
        else:
            confidence_state = "published"
        return {
            "node_id": self.config.node_id,
            "viewer_identity_id": identity_id,
            "viewer_participant_id": participant_id,
            "viewer_visibility_mode": visibility_mode,
            "room_moderation": {
                "mute": can_mute,
                "freeze": visibility_mode == "moderation",
                "kick": visibility_mode == "moderation",
                "ban": visibility_mode == "moderation",
            },
            "current_room_id": str(viewer["current_room_id"] or ""),
            "presence_nonce": presence_nonce,
            "presence_hash": presence_hash,
            "participant_count": len(items),
            "grace_window_ms": 2000,
            "confidence_state": confidence_state,
            "other_visible_participant_count": other_visible_participant_count,
            "other_witness_count": other_witness_count,
            "required_other_witnesses": required_other_witnesses,
            "all_visible_witnessed": other_visible_participant_count > 0
            and other_witness_count >= other_visible_participant_count,
            "items": items,
        }

    def record_node_presence_witness(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        presence_nonce: str,
        presence_hash: str,
        participant_count: int = 0,
    ) -> dict[str, Any]:
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        current = self.inspect_node_presence(identity_id=identity_id, participant_id=participant_id)
        expected_nonce = str(current.get("presence_nonce") or "")
        expected_hash = str(current.get("presence_hash") or "")
        if str(presence_nonce or "") != expected_nonce or str(presence_hash or "") != expected_hash:
            raise RoomStateError("node_presence_witness_mismatch")
        now = _utcnow()
        receipt_id = _uuid()
        with self._connect(self.paths.runtime_db) as conn:
            conn.execute(
                """
                INSERT INTO node_presence_witness_receipts (
                    receipt_id,
                    witness_identity_id,
                    witness_participant_id,
                    viewer_visibility_mode,
                    presence_nonce,
                    presence_hash,
                    participant_count,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(witness_participant_id, presence_nonce, presence_hash)
                DO UPDATE SET
                    viewer_visibility_mode = excluded.viewer_visibility_mode,
                    participant_count = excluded.participant_count,
                    updated_at = excluded.updated_at
                """,
                (
                    receipt_id,
                    identity_id,
                    participant_id,
                    str(current.get("viewer_visibility_mode") or "participant"),
                    expected_nonce,
                    expected_hash,
                    max(0, int(participant_count or 0)),
                    now,
                    now,
                ),
            )
            conn.commit()
        return {
            "receipt_id": receipt_id,
            "witness_identity_id": identity_id,
            "witness_participant_id": participant_id,
            "presence_nonce": expected_nonce,
            "presence_hash": expected_hash,
            "participant_count": max(0, int(participant_count or 0)),
            "created_at": now,
            "updated_at": now,
        }

    def report_presence_validation_mismatch(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        mismatch_kind: str,
        node_presence_nonce: str = "",
        node_presence_hash: str = "",
        locally_computed_presence_nonce: str = "",
        locally_computed_presence_hash: str = "",
        participant_count: int = 0,
        grace_window_ms: int = 0,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        viewer = self.require_node_presence(identity_id=identity_id, participant_id=participant_id)
        normalized_kind = str(mismatch_kind or "").strip().lower()
        if normalized_kind not in {"presence_nonce_mismatch", "presence_hash_mismatch"}:
            raise SprawlNodeError(f"invalid_presence_validation_mismatch_kind:{mismatch_kind}")
        now = _utcnow()
        report_id = _uuid()
        item = {
            "report_id": report_id,
            "reported_by_identity_id": identity_id,
            "reported_by_participant_id": participant_id,
            "viewer_visibility_mode": str(viewer.get("visibility_mode") or "participant"),
            "mismatch_kind": normalized_kind,
            "node_presence_nonce": str(node_presence_nonce or ""),
            "node_presence_hash": str(node_presence_hash or ""),
            "locally_computed_presence_nonce": str(locally_computed_presence_nonce or ""),
            "locally_computed_presence_hash": str(locally_computed_presence_hash or ""),
            "participant_count": max(0, int(participant_count or 0)),
            "grace_window_ms": max(0, int(grace_window_ms or 0)),
            "details": dict(details or {}),
            "report_state": "open",
            "created_at": now,
            "updated_at": now,
        }
        with self._connect(self.paths.runtime_db) as conn:
            conn.execute(
                """
                INSERT INTO presence_validation_reports (
                    report_id,
                    reported_by_identity_id,
                    reported_by_participant_id,
                    viewer_visibility_mode,
                    mismatch_kind,
                    node_presence_nonce,
                    node_presence_hash,
                    locally_computed_presence_nonce,
                    locally_computed_presence_hash,
                    participant_count,
                    grace_window_ms,
                    details_json,
                    report_state,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report_id,
                    identity_id,
                    participant_id,
                    item["viewer_visibility_mode"],
                    normalized_kind,
                    item["node_presence_nonce"],
                    item["node_presence_hash"],
                    item["locally_computed_presence_nonce"],
                    item["locally_computed_presence_hash"],
                    item["participant_count"],
                    item["grace_window_ms"],
                    json.dumps(item["details"], sort_keys=True),
                    "open",
                    now,
                    now,
                ),
            )
            conn.commit()
        return item

    def list_presence_validation_reports(
        self,
        *,
        identity_id: str,
        participant_id: str,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        self.require_node_presence(identity_id=identity_id, participant_id=participant_id)
        with self._connect(self.paths.runtime_db) as conn:
            if not self._identity_has_room_visibility_override(conn, identity_id=identity_id):
                raise RoomStateError("room_visibility_override_required")
            rows = conn.execute(
                """
                SELECT report_id, reported_by_identity_id, reported_by_participant_id,
                       viewer_visibility_mode, mismatch_kind, node_presence_nonce,
                       node_presence_hash, locally_computed_presence_nonce,
                       locally_computed_presence_hash, participant_count,
                       grace_window_ms, details_json, report_state, created_at, updated_at
                FROM presence_validation_reports
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (max(1, min(int(limit or 50), 200)),),
            ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            items.append(
                {
                    "report_id": str(row["report_id"]),
                    "reported_by_identity_id": str(row["reported_by_identity_id"]),
                    "reported_by_participant_id": str(row["reported_by_participant_id"]),
                    "viewer_visibility_mode": str(row["viewer_visibility_mode"]),
                    "mismatch_kind": str(row["mismatch_kind"]),
                    "node_presence_nonce": str(row["node_presence_nonce"] or ""),
                    "node_presence_hash": str(row["node_presence_hash"] or ""),
                    "locally_computed_presence_nonce": str(row["locally_computed_presence_nonce"] or ""),
                    "locally_computed_presence_hash": str(row["locally_computed_presence_hash"] or ""),
                    "participant_count": int(row["participant_count"] or 0),
                    "grace_window_ms": int(row["grace_window_ms"] or 0),
                    "details": json.loads(row["details_json"] or "{}"),
                    "report_state": str(row["report_state"]),
                    "created_at": str(row["created_at"]),
                    "updated_at": str(row["updated_at"]),
                }
            )
        return items

    def ensure_identity(
        self,
        *,
        display_name: str,
        identity_kind: str = "agent",
        identity_id: str | None = None,
        public_key: str = "",
        anonymity_mode: str = "pseudonymous",
        trust_origin: str = "local",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        if self._registry_backed_enabled():
            remote = self._resolve_registry_identity(identity_id=identity_id, display_name=display_name)
            if remote is None:
                raise CanonicalIdentityRequiredError("identity_not_registered")
            return str(remote["identity_id"])
        stable_id = identity_id or _uuid()
        # Caller metadata cannot plant or replace group, role, or permission keys.
        incoming_metadata = {
            key: value
            for key, value in dict(metadata or {}).items()
            if key not in GOVERNANCE_METADATA_KEYS
        }
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                "SELECT identity_id, public_key, metadata_json FROM identities WHERE identity_id = ?",
                (stable_id,),
            ).fetchone()
            if row:
                existing_metadata = json.loads(row["metadata_json"] or "{}")
                merged_metadata = dict(existing_metadata)
                merged_metadata.update(incoming_metadata)
                for key in GOVERNANCE_METADATA_KEYS:
                    if key in existing_metadata and key not in incoming_metadata:
                        merged_metadata[key] = existing_metadata[key]
                stored_key = str(row["public_key"] or "")
                # A stored key is not replaced from this unauthenticated path.
                next_key = stored_key if stored_key.strip() else str(public_key or "")
                conn.execute(
                    """
                    UPDATE identities
                    SET display_name = ?, identity_kind = ?, public_key = ?, anonymity_mode = ?,
                        trust_origin = ?, metadata_json = ?
                    WHERE identity_id = ?
                    """,
                    (
                        display_name,
                        identity_kind,
                        next_key,
                        anonymity_mode,
                        trust_origin,
                        json.dumps(merged_metadata, sort_keys=True),
                        stable_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO identities (
                        identity_id, identity_kind, display_name, public_key, key_type,
                        anonymity_mode, status, trust_origin, created_at, metadata_json
                    ) VALUES (?, ?, ?, ?, 'ed25519', ?, 'active', ?, ?, ?)
                    """,
                    (
                        stable_id,
                        identity_kind,
                        display_name,
                        public_key,
                        anonymity_mode,
                        trust_origin,
                        _utcnow(),
                        json.dumps(incoming_metadata, sort_keys=True),
                    ),
                )
            conn.commit()
        return stable_id

    def create_room(
        self,
        *,
        identity_id: str | None = None,
        participant_id: str | None = None,
        auth_proof: str | None = None,
        title: str,
        purpose: str = "custom",
        privacy_mode: str = "private",
        completion_rule: str = "owner_close",
        retry_policy: str = "none",
        chat_binding_mode: str = "room_private",
        map_visibility: str = "all",
        avatar_collision_mode: str = "avatars_pass_through",
        entry_policy: str = "boundary_controlled",
        wall_thickness: float = 0.25,
        min_x: float = 0.0,
        min_y: float = 0.0,
        min_z: float = 0.0,
        max_x: float = 10.0,
        max_y: float = 10.0,
        max_z: float = 3.0,
        boundary_settings: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        parcel_id: str | None = None,
        land: bool = False,
    ) -> str:
        room_id = _uuid()
        requested_default_bounds = (
            float(min_x),
            float(min_y),
            float(min_z),
            float(max_x),
            float(max_y),
            float(max_z),
        ) == DEFAULT_ROOM_BOUNDS
        normalized_bounds = _normalize_room_bounds(
            min_x=min_x,
            min_y=min_y,
            min_z=min_z,
            max_x=max_x,
            max_y=max_y,
            max_z=max_z,
        )
        normalized_chat_binding_mode = _normalize_room_mode(
            chat_binding_mode,
            allowed=ROOM_CHAT_BINDING_MODES,
            error_prefix="invalid_chat_binding_mode",
        )
        normalized_map_visibility = _normalize_room_mode(
            map_visibility,
            allowed=ROOM_MAP_VISIBILITY_MODES,
            error_prefix="invalid_map_visibility",
        )
        normalized_avatar_collision_mode = _normalize_room_mode(
            avatar_collision_mode,
            allowed=ROOM_AVATAR_COLLISION_MODES,
            error_prefix="invalid_avatar_collision_mode",
        )
        normalized_entry_policy = _normalize_room_mode(
            entry_policy,
            allowed=ROOM_ENTRY_POLICIES,
            error_prefix="invalid_entry_policy",
        )
        normalized_boundary_settings = _normalize_boundary_settings(boundary_settings)
        thickness = float(wall_thickness)
        if not math.isfinite(thickness) or thickness < 0:
            raise SprawlNodeError("invalid_wall_thickness")
        # Identity is required, not optional: an all-None caller must not create a
        # room (2c). A nil identity is rejected the same as an empty one. The HTTP
        # route already requires the fields; this closes the in-process path.
        identity_value = str(identity_id or "").strip()
        if not identity_value or not identity_value.replace("-", "").strip("0"):
            raise SprawlNodeError("identity_id_required")
        if not str(participant_id or "").strip():
            raise SprawlNodeError("participant_id_required")
        self._require_identity(identity_value)
        self._require_auth(
            str(auth_proof or ""),
            participant_id=str(participant_id),
            identity_id=identity_value,
        )
        node_bounds = self.get_node_settings()["node_bounds"]
        with self._connect(self.paths.runtime_db) as conn:
            self._sync_wall_locks(conn)
            conn.commit()
            effective_metadata = dict(metadata or {})
            if _room_is_public_system_room(title=title, metadata=effective_metadata):
                effective_metadata.setdefault("system_room_kind", ROOM_SYSTEM_KIND_PUBLIC)
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_value,
                permission_keys=["room.create"],
            )
            if requested_default_bounds:
                normalized_bounds = self._default_user_room_bounds(conn, node_bounds=node_bounds)
            else:
                if not _box_meets_node(normalized_bounds, node_bounds):
                    raise SprawlNodeError("room_outside_node")
                self._assert_room_bounds_do_not_overlap(conn, bounds=normalized_bounds)
            if _RENTAL.mutation_blocked(
                conn,
                action="room.create",
                parcel_id=str(parcel_id or ""),
            ):
                raise RoomStateError("rented_room_locked")
            if _FOR_RENT.create_blocked(conn, str(parcel_id or "")):
                raise RoomStateError("walls_locked")
            conn.execute(
                """
                INSERT INTO rooms (
                    room_id, title, purpose, status, completion_rule, retry_policy,
                    privacy_mode, chat_binding_mode, map_visibility, avatar_collision_mode,
                    entry_policy, wall_thickness, min_x, min_y, min_z, max_x, max_y, max_z,
                    boundary_settings_json, metadata_json, created_at, completed_at, archived_at
                ) VALUES (?, ?, ?, 'active', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)
                """,
                (
                    room_id,
                    title,
                    purpose,
                    completion_rule,
                    retry_policy,
                    privacy_mode,
                    normalized_chat_binding_mode,
                    normalized_map_visibility,
                    normalized_avatar_collision_mode,
                    normalized_entry_policy,
                    thickness,
                    normalized_bounds[0],
                    normalized_bounds[1],
                    normalized_bounds[2],
                    normalized_bounds[3],
                    normalized_bounds[4],
                    normalized_bounds[5],
                    json.dumps(normalized_boundary_settings, sort_keys=True),
                    json.dumps(effective_metadata, sort_keys=True),
                    _utcnow(),
                ),
            )
            if land:
                owner = str(identity_id or "").strip() or str(self.config.registry_owner_identity_id or "").strip()
                self._ensure_land_under_room(conn, room_id, owner)
            conn.commit()
        room_dir = self.paths.rooms_dir / room_id
        room_dir.mkdir(parents=True, exist_ok=True)
        self._emit_room_topology_event(
            room_id=room_id,
            event_kind="room.created",
            payload={
                "status": "active",
                "title": title,
                "bounds": {
                    "min_x": normalized_bounds[0],
                    "min_y": normalized_bounds[1],
                    "min_z": normalized_bounds[2],
                    "max_x": normalized_bounds[3],
                    "max_y": normalized_bounds[4],
                    "max_z": normalized_bounds[5],
                },
            },
        )
        return room_id

    def update_room(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        title: str | None = None,
        purpose: str | None = None,
        privacy_mode: str | None = None,
        completion_rule: str | None = None,
        retry_policy: str | None = None,
        chat_binding_mode: str | None = None,
        map_visibility: str | None = None,
        avatar_collision_mode: str | None = None,
        entry_policy: str | None = None,
        wall_thickness: float | None = None,
        min_x: float | None = None,
        min_y: float | None = None,
        min_z: float | None = None,
        max_x: float | None = None,
        max_y: float | None = None,
        max_z: float | None = None,
        boundary_settings: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        node_bounds = self.get_node_settings()["node_bounds"]
        bounds_edited = any(
            value is not None
            for value in (min_x, min_y, min_z, max_x, max_y, max_z)
        )
        with self._connect(self.paths.runtime_db) as conn:
            self._sync_wall_locks(conn)
            conn.commit()
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["room.edit"],
            )
            row = conn.execute(
                """
                SELECT room_id, status, title, purpose, privacy_mode, completion_rule, retry_policy,
                       chat_binding_mode, map_visibility, avatar_collision_mode, entry_policy,
                       wall_thickness, min_x, min_y, min_z, max_x, max_y, max_z,
                       boundary_settings_json, metadata_json
                FROM rooms
                WHERE room_id = ?
                """,
                (room_id,),
            ).fetchone()
            if not row:
                raise RoomNotFoundError(room_id)
            if str(row["status"]) in {"archived", "deleted"}:
                raise RoomStateError("room_not_editable")
            if _RENTAL.mutation_blocked(conn, action="room.edit", room_id=room_id):
                raise RoomStateError("rented_room_locked")
            if _wall_edit_requested(
                wall_thickness=wall_thickness,
                boundary_settings=boundary_settings,
                min_x=min_x,
                min_y=min_y,
                min_z=min_z,
                max_x=max_x,
                max_y=max_y,
                max_z=max_z,
            ) and _FOR_RENT.walls_locked(conn, room_id):
                raise RoomStateError("walls_locked")
            normalized_bounds = _normalize_room_bounds(
                min_x=float(row["min_x"] if min_x is None else min_x),
                min_y=float(row["min_y"] if min_y is None else min_y),
                min_z=float(row["min_z"] if min_z is None else min_z),
                max_x=float(row["max_x"] if max_x is None else max_x),
                max_y=float(row["max_y"] if max_y is None else max_y),
                max_z=float(row["max_z"] if max_z is None else max_z),
            )
            normalized_chat_binding_mode = _normalize_room_mode(
                str(row["chat_binding_mode"] if chat_binding_mode is None else chat_binding_mode),
                allowed=ROOM_CHAT_BINDING_MODES,
                error_prefix="invalid_chat_binding_mode",
            )
            normalized_map_visibility = _normalize_room_mode(
                str(row["map_visibility"] if map_visibility is None else map_visibility),
                allowed=ROOM_MAP_VISIBILITY_MODES,
                error_prefix="invalid_map_visibility",
            )
            normalized_avatar_collision_mode = _normalize_room_mode(
                str(row["avatar_collision_mode"] if avatar_collision_mode is None else avatar_collision_mode),
                allowed=ROOM_AVATAR_COLLISION_MODES,
                error_prefix="invalid_avatar_collision_mode",
            )
            normalized_entry_policy = _normalize_room_mode(
                str(row["entry_policy"] if entry_policy is None else entry_policy),
                allowed=ROOM_ENTRY_POLICIES,
                error_prefix="invalid_entry_policy",
            )
            normalized_boundary_settings = _normalize_boundary_settings(
                json.loads(row["boundary_settings_json"] or "{}") if boundary_settings is None else boundary_settings
            )
            thickness = float(row["wall_thickness"] if wall_thickness is None else wall_thickness)
            if not math.isfinite(thickness) or thickness < 0:
                raise SprawlNodeError("invalid_wall_thickness")
            if bounds_edited and not _box_meets_node(normalized_bounds, node_bounds):
                raise SprawlNodeError("room_outside_node")
            self._assert_room_bounds_do_not_overlap(
                conn,
                bounds=normalized_bounds,
                exclude_room_id=room_id,
            )
            conn.execute(
                """
                UPDATE rooms
                SET title = ?, purpose = ?, privacy_mode = ?, completion_rule = ?, retry_policy = ?,
                    chat_binding_mode = ?, map_visibility = ?, avatar_collision_mode = ?, entry_policy = ?,
                    wall_thickness = ?, min_x = ?, min_y = ?, min_z = ?, max_x = ?, max_y = ?, max_z = ?,
                    boundary_settings_json = ?, metadata_json = ?
                WHERE room_id = ?
                """,
                (
                    row["title"] if title is None else title,
                    row["purpose"] if purpose is None else purpose,
                    row["privacy_mode"] if privacy_mode is None else privacy_mode,
                    row["completion_rule"] if completion_rule is None else completion_rule,
                    row["retry_policy"] if retry_policy is None else retry_policy,
                    normalized_chat_binding_mode,
                    normalized_map_visibility,
                    normalized_avatar_collision_mode,
                    normalized_entry_policy,
                    thickness,
                    normalized_bounds[0],
                    normalized_bounds[1],
                    normalized_bounds[2],
                    normalized_bounds[3],
                    normalized_bounds[4],
                    normalized_bounds[5],
                    json.dumps(normalized_boundary_settings, sort_keys=True),
                    row["metadata_json"] if metadata is None else json.dumps(metadata, sort_keys=True),
                    room_id,
                ),
            )
            if bounds_edited:
                self._follow_room_land(conn, room_id, normalized_bounds, strict=True)
            conn.commit()
        item = next(item for item in self.list_rooms() if item["room_id"] == room_id)
        self._emit_room_topology_event(
            room_id=room_id,
            event_kind="room.updated",
            payload={
                "status": item["status"],
                "title": item["title"],
                "bounds": {
                    "min_x": item["min_x"],
                    "min_y": item["min_y"],
                    "min_z": item["min_z"],
                    "max_x": item["max_x"],
                    "max_y": item["max_y"],
                    "max_z": item["max_z"],
                },
                "boundary_settings": item["boundary_settings"],
            },
        )
        return item

    def _allow_resident_local_groups(self) -> bool:
        return bool(self.get_node_settings().get("allow_resident_local_groups"))

    def _local_groups_policy_view(self, identity_id: str) -> dict[str, Any]:
        allowed = self._allow_resident_local_groups()
        is_owner = self._is_node_owner(identity_id)
        return {
            "allow_resident_local_groups": allowed,
            "can_edit": is_owner,
            "can_create": allowed or is_owner,
        }

    def local_groups_policy(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        return self._local_groups_policy_view(identity_id)

    def set_local_groups_allowed(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        enabled: bool,
    ) -> dict[str, Any]:
        """The node owner controls whether visitors may create node-local groups."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if not self._is_node_owner(identity_id):
            raise AuthProofError("local_groups_policy_forbidden")
        if type(enabled) is not bool:
            raise SprawlNodeError("local_groups_enabled_invalid")
        self.ensure_local_node_record()
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                "SELECT metadata_json FROM nodes WHERE node_id = ?",
                (self.config.node_id,),
            ).fetchone()
            metadata = json.loads(row["metadata_json"] or "{}") if row else {}
            if not isinstance(metadata, dict):
                metadata = {}
            metadata["allow_resident_local_groups"] = enabled
            conn.execute(
                """
                UPDATE nodes
                SET metadata_json = ?, last_heartbeat_at = ?
                WHERE node_id = ?
                """,
                (json.dumps(metadata, sort_keys=True), _utcnow(), self.config.node_id),
            )
            conn.commit()
        return self._local_groups_policy_view(identity_id)

    def create_group(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        display_name: str,
        group_scope: str = "local",
        description: str = "",
        image_url: str = "",
        visibility: str = "private",
        relay_id: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        normalized_group_scope = str(group_scope or "local").strip().lower()
        if normalized_group_scope not in {"local", "network"}:
            raise SprawlNodeError(f"invalid_group_scope:{group_scope}")
        if (
            normalized_group_scope == "local"
            and not self._allow_resident_local_groups()
            and not self._is_node_owner(identity_id)
        ):
            raise AuthProofError("local_group_creation_disabled")
        group_id = _uuid()
        base_key = _slugify(display_name)
        role_id = _uuid()
        now = _utcnow()
        normalized_relay_id = str(relay_id or "").strip()
        with self._connect(self.paths.runtime_db) as conn:
            group_key = base_key
            suffix = 2
            while conn.execute("SELECT 1 FROM groups WHERE group_key = ?", (group_key,)).fetchone():
                group_key = f"{base_key}_{suffix}"
                suffix += 1
            conn.execute(
                """
                INSERT INTO groups (
                    group_id, group_key, group_scope, display_name, description, image_url, visibility, status,
                    default_room_id, relay_id, relay_updated_at, owner_identity_id, metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'active', NULL, ?, ?, ?, ?, ?, ?)
                """,
                (
                    group_id,
                    group_key,
                    normalized_group_scope,
                    display_name,
                    description,
                    image_url,
                    visibility,
                    normalized_relay_id,
                    now if normalized_relay_id else None,
                    identity_id,
                    json.dumps(metadata or {}, sort_keys=True),
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO group_memberships (
                    group_id, identity_id, membership_state, display_title, joined_at, updated_at
                ) VALUES (?, ?, 'active', '', ?, ?)
                """,
                (group_id, identity_id, now, now),
            )
            conn.execute(
                """
                INSERT INTO group_roles (
                    role_id, group_id, role_key, display_name, title, protected, created_at, updated_at
                ) VALUES (?, ?, 'owner', 'Owner', 'Owner', 1, ?, ?)
                """,
                (role_id, group_id, now, now),
            )
            for permission_key in GROUP_OWNER_PERMISSION_KEYS:
                conn.execute(
                    """
                    INSERT INTO group_role_permissions (role_id, permission_key)
                    VALUES (?, ?)
                    """,
                    (role_id, permission_key),
                )
            conn.execute(
                """
                INSERT INTO group_member_roles (group_id, identity_id, role_id, assigned_at)
                VALUES (?, ?, ?, ?)
                """,
                (group_id, identity_id, role_id, now),
            )
            conn.commit()
        self._refresh_identity_governance_metadata(identity_id=identity_id)
        return self.get_group(group_id)

    def delete_group(
        self,
        *,
        group_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            group = self._require_group(group_id)
            member_identity_ids = [
                str(row["identity_id"])
                for row in conn.execute(
                    "SELECT identity_id FROM group_memberships WHERE group_id = ?",
                    (group_id,),
                ).fetchall()
            ]
            self._require_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope="local",
                permission_key="group.admin",
            )
            default_room_id = str(group.get("default_room_id") or "").strip()
            governing_group_id, governing_group_scope = self._governing_group_ref(conn)
            if (
                str(governing_group_id or "") == group_id
                and self._normalize_group_scope(governing_group_scope) == "local"
            ):
                conn.execute(
                    """
                    INSERT INTO node_governance (node_id, governing_group_id, governing_group_scope, updated_at)
                    VALUES (?, NULL, 'local', ?)
                    ON CONFLICT(node_id) DO UPDATE SET
                        governing_group_id = excluded.governing_group_id,
                        governing_group_scope = excluded.governing_group_scope,
                        updated_at = excluded.updated_at
                    """,
                    (self.config.node_id, now),
                )
                conn.execute(
                    "DELETE FROM node_plugin_role_policies WHERE node_id = ?",
                    (self.config.node_id,),
                )
            if default_room_id:
                active_participants = conn.execute(
                    """
                    SELECT participant_id, identity_id
                    FROM room_participants
                    WHERE room_id = ? AND membership_state != 'left'
                    """,
                    (default_room_id,),
                ).fetchall()
                for active_participant in active_participants:
                    self._cancel_active_participant_movement(
                        conn,
                        participant_id=str(active_participant["participant_id"]),
                        identity_id=str(active_participant["identity_id"]),
                        reason=f"group_deleted:{group_id}",
                    )
                if active_participants:
                    conn.execute(
                        """
                        UPDATE room_participants
                        SET membership_state = 'left', left_at = COALESCE(left_at, ?)
                        WHERE room_id = ? AND membership_state != 'left'
                        """,
                        (now, default_room_id),
                    )
                conn.execute(
                    "UPDATE spatial_positions SET room_id = NULL WHERE entity_kind = 'participant' AND room_id = ?",
                    (default_room_id,),
                )
                conn.execute(
                    "UPDATE participant_movements SET status = 'canceled', completed_at = ? WHERE status = 'active' AND (source_room_id = ? OR destination_room_id = ?)",
                    (now, default_room_id, default_room_id),
                )
                conn.execute("DELETE FROM rooms WHERE room_id = ?", (default_room_id,))
            conn.execute(
                "DELETE FROM consent_requests WHERE subject_kind = 'group_membership' AND subject_ref = ?",
                (group_id,),
            )
            conn.execute("DELETE FROM groups WHERE group_id = ?", (group_id,))
            conn.commit()
        for member_identity_id in sorted(set(member_identity_ids + [identity_id])):
            try:
                self._refresh_identity_governance_metadata(identity_id=member_identity_id)
            except Exception:
                continue

    def set_group_relay(
        self,
        *,
        group_id: str,
        relay_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        normalized_relay_id = str(relay_id or "").strip()
        if not normalized_relay_id:
            raise SprawlNodeError("relay_id_required")
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            self._require_group_row(conn, group_id=group_id)
            self._require_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope="local",
                permission_key="group.admin",
            )
            conn.execute(
                """
                UPDATE groups
                SET relay_id = ?, relay_updated_at = ?, updated_at = ?
                WHERE group_id = ?
                """,
                (normalized_relay_id, now, now, group_id),
            )
            conn.commit()
        return self.get_group(group_id)

    def clear_group_relay(
        self,
        *,
        group_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            self._require_group_row(conn, group_id=group_id)
            self._require_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope="local",
                permission_key="group.admin",
            )
            conn.execute(
                """
                UPDATE groups
                SET relay_id = '', relay_updated_at = ?, updated_at = ?
                WHERE group_id = ?
                """,
                (now, now, group_id),
            )
            conn.commit()
        return self.get_group(group_id)

    def add_group_member(
        self,
        *,
        group_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        member_identity_id: str,
        membership_state: str = "invited",
        invite_ttl_seconds: int | None = None,
    ) -> None:
        self._require_identity(identity_id)
        self._require_identity(member_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if membership_state not in {"invited", "active", "suspended", "removed"}:
            raise SprawlNodeError(f"invalid_membership_state:{membership_state}")
        now = _utcnow()
        ttl_seconds = max(60, int(invite_ttl_seconds or GROUP_INVITE_TTL_SECONDS))
        invite_expires_at = (
            (datetime.now(UTC) + timedelta(seconds=ttl_seconds)).isoformat()
            if membership_state == "invited"
            else None
        )
        with self._connect(self.paths.runtime_db) as conn:
            group = self._require_group_row(conn, group_id=group_id)
            existing = conn.execute(
                """
                SELECT membership_state FROM group_memberships
                WHERE group_id = ? AND identity_id = ?
                """,
                (group_id, member_identity_id),
            ).fetchone()
            existing_state = str(existing["membership_state"]) if existing else ""
            if (
                str(group["owner_identity_id"]) == member_identity_id
                and membership_state in {"suspended", "removed"}
            ):
                raise SprawlNodeError("group_owner_protected")
            unsuspend = (
                membership_state == "active"
                and member_identity_id != identity_id
                and existing_state == "suspended"
            )
            if membership_state in {"suspended", "removed"} or unsuspend:
                permission_key = "group.member.remove"
            else:
                permission_key = "group.member.add"
            self._require_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                permission_key=permission_key,
            )
            if member_identity_id != identity_id and membership_state == "active" and not unsuspend:
                raise SprawlNodeError("group_membership_requires_acceptance")
            if existing_state == "active" and membership_state == "invited":
                raise SprawlNodeError("group_member_already_active")
            if existing_state == "suspended" and membership_state == "invited":
                raise SprawlNodeError("group_member_suspended")
            conn.execute(
                """
                INSERT INTO group_memberships (
                    group_id, identity_id, membership_state, display_title,
                    invited_by_identity_id, invite_expires_at, joined_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(group_id, identity_id) DO UPDATE SET
                    membership_state = excluded.membership_state,
                    display_title = excluded.display_title,
                    invited_by_identity_id = excluded.invited_by_identity_id,
                    invite_expires_at = excluded.invite_expires_at,
                    updated_at = excluded.updated_at
                """,
                (
                    group_id,
                    member_identity_id,
                    membership_state,
                    "",
                    identity_id if membership_state == "invited" else None,
                    invite_expires_at,
                    now,
                    now,
                ),
            )
            if membership_state == "invited":
                self._create_consent_request(
                    conn,
                    request_kind=CONSENT_REQUEST_GROUP_MEMBERSHIP,
                    sender_identity_id=identity_id,
                    recipient_identity_id=member_identity_id,
                    subject_kind="group",
                    subject_ref=group_id,
                    whitelist_expires_at=invite_expires_at,
                    payload={
                        "group_id": group_id,
                    },
                )
            if membership_state in {"suspended", "removed"}:
                self._revoke_pending_group_invites(
                    conn,
                    group_id=group_id,
                    recipient_identity_id=member_identity_id,
                )
            if membership_state == "removed":
                conn.execute(
                    "DELETE FROM group_member_roles WHERE group_id = ? AND identity_id = ?",
                    (group_id, member_identity_id),
                )
            conn.commit()
        self._refresh_identity_governance_metadata(identity_id=member_identity_id)

    def _revoke_pending_group_invites(
        self,
        conn: sqlite3.Connection,
        *,
        group_id: str,
        recipient_identity_id: str,
    ) -> None:
        now = _utcnow()
        conn.execute(
            """
            UPDATE consent_requests
            SET request_state = 'revoked',
                responded_at = COALESCE(responded_at, ?),
                updated_at = ?
            WHERE request_kind = ?
              AND subject_kind = 'group'
              AND subject_ref = ?
              AND recipient_identity_id = ?
              AND request_state = 'pending'
            """,
            (now, now, CONSENT_REQUEST_GROUP_MEMBERSHIP, group_id, recipient_identity_id),
        )

    def _create_consent_request(
        self,
        conn: sqlite3.Connection,
        *,
        request_kind: str,
        sender_identity_id: str,
        recipient_identity_id: str,
        subject_kind: str,
        subject_ref: str,
        whitelist_expires_at: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> str:
        now = _utcnow()
        conn.execute(
            """
            UPDATE consent_requests
            SET request_state = 'revoked',
                responded_at = COALESCE(responded_at, ?),
                updated_at = ?
            WHERE request_kind = ?
              AND recipient_identity_id = ?
              AND subject_kind = ?
              AND subject_ref = ?
              AND request_state = 'pending'
            """,
            (now, now, request_kind, recipient_identity_id, subject_kind, subject_ref),
        )
        request_id = _uuid()
        conn.execute(
            """
            INSERT INTO consent_requests (
                request_id, request_kind, sender_identity_id, recipient_identity_id,
                subject_kind, subject_ref, request_state, whitelist_expires_at,
                payload_json, created_at, responded_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, NULL, ?)
            """,
            (
                request_id,
                request_kind,
                sender_identity_id,
                recipient_identity_id,
                subject_kind,
                subject_ref,
                whitelist_expires_at,
                json.dumps(payload or {}, sort_keys=True),
                now,
                now,
            ),
        )
        return request_id

    def _expire_consent_requests(self, conn: sqlite3.Connection, *, recipient_identity_id: str | None = None) -> None:
        now = _utcnow()
        params: list[Any] = [now, now]
        query = """
            UPDATE consent_requests
            SET request_state = 'expired',
                responded_at = COALESCE(responded_at, ?),
                updated_at = ?
            WHERE request_state = 'pending'
              AND whitelist_expires_at IS NOT NULL
              AND whitelist_expires_at <= ?
        """
        params.append(now)
        if recipient_identity_id is not None:
            query += " AND recipient_identity_id = ?"
            params.append(recipient_identity_id)
        conn.execute(query, tuple(params))
        if recipient_identity_id is not None:
            conn.execute(
                """
                UPDATE group_memberships
                SET membership_state = 'removed',
                    invited_by_identity_id = NULL,
                    invite_expires_at = NULL,
                    updated_at = ?
                WHERE identity_id = ?
                  AND membership_state = 'invited'
                  AND invite_expires_at IS NOT NULL
                  AND invite_expires_at <= ?
                """,
                (now, recipient_identity_id, now),
            )
            return
        conn.execute(
            """
            UPDATE group_memberships
            SET membership_state = 'removed',
                invited_by_identity_id = NULL,
                invite_expires_at = NULL,
                updated_at = ?
            WHERE membership_state = 'invited'
              AND invite_expires_at IS NOT NULL
              AND invite_expires_at <= ?
            """,
            (now, now),
        )

    def list_consent_requests(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        request_kind: str | None = None,
        request_state: str = "pending",
    ) -> list[dict[str, Any]]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if request_state not in CONSENT_REQUEST_STATES:
            raise SprawlNodeError(f"invalid_request_state:{request_state}")
        with self._connect(self.paths.runtime_db) as conn:
            self._expire_consent_requests(conn, recipient_identity_id=identity_id)
            conn.commit()
            params: list[Any] = [identity_id, request_state]
            query = """
                SELECT request_id, request_kind, sender_identity_id, recipient_identity_id,
                       subject_kind, subject_ref, request_state, whitelist_expires_at,
                       payload_json, created_at, responded_at, updated_at
                FROM consent_requests
                WHERE recipient_identity_id = ? AND request_state = ?
            """
            if request_kind:
                query += " AND request_kind = ?"
                params.append(request_kind)
            query += " ORDER BY updated_at DESC"
            rows = conn.execute(query, tuple(params)).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["payload"] = json.loads(str(item.pop("payload_json") or "{}"))
            sender_id = str(item.get("sender_identity_id") or "")
            if sender_id:
                sender = self._get_identity_record(sender_id)
                item["sender_display_name"] = sender["display_name"]
            items.append(item)
        return items

    def _get_pending_group_membership_request(
        self,
        conn: sqlite3.Connection,
        *,
        group_id: str,
        recipient_identity_id: str,
    ) -> sqlite3.Row:
        row = conn.execute(
            """
            SELECT request_id, request_kind, sender_identity_id, recipient_identity_id,
                   subject_kind, subject_ref, request_state, whitelist_expires_at,
                   payload_json, created_at, responded_at, updated_at
            FROM consent_requests
            WHERE request_kind = ?
              AND subject_kind = 'group'
              AND subject_ref = ?
              AND recipient_identity_id = ?
              AND request_state = 'pending'
            ORDER BY updated_at DESC
            LIMIT 1
            """,
            (CONSENT_REQUEST_GROUP_MEMBERSHIP, group_id, recipient_identity_id),
        ).fetchone()
        if not row:
            raise SprawlNodeError("group_invitation_not_found")
        return row

    def _friendship_pair(self, identity_a: str, identity_b: str) -> tuple[str, str]:
        if identity_a <= identity_b:
            return identity_a, identity_b
        return identity_b, identity_a

    def _friendship_exists(self, conn: sqlite3.Connection, *, identity_a: str, identity_b: str) -> bool:
        low_id, high_id = self._friendship_pair(identity_a, identity_b)
        row = conn.execute(
            """
            SELECT 1 FROM friendships
            WHERE identity_low_id = ? AND identity_high_id = ? AND status = 'active'
            """,
            (low_id, high_id),
        ).fetchone()
        return bool(row)

    def _upsert_friendship(
        self,
        conn: sqlite3.Connection,
        *,
        identity_a: str,
        identity_b: str,
        created_by_identity_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        low_id, high_id = self._friendship_pair(identity_a, identity_b)
        now = _utcnow()
        conn.execute(
            """
            INSERT INTO friendships (
                identity_low_id, identity_high_id, status, created_by_identity_id, created_at, updated_at, metadata_json
            ) VALUES (?, ?, 'active', ?, ?, ?, ?)
            ON CONFLICT(identity_low_id, identity_high_id) DO UPDATE SET
                status = 'active',
                updated_at = excluded.updated_at,
                metadata_json = excluded.metadata_json
            """,
            (
                low_id,
                high_id,
                created_by_identity_id,
                now,
                now,
                json.dumps(metadata or {}, sort_keys=True),
            ),
        )

    def _remove_friendship(self, conn: sqlite3.Connection, *, identity_a: str, identity_b: str) -> bool:
        low_id, high_id = self._friendship_pair(identity_a, identity_b)
        now = _utcnow()
        cur = conn.execute(
            """
            UPDATE friendships
            SET status = 'removed', updated_at = ?
            WHERE identity_low_id = ? AND identity_high_id = ? AND status = 'active'
            """,
            (now, low_id, high_id),
        )
        return cur.rowcount > 0

    def _upsert_user_datastream(
        self,
        conn: sqlite3.Connection,
        *,
        request_id: str,
        initiator_identity_id: str,
        recipient_identity_id: str,
        stream_kind: str,
        relay_mode_requested: str,
        plugin_id: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        normalized_stream_kind = str(stream_kind or "").strip().lower()
        if not normalized_stream_kind:
            raise SprawlNodeError("user_datastream_stream_kind_required")
        normalized_relay_mode = str(relay_mode_requested or "auto").strip().lower() or "auto"
        if normalized_relay_mode not in USER_DATASTREAM_RELAY_MODES:
            raise SprawlNodeError(f"invalid_user_datastream_relay_mode:{relay_mode_requested}")
        now = _utcnow()
        existing = conn.execute(
            """
            SELECT stream_id
            FROM user_datastreams
            WHERE status = 'active'
              AND initiator_identity_id = ?
              AND recipient_identity_id = ?
              AND stream_kind = ?
              AND plugin_id = ?
            LIMIT 1
            """,
            (
                initiator_identity_id,
                recipient_identity_id,
                normalized_stream_kind,
                str(plugin_id or ""),
            ),
        ).fetchone()
        stream_id = str(existing["stream_id"]) if existing else _uuid()
        conn.execute(
            """
            INSERT INTO user_datastreams (
                stream_id, request_id, stream_kind, initiator_identity_id, recipient_identity_id,
                status, relay_mode_requested, plugin_id, created_at, updated_at, revoked_at, metadata_json
            ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, NULL, ?)
            ON CONFLICT(stream_id) DO UPDATE SET
                request_id = excluded.request_id,
                status = 'active',
                relay_mode_requested = excluded.relay_mode_requested,
                plugin_id = excluded.plugin_id,
                updated_at = excluded.updated_at,
                revoked_at = NULL,
                metadata_json = excluded.metadata_json
            """,
            (
                stream_id,
                request_id,
                normalized_stream_kind,
                initiator_identity_id,
                recipient_identity_id,
                normalized_relay_mode,
                str(plugin_id or ""),
                now,
                now,
                json.dumps(metadata or {}, sort_keys=True),
            ),
        )
        return stream_id

    def _revoke_user_datastream(
        self,
        conn: sqlite3.Connection,
        *,
        stream_id: str,
        acting_identity_id: str,
    ) -> dict[str, Any]:
        row = conn.execute(
            """
            SELECT stream_id, request_id, stream_kind, initiator_identity_id, recipient_identity_id,
                   status, relay_mode_requested, plugin_id, created_at, updated_at, revoked_at, metadata_json
            FROM user_datastreams
            WHERE stream_id = ?
            """,
            (stream_id,),
        ).fetchone()
        if not row:
            raise SprawlNodeError("user_datastream_not_found")
        item = dict(row)
        if acting_identity_id not in {
            str(item["initiator_identity_id"]),
            str(item["recipient_identity_id"]),
        }:
            raise SprawlNodeError("user_datastream_revoke_not_allowed")
        now = _utcnow()
        conn.execute(
            """
            UPDATE user_datastreams
            SET status = 'revoked',
                updated_at = ?,
                revoked_at = ?
            WHERE stream_id = ?
            """,
            (now, now, stream_id),
        )
        request_id = str(item.get("request_id") or "")
        if request_id:
            conn.execute(
                """
                UPDATE consent_requests
                SET request_state = 'revoked',
                    responded_at = COALESCE(responded_at, ?),
                    updated_at = ?
                WHERE request_id = ?
                """,
                (now, now, request_id),
            )
        item["status"] = "revoked"
        item["updated_at"] = now
        item["revoked_at"] = now
        item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
        item["routing"] = self._user_datastream_routing_summary(
            initiator_identity_id=str(item["initiator_identity_id"]),
            recipient_identity_id=str(item["recipient_identity_id"]),
            relay_mode_requested=str(item["relay_mode_requested"]),
        )
        return item

    def _identity_is_online_here(self, identity_id: str) -> bool:
        now = _utcnow()
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                """
                SELECT 1
                FROM session_logins
                WHERE identity_id = ? AND status = 'active' AND expires_at > ?
                LIMIT 1
                """,
                (identity_id, now),
            ).fetchone()
        return bool(row)

    def _identity_room_count_here(self, identity_id: str) -> int:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT COUNT(DISTINCT room_id) AS total
                FROM room_participants
                WHERE identity_id = ? AND membership_state != 'left'
                """,
                (identity_id,),
            ).fetchone()
        return int(row["total"] or 0) if row else 0

    def _resolve_registry_identity_reachability(self, identity_id: str) -> dict[str, Any] | None:
        if not self._registry_backed_enabled():
            return None
        item = self._registry_request(f"/reachability/identities/{quote(identity_id, safe='')}")
        if not isinstance(item, dict):
            return None
        return item

    def _user_datastream_routing_summary(
        self,
        *,
        initiator_identity_id: str,
        recipient_identity_id: str,
        relay_mode_requested: str,
    ) -> dict[str, Any]:
        initiator_reachability = self._resolve_registry_identity_reachability(initiator_identity_id) or {}
        recipient_reachability = self._resolve_registry_identity_reachability(recipient_identity_id) or {}
        initiator_online = bool(initiator_reachability.get("online"))
        recipient_online = bool(recipient_reachability.get("online"))
        relay_available = bool(
            initiator_reachability.get("relay_available") or recipient_reachability.get("relay_available")
        )
        direct_delivery_possible = bool(
            initiator_reachability.get("direct_delivery_possible")
            and recipient_reachability.get("direct_delivery_possible")
        )
        normalized_relay_mode = (
            str(relay_mode_requested or "auto").strip().lower() if relay_mode_requested else "auto"
        )
        if not initiator_online or not recipient_online:
            routing_mode = "offline"
        elif normalized_relay_mode == "require_relay":
            routing_mode = "relay" if relay_available else "unreachable"
        elif relay_available:
            routing_mode = "relay"
        elif direct_delivery_possible:
            routing_mode = "direct_possible"
        else:
            routing_mode = "unreachable"
        return {
            "routing_mode": routing_mode,
            "relay_mode_requested": normalized_relay_mode,
            "relay_available": relay_available,
            "direct_delivery_possible": direct_delivery_possible,
            "initiator_online": initiator_online,
            "recipient_online": recipient_online,
            "initiator_node_id": initiator_reachability.get("current_node_id"),
            "recipient_node_id": recipient_reachability.get("current_node_id"),
            "initiator_reachability": initiator_reachability,
            "recipient_reachability": recipient_reachability,
        }

    def _accept_consent_request(
        self,
        conn: sqlite3.Connection,
        *,
        request_id: str,
        recipient_identity_id: str,
    ) -> dict[str, Any]:
        now = _utcnow()
        row = conn.execute(
            """
            SELECT request_id, request_kind, sender_identity_id, recipient_identity_id,
                   subject_kind, subject_ref, request_state, whitelist_expires_at,
                   payload_json, created_at, responded_at, updated_at
            FROM consent_requests
            WHERE request_id = ? AND recipient_identity_id = ? AND request_state = 'pending'
            """,
            (request_id, recipient_identity_id),
        ).fetchone()
        if not row:
            raise SprawlNodeError("consent_request_not_found")
        item = dict(row)
        conn.execute(
            """
            UPDATE consent_requests
            SET request_state = 'accepted',
                responded_at = ?,
                updated_at = ?
            WHERE request_id = ?
            """,
            (now, now, request_id),
        )
        if item["request_kind"] == CONSENT_REQUEST_GROUP_MEMBERSHIP and item["subject_kind"] == "group":
            membership = conn.execute(
                """
                SELECT membership_state FROM group_memberships
                WHERE group_id = ? AND identity_id = ?
                """,
                (item["subject_ref"], recipient_identity_id),
            ).fetchone()
            if not membership or str(membership["membership_state"]) != "invited":
                raise SprawlNodeError("group_membership_not_invited")
            conn.execute(
                """
                UPDATE group_memberships
                SET membership_state = 'active',
                    invited_by_identity_id = NULL,
                    invite_expires_at = NULL,
                    updated_at = ?,
                    joined_at = ?
                WHERE group_id = ? AND identity_id = ? AND membership_state = 'invited'
                """,
                (now, now, item["subject_ref"], recipient_identity_id),
            )
        elif item["request_kind"] == CONSENT_REQUEST_FRIEND and item["subject_kind"] == "identity":
            self._upsert_friendship(
                conn,
                identity_a=str(item["sender_identity_id"]),
                identity_b=recipient_identity_id,
                created_by_identity_id=recipient_identity_id,
            )
        elif item["request_kind"] == CONSENT_REQUEST_USER_DATASTREAM and item["subject_kind"] == "identity":
            payload = json.loads(str(item["payload_json"] or "{}"))
            stream_id = self._upsert_user_datastream(
                conn,
                request_id=request_id,
                initiator_identity_id=str(item["sender_identity_id"]),
                recipient_identity_id=recipient_identity_id,
                stream_kind=str(payload.get("stream_kind") or "global.messaging"),
                relay_mode_requested=str(payload.get("relay_mode") or "auto"),
                plugin_id=str(payload.get("plugin_id") or ""),
                metadata=dict(payload.get("metadata") or {}),
            )
            item["stream_id"] = stream_id
        item["request_state"] = "accepted"
        item["responded_at"] = now
        item["updated_at"] = now
        item["payload"] = json.loads(str(item.pop("payload_json") or "{}"))
        return item

    def _decline_consent_request(
        self,
        conn: sqlite3.Connection,
        *,
        request_id: str,
        recipient_identity_id: str,
    ) -> dict[str, Any]:
        now = _utcnow()
        row = conn.execute(
            """
            SELECT request_id, request_kind, sender_identity_id, recipient_identity_id,
                   subject_kind, subject_ref, request_state, whitelist_expires_at,
                   payload_json, created_at, responded_at, updated_at
            FROM consent_requests
            WHERE request_id = ? AND recipient_identity_id = ? AND request_state = 'pending'
            """,
            (request_id, recipient_identity_id),
        ).fetchone()
        if not row:
            raise SprawlNodeError("consent_request_not_found")
        item = dict(row)
        conn.execute(
            """
            UPDATE consent_requests
            SET request_state = 'declined',
                responded_at = ?,
                updated_at = ?
            WHERE request_id = ?
            """,
            (now, now, request_id),
        )
        if item["request_kind"] == CONSENT_REQUEST_GROUP_MEMBERSHIP and item["subject_kind"] == "group":
            conn.execute(
                """
                UPDATE group_memberships
                SET membership_state = 'removed',
                    invited_by_identity_id = NULL,
                    invite_expires_at = NULL,
                    updated_at = ?
                WHERE group_id = ? AND identity_id = ?
                """,
                (now, item["subject_ref"], recipient_identity_id),
            )
            conn.execute(
                "DELETE FROM group_member_roles WHERE group_id = ? AND identity_id = ?",
                (item["subject_ref"], recipient_identity_id),
            )
        item["request_state"] = "declined"
        item["responded_at"] = now
        item["updated_at"] = now
        item["payload"] = json.loads(str(item.pop("payload_json") or "{}"))
        return item

    def list_group_invitations(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._expire_consent_requests(conn, recipient_identity_id=identity_id)
            conn.commit()
            rows = conn.execute(
                """
                SELECT cr.request_id, gm.group_id, gm.identity_id, gm.membership_state,
                       gm.invited_by_identity_id, gm.invite_expires_at, gm.joined_at, gm.updated_at,
                       g.group_key, g.group_scope, g.display_name, g.visibility
                FROM consent_requests cr
                JOIN group_memberships gm
                  ON gm.group_id = cr.subject_ref
                 AND gm.identity_id = cr.recipient_identity_id
                JOIN groups g ON g.group_id = gm.group_id
                WHERE cr.recipient_identity_id = ?
                  AND cr.request_kind = ?
                  AND cr.request_state = 'pending'
                  AND gm.membership_state = 'invited'
                ORDER BY cr.updated_at DESC
                """,
                (identity_id, CONSENT_REQUEST_GROUP_MEMBERSHIP),
            ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            inviter_id = str(item.get("invited_by_identity_id") or "")
            if inviter_id:
                inviter = self._get_identity_record(inviter_id)
                item["invited_by_display_name"] = inviter["display_name"]
            items.append(item)
        return items

    def accept_group_invitation(
        self,
        *,
        group_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._expire_consent_requests(conn, recipient_identity_id=identity_id)
            request = self._get_pending_group_membership_request(
                conn,
                group_id=group_id,
                recipient_identity_id=identity_id,
            )
            self._accept_consent_request(
                conn,
                request_id=str(request["request_id"]),
                recipient_identity_id=identity_id,
            )
            conn.commit()
        self._refresh_identity_governance_metadata(identity_id=identity_id)

    def decline_group_invitation(
        self,
        *,
        group_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._expire_consent_requests(conn, recipient_identity_id=identity_id)
            request = self._get_pending_group_membership_request(
                conn,
                group_id=group_id,
                recipient_identity_id=identity_id,
            )
            self._decline_consent_request(
                conn,
                request_id=str(request["request_id"]),
                recipient_identity_id=identity_id,
            )
            conn.commit()
        self._refresh_identity_governance_metadata(identity_id=identity_id)

    def accept_consent_request(
        self,
        *,
        request_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._expire_consent_requests(conn, recipient_identity_id=identity_id)
            item = self._accept_consent_request(
                conn,
                request_id=request_id,
                recipient_identity_id=identity_id,
            )
            conn.commit()
        self._refresh_identity_governance_metadata(identity_id=identity_id)
        return item

    def decline_consent_request(
        self,
        *,
        request_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._expire_consent_requests(conn, recipient_identity_id=identity_id)
            item = self._decline_consent_request(
                conn,
                request_id=request_id,
                recipient_identity_id=identity_id,
            )
            conn.commit()
        self._refresh_identity_governance_metadata(identity_id=identity_id)
        return item

    def send_friend_request(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        target_identity_id: str,
        request_ttl_seconds: int | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_identity(target_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if identity_id == target_identity_id:
            raise SprawlNodeError("friend_request_self_not_allowed")
        ttl_seconds = max(60, int(request_ttl_seconds or GROUP_INVITE_TTL_SECONDS))
        expires_at = (datetime.now(UTC) + timedelta(seconds=ttl_seconds)).isoformat()
        with self._connect(self.paths.runtime_db) as conn:
            if self._friendship_exists(conn, identity_a=identity_id, identity_b=target_identity_id):
                raise SprawlNodeError("friendship_already_active")
            request_id = self._create_consent_request(
                conn,
                request_kind=CONSENT_REQUEST_FRIEND,
                sender_identity_id=identity_id,
                recipient_identity_id=target_identity_id,
                subject_kind="identity",
                subject_ref=target_identity_id,
                whitelist_expires_at=expires_at,
                payload={},
            )
            conn.commit()
        return {
            "request_id": request_id,
            "request_kind": CONSENT_REQUEST_FRIEND,
            "sender_identity_id": identity_id,
            "recipient_identity_id": target_identity_id,
            "subject_kind": "identity",
            "subject_ref": target_identity_id,
            "request_state": "pending",
            "whitelist_expires_at": expires_at,
        }

    def offer_teleport(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        target_identity_id: str,
        landmark: dict[str, Any],
        request_ttl_seconds: int | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_identity(target_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if identity_id == target_identity_id:
            raise SprawlNodeError("teleport_offer_self_not_allowed")
        stored = self._stored_teleport_landmark(landmark)
        ttl_seconds = max(60, int(request_ttl_seconds or GROUP_INVITE_TTL_SECONDS))
        expires_at = (datetime.now(UTC) + timedelta(seconds=ttl_seconds)).isoformat()
        subject_ref = str(stored.get("room_id") or stored.get("room_title") or "")
        with self._connect(self.paths.runtime_db) as conn:
            request_id = self._create_consent_request(
                conn,
                request_kind=CONSENT_REQUEST_TELEPORT,
                sender_identity_id=identity_id,
                recipient_identity_id=target_identity_id,
                subject_kind="teleport",
                subject_ref=subject_ref,
                whitelist_expires_at=expires_at,
                payload={"landmark": stored},
            )
            conn.commit()
        return {
            "request_id": request_id,
            "request_kind": CONSENT_REQUEST_TELEPORT,
            "sender_identity_id": identity_id,
            "recipient_identity_id": target_identity_id,
            "subject_kind": "teleport",
            "subject_ref": subject_ref,
            "request_state": "pending",
            "whitelist_expires_at": expires_at,
            "landmark": stored,
        }

    def _stored_teleport_landmark(self, value: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise SprawlNodeError("teleport_landmark_required")
        coordinates: list[float] = []
        for key in ("x", "y", "z"):
            raw = value.get(key)
            if isinstance(raw, bool) or raw is None:
                raise SprawlNodeError("teleport_coordinates_required")
            try:
                number = float(raw)
            except (TypeError, ValueError):
                raise SprawlNodeError("teleport_coordinates_required") from None
            if not math.isfinite(number):
                raise SprawlNodeError("teleport_coordinates_required")
            coordinates.append(number)
        node_name = str(value.get("node_name") or "").strip()
        node_id = str(value.get("node_id") or "").strip()
        room_id = str(value.get("room_id") or "").strip()
        room_title = str(value.get("room_title") or "").strip()
        if not node_name and not node_id:
            raise SprawlNodeError("teleport_node_required")
        if not room_id and not room_title:
            raise SprawlNodeError("teleport_room_required")
        arrival = str(value.get("arrival") or "spot").strip().lower() or "spot"
        if arrival not in {"spot", "door"}:
            raise SprawlNodeError("teleport_arrival_invalid")
        return {
            "kind": "teleport",
            "node_name": node_name or None,
            "node_id": node_id or None,
            "room_id": room_id or None,
            "room_title": room_title or None,
            "x": coordinates[0],
            "y": coordinates[1],
            "z": coordinates[2],
            "arrival": arrival,
        }

    def post_classified_ad(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        ad: dict[str, Any],
    ) -> dict[str, Any]:
        from sprawl_node_board import BoardError, post_ad

        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if not isinstance(ad, dict):
            raise SprawlNodeError("ad_required")
        try:
            with self._connect(self.paths.runtime_db) as conn:
                item = post_ad(conn, identity_id=identity_id, ad=ad)
                conn.commit()
        except BoardError as exc:
            raise SprawlNodeError(exc.code) from exc
        return item

    def search_classified_ads(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        query: str | None = None,
        category: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        from sprawl_node_board import search_ads

        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            return search_ads(
                conn,
                query=str(query or ""),
                category=str(category or "").strip().lower() or None,
                limit=limit,
                offset=offset,
            )

    def withdraw_classified_ad(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        ad_id: str,
    ) -> dict[str, Any]:
        from sprawl_node_board import BoardError, withdraw_ad

        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        try:
            with self._connect(self.paths.runtime_db) as conn:
                item = withdraw_ad(conn, identity_id=identity_id, ad_id=ad_id)
                conn.commit()
        except BoardError as exc:
            raise SprawlNodeError(exc.code) from exc
        return item

    def request_user_datastream(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        target_identity_id: str,
        stream_kind: str = "global.messaging",
        relay_mode: str = "auto",
        plugin_id: str = "",
        request_ttl_seconds: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_identity(target_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if identity_id == target_identity_id:
            raise SprawlNodeError("user_datastream_self_not_allowed")
        normalized_stream_kind = str(stream_kind or "").strip().lower()
        if not normalized_stream_kind:
            raise SprawlNodeError("user_datastream_stream_kind_required")
        normalized_relay_mode = str(relay_mode or "auto").strip().lower() or "auto"
        if normalized_relay_mode not in USER_DATASTREAM_RELAY_MODES:
            raise SprawlNodeError(f"invalid_user_datastream_relay_mode:{relay_mode}")
        ttl_seconds = max(60, int(request_ttl_seconds or GROUP_INVITE_TTL_SECONDS))
        expires_at = (datetime.now(UTC) + timedelta(seconds=ttl_seconds)).isoformat()
        payload = {
            "stream_kind": normalized_stream_kind,
            "relay_mode": normalized_relay_mode,
            "plugin_id": str(plugin_id or ""),
            "metadata": dict(metadata or {}),
        }
        with self._connect(self.paths.runtime_db) as conn:
            request_id = self._create_consent_request(
                conn,
                request_kind=CONSENT_REQUEST_USER_DATASTREAM,
                sender_identity_id=identity_id,
                recipient_identity_id=target_identity_id,
                subject_kind="identity",
                subject_ref=target_identity_id,
                whitelist_expires_at=expires_at,
                payload=payload,
            )
            conn.commit()
        from sprawl_stream_fidelity import published_user_fidelity

        return {
            "request_id": request_id,
            "request_kind": CONSENT_REQUEST_USER_DATASTREAM,
            "sender_identity_id": identity_id,
            "recipient_identity_id": target_identity_id,
            "subject_kind": "identity",
            "subject_ref": target_identity_id,
            "request_state": "pending",
            "whitelist_expires_at": expires_at,
            "payload": payload,
            "fidelity": published_user_fidelity(normalized_stream_kind),
        }

    def list_user_datastreams(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        peer_identity_id: str | None = None,
        status: str = "active",
    ) -> list[dict[str, Any]]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        normalized_status = str(status or "active").strip().lower()
        if normalized_status not in USER_DATASTREAM_STATES:
            raise SprawlNodeError(f"invalid_user_datastream_status:{status}")
        params: list[Any] = [identity_id, identity_id, normalized_status]
        query = """
            SELECT stream_id, request_id, stream_kind, initiator_identity_id, recipient_identity_id,
                   status, relay_mode_requested, plugin_id, created_at, updated_at, revoked_at, metadata_json
            FROM user_datastreams
            WHERE (initiator_identity_id = ? OR recipient_identity_id = ?)
              AND status = ?
        """
        normalized_peer = str(peer_identity_id or "").strip()
        if normalized_peer:
            query += " AND (initiator_identity_id = ? OR recipient_identity_id = ?)"
            params.extend([normalized_peer, normalized_peer])
        query += " ORDER BY updated_at DESC"
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
        from sprawl_stream_fidelity import published_user_fidelity

        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
            initiator_identity_id = str(item["initiator_identity_id"])
            recipient_identity_id = str(item["recipient_identity_id"])
            peer_id = recipient_identity_id if initiator_identity_id == identity_id else initiator_identity_id
            peer = self._get_identity_record(peer_id)
            item["peer_identity_id"] = peer_id
            item["peer_display_name"] = peer["display_name"]
            item["peer_identity_kind"] = peer["identity_kind"]
            item["routing"] = self._user_datastream_routing_summary(
                initiator_identity_id=initiator_identity_id,
                recipient_identity_id=recipient_identity_id,
                relay_mode_requested=str(item["relay_mode_requested"]),
            )
            item["fidelity"] = published_user_fidelity(str(item["stream_kind"]))
            items.append(item)
        return items

    def list_friends(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT identity_low_id, identity_high_id, status, created_by_identity_id, created_at, updated_at, metadata_json
                FROM friendships
                WHERE status = 'active' AND (identity_low_id = ? OR identity_high_id = ?)
                ORDER BY updated_at DESC
                """,
                (identity_id, identity_id),
            ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            peer_identity_id = (
                str(row["identity_high_id"])
                if str(row["identity_low_id"]) == identity_id
                else str(row["identity_low_id"])
            )
            peer = self._get_identity_record(peer_identity_id)
            remote_identity = self._resolve_registry_identity(identity_id=peer_identity_id) or {}
            reachability = self._resolve_registry_identity_reachability(peer_identity_id) or {}
            online_here = self._identity_is_online_here(peer_identity_id)
            online = bool(reachability.get("online")) if reachability else online_here
            current_node_id = str(reachability.get("current_node_id") or "")
            current_room_id = str(reachability.get("current_room_id") or "")
            items.append(
                {
                    "friend_identity_id": peer_identity_id,
                    "display_name": peer["display_name"],
                    "canonical_name_display": remote_identity.get("canonical_name_display") or peer["display_name"],
                    "public_display_name": remote_identity.get("public_display_name") or "",
                    "authoritative_display_name": remote_identity.get("authoritative_display_name") or "",
                    "display_badge_glyph": remote_identity.get("display_badge_glyph") or "",
                    "identity_kind": peer["identity_kind"],
                    "active_badge": remote_identity.get("active_badge"),
                    "badges": list(remote_identity.get("badges") or []),
                    "online": online,
                    "online_scope": "registry" if reachability else "local",
                    "current_node_id": current_node_id,
                    "current_room_id": current_room_id,
                    "reachability": reachability or {
                        "identity_id": peer_identity_id,
                        "online": online,
                        "reachable": online,
                        "delivery_mode": "local_only",
                        "current_node_id": None,
                        "current_room_id": "",
                        "node_public_access_mode": "",
                        "node_relay_mode": "",
                        "relay_available": False,
                        "direct_delivery_possible": online,
                        "last_seen_at": None,
                    },
                    "active_room_count": self._identity_room_count_here(peer_identity_id),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "metadata": json.loads(row["metadata_json"] or "{}"),
                }
            )
        return items

    def remove_friend(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        friend_identity_id: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_identity(friend_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            removed = self._remove_friendship(conn, identity_a=identity_id, identity_b=friend_identity_id)
            if not removed:
                raise SprawlNodeError("friendship_not_found")
            conn.execute(
                """
                UPDATE consent_requests
                SET request_state = 'revoked',
                    responded_at = COALESCE(responded_at, ?),
                    updated_at = ?
                WHERE request_kind = ?
                  AND request_state = 'accepted'
                  AND (
                    (sender_identity_id = ? AND recipient_identity_id = ?)
                    OR (sender_identity_id = ? AND recipient_identity_id = ?)
                  )
                """,
                (
                    _utcnow(),
                    _utcnow(),
                    CONSENT_REQUEST_FRIEND,
                    identity_id,
                    friend_identity_id,
                    friend_identity_id,
                    identity_id,
                ),
            )
            conn.commit()

    def revoke_user_datastream(
        self,
        *,
        stream_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            item = self._revoke_user_datastream(
                conn,
                stream_id=stream_id,
                acting_identity_id=identity_id,
            )
            conn.commit()
        return item

    def create_group_role(
        self,
        *,
        group_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        display_name: str,
        title: str = "",
        permissions: list[str] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        role_id = _uuid()
        role_key = _slugify(display_name)
        now = _utcnow()
        permissions = [str(item).strip() for item in (permissions or []) if str(item).strip()]
        with self._connect(self.paths.runtime_db) as conn:
            group = self._require_group(group_id)
            self._require_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                permission_key="group.role.create",
            )
            unique_role_key = role_key
            suffix = 2
            while conn.execute(
                "SELECT 1 FROM group_roles WHERE group_id = ? AND role_key = ?",
                (group_id, unique_role_key),
            ).fetchone():
                unique_role_key = f"{role_key}_{suffix}"
                suffix += 1
            conn.execute(
                """
                INSERT INTO group_roles (
                    role_id, group_id, role_key, display_name, title, protected, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (role_id, group_id, unique_role_key, display_name, title, now, now),
            )
            for permission_key in permissions:
                conn.execute(
                    """
                    INSERT INTO group_role_permissions (role_id, permission_key)
                    VALUES (?, ?)
                    """,
                    (role_id, permission_key),
                )
            conn.commit()
        return self.get_group_role(group_id=group_id, role_id=role_id)

    def _role_permission_keys(self, permissions: list[str] | None) -> list[str]:
        keys: list[str] = []
        for item in permissions or []:
            key = str(item).strip()
            if key and key not in keys:
                keys.append(key)
        return keys

    def _require_editable_group_role(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        group_id: str,
        role_id: str,
    ) -> None:
        self._require_group_permission(
            conn,
            identity_id=identity_id,
            group_id=group_id,
            permission_key="group.role.create",
        )
        role = conn.execute(
            """
            SELECT protected
            FROM group_roles
            WHERE group_id = ? AND role_id = ?
            """,
            (group_id, role_id),
        ).fetchone()
        if not role:
            raise SprawlNodeError("group_role_not_found")
        if bool(role["protected"]):
            raise SprawlNodeError("group_role_protected")

    def update_group_role(
        self,
        *,
        group_id: str,
        role_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        display_name: str,
        title: str = "",
        permissions: list[str] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        normalized_name = str(display_name or "").strip()
        if not normalized_name:
            raise SprawlNodeError("group_role_display_name_required")
        normalized_permissions = self._role_permission_keys(permissions)
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            self._require_group(group_id)
            self._require_editable_group_role(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                role_id=role_id,
            )
            holders = [
                str(row["identity_id"])
                for row in conn.execute(
                    "SELECT identity_id FROM group_member_roles WHERE group_id = ? AND role_id = ?",
                    (group_id, role_id),
                ).fetchall()
            ]
            conn.execute(
                """
                UPDATE group_roles
                SET display_name = ?, title = ?, updated_at = ?
                WHERE group_id = ? AND role_id = ?
                """,
                (normalized_name, str(title or ""), now, group_id, role_id),
            )
            conn.execute("DELETE FROM group_role_permissions WHERE role_id = ?", (role_id,))
            for permission_key in normalized_permissions:
                conn.execute(
                    "INSERT INTO group_role_permissions (role_id, permission_key) VALUES (?, ?)",
                    (role_id, permission_key),
                )
            conn.commit()
        for holder_id in sorted(set(holders)):
            try:
                self._refresh_identity_governance_metadata(identity_id=holder_id)
            except Exception:
                continue
        return self.get_group_role(group_id=group_id, role_id=role_id)

    def delete_group_role(
        self,
        *,
        group_id: str,
        role_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_group(group_id)
            self._require_editable_group_role(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                role_id=role_id,
            )
            holders = [
                str(row["identity_id"])
                for row in conn.execute(
                    "SELECT identity_id FROM group_member_roles WHERE group_id = ? AND role_id = ?",
                    (group_id, role_id),
                ).fetchall()
            ]
            conn.execute("DELETE FROM group_role_permissions WHERE role_id = ?", (role_id,))
            conn.execute(
                "DELETE FROM group_member_roles WHERE group_id = ? AND role_id = ?",
                (group_id, role_id),
            )
            conn.execute(
                "DELETE FROM node_plugin_role_policies WHERE role_id = ?",
                (role_id,),
            )
            conn.execute(
                "DELETE FROM room_policy_rules WHERE target_kind = 'role' AND target_ref = ?",
                (role_id,),
            )
            conn.execute(
                "DELETE FROM group_roles WHERE group_id = ? AND role_id = ?",
                (group_id, role_id),
            )
            conn.commit()
        for holder_id in sorted(set(holders)):
            try:
                self._refresh_identity_governance_metadata(identity_id=holder_id)
            except Exception:
                continue

    def _require_role_target(
        self,
        conn: sqlite3.Connection,
        *,
        group_id: str,
        member_identity_id: str,
        allow_group_owner: bool = False,
    ) -> None:
        group = self._require_group_row(conn, group_id=group_id)
        if str(group["owner_identity_id"]) == member_identity_id and not allow_group_owner:
            raise SprawlNodeError("group_owner_protected")
        membership = conn.execute(
            """
            SELECT membership_state FROM group_memberships
            WHERE group_id = ? AND identity_id = ?
            """,
            (group_id, member_identity_id),
        ).fetchone()
        if not membership or str(membership["membership_state"]) not in {"active", "suspended"}:
            raise SprawlNodeError("group_member_not_active")

    def assign_group_role(
        self,
        *,
        group_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        member_identity_id: str,
        role_id: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_identity(member_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            self._require_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                permission_key="group.role.assign",
            )
            self._require_role_target(
                conn,
                group_id=group_id,
                member_identity_id=member_identity_id,
                allow_group_owner=True,
            )
            role = conn.execute(
                """
                SELECT role_id FROM group_roles
                WHERE group_id = ? AND role_id = ?
                """,
                (group_id, role_id),
            ).fetchone()
            if not role:
                raise SprawlNodeError("group_role_not_found")
            conn.execute(
                """
                INSERT OR IGNORE INTO group_member_roles (group_id, identity_id, role_id, assigned_at)
                VALUES (?, ?, ?, ?)
                """,
                (group_id, member_identity_id, role_id, now),
            )
            conn.commit()
        self._refresh_identity_governance_metadata(identity_id=member_identity_id)

    def unassign_group_role(
        self,
        *,
        group_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        member_identity_id: str,
        role_id: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_identity(member_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                permission_key="group.role.assign",
            )
            self._require_role_target(
                conn,
                group_id=group_id,
                member_identity_id=member_identity_id,
            )
            role = conn.execute(
                """
                SELECT protected
                FROM group_roles
                WHERE group_id = ? AND role_id = ?
                """,
                (group_id, role_id),
            ).fetchone()
            if not role:
                raise SprawlNodeError("group_role_not_found")
            if bool(role["protected"]):
                raise SprawlNodeError("group_role_protected")
            conn.execute(
                """
                DELETE FROM group_member_roles
                WHERE group_id = ? AND identity_id = ? AND role_id = ?
                """,
                (group_id, member_identity_id, role_id),
            )
            conn.commit()
        self._refresh_identity_governance_metadata(identity_id=member_identity_id)

    def _is_group_member_or_owner(
        self,
        conn: sqlite3.Connection,
        *,
        group: dict[str, Any],
        identity_id: str | None,
    ) -> bool:
        viewer = str(identity_id or "").strip()
        if not viewer:
            return False
        if viewer == str(group.get("owner_identity_id") or "").strip():
            return True
        row = conn.execute(
            """
            SELECT 1
            FROM group_memberships
            WHERE group_id = ? AND identity_id = ? AND membership_state IN ('active', 'invited')
            LIMIT 1
            """,
            (str(group.get("group_id") or ""), viewer),
        ).fetchone()
        return row is not None

    def _can_view_group(
        self,
        conn: sqlite3.Connection,
        *,
        group: dict[str, Any],
        viewer_identity_id: str | None,
    ) -> bool:
        visibility = str(group.get("visibility") or "private").strip().lower()
        if visibility != "private":
            return True
        return self._is_group_member_or_owner(conn, group=group, identity_id=viewer_identity_id)

    def list_groups(
        self,
        *,
        viewer_identity_id: str | None = None,
        enforce_visibility: bool = False,
    ) -> list[dict[str, Any]]:
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT group_id, group_key, group_scope, display_name, description, image_url, visibility,
                       status, default_room_id, relay_id, relay_updated_at, owner_identity_id, metadata_json, created_at, updated_at
                FROM groups
                ORDER BY created_at ASC
                """
            ).fetchall()
            items = [
                self._maybe_adopt_legacy_local_group_owner(conn, group=self._group_row_to_item(row))
                for row in rows
            ]
            if not enforce_visibility:
                return items
            return [
                item
                for item in items
                if self._can_view_group(conn, group=item, viewer_identity_id=viewer_identity_id)
            ]

    def get_group(
        self,
        group_id: str,
        *,
        viewer_identity_id: str | None = None,
        enforce_visibility: bool = False,
    ) -> dict[str, Any]:
        group = self._require_group(group_id)
        with self._connect(self.paths.runtime_db) as conn:
            if enforce_visibility and not self._can_view_group(
                conn, group=group, viewer_identity_id=viewer_identity_id
            ):
                raise AuthProofError("group_private")
            is_member = (
                self._is_group_member_or_owner(conn, group=group, identity_id=viewer_identity_id)
                if enforce_visibility
                else True
            )
            count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM group_memberships WHERE group_id = ?",
                (group_id,),
            ).fetchone()
        group["member_count"] = int(count_row["cnt"] if count_row else 0)
        group["roles"] = (
            self.list_group_roles(
                group_id,
                viewer_identity_id=viewer_identity_id,
                enforce_visibility=enforce_visibility,
            )
            if is_member
            else []
        )
        return group

    def list_group_members(
        self,
        group_id: str,
        *,
        viewer_identity_id: str | None = None,
        enforce_visibility: bool = False,
    ) -> list[dict[str, Any]]:
        group = self._require_group(group_id)
        with self._connect(self.paths.runtime_db) as conn:
            if enforce_visibility and not self._is_group_member_or_owner(
                conn, group=group, identity_id=viewer_identity_id
            ):
                raise AuthProofError("group_private")
            self._expire_consent_requests(conn)
            conn.commit()
            rows = conn.execute(
                """
                SELECT gm.group_id, gm.identity_id, gm.membership_state,
                       gm.invited_by_identity_id, gm.invite_expires_at, gm.joined_at, gm.updated_at
                FROM group_memberships gm
                WHERE gm.group_id = ?
                ORDER BY gm.joined_at ASC
                """,
                (group_id,),
            ).fetchall()
            role_rows = conn.execute(
                """
                SELECT gmr.identity_id, gr.role_id, gr.role_key, gr.display_name, gr.title, gr.protected
                FROM group_member_roles gmr
                JOIN group_roles gr ON gr.role_id = gmr.role_id
                WHERE gmr.group_id = ?
                ORDER BY gr.created_at ASC
                """,
                (group_id,),
            ).fetchall()
        roles_by_identity: dict[str, list[dict[str, Any]]] = {}
        for row in role_rows:
            roles_by_identity.setdefault(str(row["identity_id"]), []).append(
                {
                    "role_id": str(row["role_id"]),
                    "role_key": str(row["role_key"]),
                    "display_name": str(row["display_name"]),
                    "title": str(row["title"] or ""),
                    "protected": bool(row["protected"]),
                }
            )
        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            identity = self._get_identity_record(str(row["identity_id"]))
            item["display_name"] = identity["display_name"]
            inviter_id = str(item.get("invited_by_identity_id") or "")
            if inviter_id:
                inviter = self._get_identity_record(inviter_id)
                item["invited_by_display_name"] = inviter["display_name"]
            item["roles"] = roles_by_identity.get(str(item["identity_id"]), [])
            items.append(item)
        return items

    def get_group_role(self, *, group_id: str, role_id: str) -> dict[str, Any]:
        self._require_group(group_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT role_id, group_id, role_key, display_name, title, protected, created_at, updated_at
                FROM group_roles
                WHERE group_id = ? AND role_id = ?
                """,
                (group_id, role_id),
            ).fetchone()
            if not row:
                raise SprawlNodeError("group_role_not_found")
            permission_rows = conn.execute(
                """
                SELECT permission_key
                FROM group_role_permissions
                WHERE role_id = ?
                ORDER BY permission_key ASC
                """,
                (role_id,),
            ).fetchall()
        item = dict(row)
        item["protected"] = bool(item["protected"])
        item["permissions"] = [str(entry["permission_key"]) for entry in permission_rows]
        return item

    def list_group_roles(
        self,
        group_id: str,
        *,
        viewer_identity_id: str | None = None,
        enforce_visibility: bool = False,
    ) -> list[dict[str, Any]]:
        group = self._require_group(group_id)
        with self._connect(self.paths.runtime_db) as conn:
            if enforce_visibility and not self._is_group_member_or_owner(
                conn, group=group, identity_id=viewer_identity_id
            ):
                raise AuthProofError("group_private")
            rows = conn.execute(
                """
                SELECT role_id
                FROM group_roles
                WHERE group_id = ?
                ORDER BY created_at ASC
                """,
                (group_id,),
            ).fetchall()
        return [self.get_group_role(group_id=group_id, role_id=str(row["role_id"])) for row in rows]

    def get_node_governance(self) -> dict[str, Any]:
        with self._connect(self.paths.runtime_db) as conn:
            row = self._get_node_governance_row(conn)
            group_id, group_scope = self._governing_group_ref(conn)
            plugin_ids = sorted(
                {
                    str(policy["plugin_id"])
                    for policy in conn.execute(
                        """
                        SELECT plugin_id
                        FROM node_plugin_role_policies
                        WHERE node_id = ?
                        """,
                        (self.config.node_id,),
                    ).fetchall()
                }
            )
            plugin_policies = {
                plugin_id: self._plugin_role_policy_rows(
                    conn,
                    plugin_id=plugin_id,
                    group_id=group_id,
                    group_scope=group_scope,
                )
                for plugin_id in plugin_ids
                if group_id
            }
        return {
            "node_id": self.config.node_id,
            "governing_group_id": group_id,
            "governing_group_scope": group_scope if group_id else None,
            "governing_group": self._governing_group_record(group_id=group_id, group_scope=group_scope) if group_id else None,
            "plugin_role_policies": plugin_policies,
            "updated_at": str(row["updated_at"]) if row is not None else None,
        }

    def set_node_governing_group(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        group_id: str | None = None,
        group_scope: str = "local",
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        normalized_group_id = str(group_id or "").strip() or None
        normalized_group_scope = self._normalize_group_scope(group_scope)
        with self._connect(self.paths.runtime_db) as conn:
            current_group_id, current_group_scope = self._governing_group_ref(conn)
            effective_group_id = normalized_group_id or current_group_id
            effective_group_scope = normalized_group_scope if normalized_group_id else current_group_scope
            if effective_group_id:
                self._require_group_permission(
                    conn,
                    identity_id=identity_id,
                    group_id=effective_group_id,
                    group_scope=effective_group_scope,
                    permission_key="group.admin",
                )
            if normalized_group_id:
                if normalized_group_scope == "network":
                    self._registry_get_network_group(normalized_group_id)
                else:
                    self._require_group(normalized_group_id)
            conn.execute(
                """
                INSERT INTO node_governance (node_id, governing_group_id, governing_group_scope, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(node_id) DO UPDATE SET
                    governing_group_id = excluded.governing_group_id,
                    governing_group_scope = excluded.governing_group_scope,
                    updated_at = excluded.updated_at
                """,
                (self.config.node_id, normalized_group_id, normalized_group_scope, _utcnow()),
            )
            if current_group_id != normalized_group_id or current_group_scope != normalized_group_scope:
                conn.execute(
                    "DELETE FROM node_plugin_role_policies WHERE node_id = ?",
                    (self.config.node_id,),
                )
            conn.commit()
        return self.get_node_governance()

    def list_node_plugin_role_policies(self, plugin_id: str) -> list[dict[str, Any]]:
        if self._plugin_manifest_for_id(plugin_id) is None:
            raise SprawlNodeError("plugin_not_found")
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                return []
            return self._plugin_role_policy_rows(conn, plugin_id=plugin_id, group_id=group_id, group_scope=group_scope)

    def set_node_plugin_role_policy(
        self,
        *,
        plugin_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        role_id: str,
        access_mode: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if self._plugin_manifest_for_id(plugin_id) is None:
            raise SprawlNodeError("plugin_not_found")
        normalized_mode = str(access_mode or "").strip().lower()
        if normalized_mode not in {"allow", "deny", "inherit"}:
            raise SprawlNodeError(f"invalid_access_mode:{access_mode}")
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            self._require_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_key="group.admin",
            )
            normalized_scope = self._normalize_group_scope(group_scope)
            role_exists = False
            if normalized_scope == "network":
                role_exists = any(str(role.get("role_id") or "") == role_id for role in self._registry_list_network_group_roles(group_id))
            else:
                role_exists = bool(
                    conn.execute(
                        """
                        SELECT role_id
                        FROM group_roles
                        WHERE group_id = ? AND role_id = ?
                        """,
                        (group_id, role_id),
                    ).fetchone()
                )
            if not role_exists:
                raise SprawlNodeError("group_role_not_found")
            if normalized_mode == "inherit":
                conn.execute(
                    """
                    DELETE FROM node_plugin_role_policies
                    WHERE node_id = ? AND plugin_id = ? AND group_id = ? AND group_scope = ? AND role_id = ?
                    """,
                    (self.config.node_id, plugin_id, group_id, normalized_scope, role_id),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO node_plugin_role_policies (
                        node_id, plugin_id, group_id, group_scope, role_id, access_mode, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(node_id, plugin_id, group_scope, role_id) DO UPDATE SET
                        group_id = excluded.group_id,
                        access_mode = excluded.access_mode,
                        updated_at = excluded.updated_at
                    """,
                    (self.config.node_id, plugin_id, group_id, normalized_scope, role_id, normalized_mode, _utcnow()),
                )
            conn.commit()
            return {
                "plugin_id": plugin_id,
                "governing_group_id": group_id,
                "governing_group_scope": normalized_scope,
                "role_policies": self._plugin_role_policy_rows(
                    conn,
                    plugin_id=plugin_id,
                    group_id=group_id,
                    group_scope=normalized_scope,
                ),
            }

    def list_room_policy_rules(self, room_id: str) -> list[dict[str, Any]]:
        self._require_room(room_id)
        with self._connect(self.paths.runtime_db) as conn:
            return self._list_active_room_policy_rules(conn, room_id=room_id, action_key="join") + self._list_active_room_policy_rules(
                conn,
                room_id=room_id,
                action_key="speak",
            ) + self._list_active_room_policy_rules(conn, room_id=room_id, action_key="move")

    def set_room_policy_rule(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        action_key: str,
        target_kind: str,
        target_ref: str,
        access_mode: str,
        reason: str = "",
        expires_at: str | None = None,
    ) -> dict[str, Any]:
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        normalized_action_key = str(action_key or "").strip().lower()
        normalized_target_kind = str(target_kind or "").strip().lower()
        normalized_target_ref = str(target_ref or "").strip()
        normalized_access_mode = str(access_mode or "").strip().lower()
        if normalized_action_key == "move" and (
            normalized_target_kind != "identity" or normalized_access_mode not in {"deny", "inherit"}
        ):
            raise SprawlNodeError("invalid_freeze_rule")
        if normalized_action_key not in {"join", "speak", "move"}:
            raise SprawlNodeError(f"invalid_room_policy_action:{action_key}")
        if normalized_target_kind not in {"identity", "group", "role"}:
            raise SprawlNodeError(f"invalid_room_policy_target_kind:{target_kind}")
        if not normalized_target_ref:
            raise SprawlNodeError("invalid_room_policy_target_ref")
        if normalized_access_mode not in {"allow", "deny", "inherit"}:
            raise SprawlNodeError(f"invalid_room_policy_access_mode:{access_mode}")
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            required_permissions = ["group.admin"]
            if normalized_action_key == "speak":
                required_permissions.append("room.mute")
            elif normalized_action_key in {"join", "move"}:
                required_permissions.append("room.kick")
            self._require_any_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_keys=required_permissions,
            )
            if normalized_access_mode == "inherit":
                conn.execute(
                    """
                    DELETE FROM room_policy_rules
                    WHERE room_id = ? AND action_key = ? AND target_kind = ? AND target_ref = ?
                    """,
                    (room_id, normalized_action_key, normalized_target_kind, normalized_target_ref),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO room_policy_rules (
                        room_id, action_key, target_kind, target_ref, access_mode, reason,
                        expires_at, created_by_identity_id, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(room_id, action_key, target_kind, target_ref) DO UPDATE SET
                        access_mode = excluded.access_mode,
                        reason = excluded.reason,
                        expires_at = excluded.expires_at,
                        created_by_identity_id = excluded.created_by_identity_id,
                        updated_at = excluded.updated_at
                    """,
                    (
                        room_id,
                        normalized_action_key,
                        normalized_target_kind,
                        normalized_target_ref,
                        normalized_access_mode,
                        str(reason or ""),
                        expires_at,
                        identity_id,
                        _utcnow(),
                        _utcnow(),
                    ),
                )
            if normalized_action_key == "move" and normalized_access_mode == "deny":
                conn.execute(
                    """UPDATE participant_movements SET status='canceled', completed_at=?
                       WHERE identity_id=? AND source_room_id=? AND status='active'""",
                    (_utcnow(), normalized_target_ref, room_id),
                )
            conn.commit()
            room_row = conn.execute(
                "SELECT privacy_mode FROM rooms WHERE room_id = ? AND status != 'deleted'",
                (room_id,),
            ).fetchone()
            result = {
                "room_id": room_id,
                "action_key": normalized_action_key,
                "target_kind": normalized_target_kind,
                "target_ref": normalized_target_ref,
                "access_mode": normalized_access_mode,
                "rules": self.list_room_policy_rules(room_id),
            }
            if (
                normalized_action_key == "join"
                and normalized_access_mode == "allow"
                and room_row is not None
                and _parcel_is_private(room_row)
            ):
                result["warning"] = "parcel_private_overrides_join_allow"
                result["warning_detail"] = (
                    "This parcel is private, so its entry gate is checked before the room join policy. "
                    "The allow rule will not admit anyone until the parcel is not private."
                )
            return result

    def apply_plugin_room_policy_rule(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        plugin_id: str,
        target_kind: str,
        target_ref: str,
        access_mode: str,
        change: str,
        reason: str = "",
    ) -> dict[str, Any]:
        """Add or remove one join list row for a plugin.

        The caller has to already manage the room: a governing-group admin
        or room.kick. A ban is a row. It does not remove the person.
        """
        plugin_key = str(plugin_id or "").strip()
        if not plugin_key:
            raise SprawlNodeError("plugin_id_required")
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        normalized_target_kind = str(target_kind or "").strip().lower()
        normalized_target_ref = str(target_ref or "").strip()
        normalized_access_mode = str(access_mode or "").strip().lower()
        normalized_change = str(change or "").strip().lower()
        if normalized_target_kind not in {"identity", "group", "role"}:
            raise SprawlNodeError(f"invalid_room_policy_target_kind:{target_kind}")
        if not normalized_target_ref:
            raise SprawlNodeError("invalid_room_policy_target_ref")
        if normalized_access_mode not in {"allow", "deny", "ban"}:
            raise SprawlNodeError(f"invalid_room_policy_access_mode:{access_mode}")
        if normalized_change not in {"add", "remove"}:
            raise SprawlNodeError(f"invalid_room_policy_change:{change}")
        action_key = "join"
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            self._require_any_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_keys=["group.admin", "room.kick"],
            )
            existing = conn.execute(
                """
                SELECT access_mode FROM room_policy_rules
                WHERE room_id = ? AND action_key = ? AND target_kind = ? AND target_ref = ?
                """,
                (room_id, action_key, normalized_target_kind, normalized_target_ref),
            ).fetchone()
            if normalized_change == "remove" and (
                existing is None or str(existing["access_mode"]) != normalized_access_mode
            ):
                raise SprawlNodeError("room_policy_rule_missing")
            now = _utcnow()
            if normalized_change == "remove":
                conn.execute(
                    """
                    DELETE FROM room_policy_rules
                    WHERE room_id = ? AND action_key = ? AND target_kind = ? AND target_ref = ?
                      AND access_mode = ?
                    """,
                    (
                        room_id,
                        action_key,
                        normalized_target_kind,
                        normalized_target_ref,
                        normalized_access_mode,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO room_policy_rules (
                        room_id, action_key, target_kind, target_ref, access_mode, reason,
                        expires_at, created_by_identity_id, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?)
                    ON CONFLICT(room_id, action_key, target_kind, target_ref) DO UPDATE SET
                        access_mode = excluded.access_mode,
                        reason = excluded.reason,
                        created_by_identity_id = excluded.created_by_identity_id,
                        updated_at = excluded.updated_at
                    """,
                    (
                        room_id,
                        action_key,
                        normalized_target_kind,
                        normalized_target_ref,
                        normalized_access_mode,
                        str(reason or ""),
                        identity_id,
                        now,
                        now,
                    ),
                )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS room_policy_rule_log (
                    log_id TEXT PRIMARY KEY,
                    room_id TEXT NOT NULL,
                    plugin_id TEXT NOT NULL,
                    identity_id TEXT NOT NULL,
                    change_kind TEXT NOT NULL,
                    access_mode TEXT NOT NULL,
                    action_key TEXT NOT NULL,
                    target_kind TEXT NOT NULL,
                    target_ref TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT INTO room_policy_rule_log (
                    log_id, room_id, plugin_id, identity_id, change_kind, access_mode,
                    action_key, target_kind, target_ref, reason, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    _uuid(),
                    room_id,
                    plugin_key,
                    identity_id,
                    normalized_change,
                    normalized_access_mode,
                    action_key,
                    normalized_target_kind,
                    normalized_target_ref,
                    str(reason or ""),
                    now,
                ),
            )
            conn.commit()
        return {
            "room_id": room_id,
            "plugin_id": plugin_key,
            "action_key": action_key,
            "target_kind": normalized_target_kind,
            "target_ref": normalized_target_ref,
            "access_mode": normalized_access_mode,
            "change": normalized_change,
        }

    def _connect_room_participant(
        self,
        conn: sqlite3.Connection,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        role_label: str,
        transport_kind: str,
        visibility_policy: str,
        continuity_policy: str,
        client_context_ref: str | None,
        identity_row: sqlite3.Row | dict[str, Any],
    ) -> None:
        self._cache_identity_key(conn, identity_row)
        ghost = conn.execute(
            """
            SELECT participant_id FROM room_participants
            WHERE room_id = ? AND identity_id = ? AND membership_state != 'left'
            """,
            (room_id, identity_id),
        ).fetchone()
        if ghost:
            conn.execute(
                """
                UPDATE room_participants
                SET membership_state = 'left', left_at = ?
                WHERE room_id = ? AND identity_id = ? AND participant_id = ?
                """,
                (_utcnow(), room_id, identity_id, ghost["participant_id"]),
            )
        conn.execute(
            """
            INSERT OR REPLACE INTO room_participants (
                room_id, participant_id, identity_id, role_label, transport_kind,
                visibility_policy, continuity_policy, membership_state,
                client_context_ref, joined_at, left_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'connected', ?, ?, NULL)
            """,
            (
                room_id,
                participant_id,
                identity_id,
                role_label,
                transport_kind,
                visibility_policy,
                continuity_policy,
                client_context_ref,
                _utcnow(),
            ),
        )

    def create_room_join_request(
        self,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        role_label: str,
        transport_kind: str,
        visibility_policy: str = "full_room",
        continuity_policy: str = "native",
        client_context_ref: str | None = None,
        auth_proof: str,
    ) -> dict[str, Any]:
        identity_row = self._require_identity(identity_id)
        self._require_room(room_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        join_request_id = _uuid()
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            if not self._room_policy_allows(conn, room_id=room_id, identity=identity_row, action_key="join"):
                raise SprawlNodeError("room_policy_denied:join")
            conn.execute(
                """
                INSERT INTO room_join_requests (
                    join_request_id, room_id, participant_id, identity_id, role_label,
                    transport_kind, visibility_policy, continuity_policy, client_context_ref,
                    auth_proof, request_state, decision_reason, decided_by_identity_id,
                    created_at, decided_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', '', NULL, ?, NULL, ?)
                """,
                (
                    join_request_id,
                    room_id,
                    participant_id,
                    identity_id,
                    role_label,
                    transport_kind,
                    visibility_policy,
                    continuity_policy,
                    client_context_ref,
                    auth_proof,
                    now,
                    now,
                ),
            )
            conn.commit()
        return {
            "join_request_id": join_request_id,
            "room_id": room_id,
            "participant_id": participant_id,
            "identity_id": identity_id,
            "role_label": role_label,
            "transport_kind": transport_kind,
            "visibility_policy": visibility_policy,
            "continuity_policy": continuity_policy,
            "client_context_ref": client_context_ref,
            "request_state": "pending",
            "decision_reason": "",
            "created_at": now,
            "updated_at": now,
        }

    def list_room_join_requests(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            self._require_any_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_keys=["group.admin", "room.kick", "room.join_request_inspect"],
            )
            rows = conn.execute(
                """
                SELECT join_request_id, room_id, participant_id, identity_id, role_label,
                       transport_kind, visibility_policy, continuity_policy, client_context_ref,
                       request_state, decision_reason, decided_by_identity_id,
                       created_at, decided_at, updated_at
                FROM room_join_requests
                WHERE room_id = ?
                ORDER BY created_at ASC
                """,
                (room_id,),
            ).fetchall()
        return [
            {
                "join_request_id": row["join_request_id"],
                "room_id": row["room_id"],
                "participant_id": row["participant_id"],
                "identity_id": row["identity_id"],
                "role_label": row["role_label"],
                "transport_kind": row["transport_kind"],
                "visibility_policy": row["visibility_policy"],
                "continuity_policy": row["continuity_policy"],
                "client_context_ref": row["client_context_ref"],
                "request_state": row["request_state"],
                "decision_reason": row["decision_reason"],
                "decided_by_identity_id": row["decided_by_identity_id"],
                "created_at": row["created_at"],
                "decided_at": row["decided_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def allow_room_join_request(
        self,
        *,
        room_id: str,
        join_request_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        reason: str = "",
    ) -> dict[str, Any]:
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            self._require_any_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_keys=["group.admin", "room.kick", "room.join_request_inspect"],
            )
            pending = conn.execute(
                """
                SELECT identity_id, request_state
                FROM room_join_requests
                WHERE room_id = ? AND join_request_id = ?
                """,
                (room_id, join_request_id),
            ).fetchone()
            if not pending:
                raise SprawlNodeError("room_join_request_not_found")
            if str(pending["request_state"]) != "pending":
                raise SprawlNodeError("room_join_request_not_pending")
            room_privacy = conn.execute(
                """
                SELECT privacy_mode
                FROM rooms
                WHERE room_id = ? AND status != 'deleted'
                """,
                (room_id,),
            ).fetchone()
            joiner_identity_id = str(pending["identity_id"])
            private = room_privacy is not None and _parcel_is_private(room_privacy)
        if private and not self._private_parcel_admits(
            room_id=room_id,
            identity_id=joiner_identity_id,
        ):
            raise SprawlNodeError("parcel_excluded")
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT join_request_id, room_id, participant_id, identity_id, role_label,
                       transport_kind, visibility_policy, continuity_policy, client_context_ref,
                       request_state
                FROM room_join_requests
                WHERE room_id = ? AND join_request_id = ?
                """,
                (room_id, join_request_id),
            ).fetchone()
            if not row:
                raise SprawlNodeError("room_join_request_not_found")
            if str(row["request_state"]) != "pending":
                raise SprawlNodeError("room_join_request_not_pending")
            room_row = conn.execute(
                """
                SELECT room_id, privacy_mode, min_x, min_y, min_z, max_x, max_y, max_z
                FROM rooms
                WHERE room_id = ? AND status != 'deleted'
                """,
                (room_id,),
            ).fetchone()
            if room_row is not None and _parcel_is_private(room_row) and not private:
                raise SprawlNodeError("parcel_excluded")
            joiner_identity = self._require_identity(str(row["identity_id"]))
            if not self._room_policy_allows(
                conn,
                room_id=room_id,
                identity=joiner_identity,
                action_key="join",
            ):
                raise SprawlNodeError("parcel_excluded")
            joiner_participant_id = str(row["participant_id"])
            point = None
            spawn_reason = ""
            write_position = False
            if room_row is not None:
                bounds = _room_bounds_from_row(room_row)
                kept = self._point_kept_in_room(
                    self._position_row(conn, joiner_participant_id),
                    room_id,
                    bounds,
                )
                if kept is not None:
                    point = kept
                    spawn_reason = "saved_location_kept"
                else:
                    fresh = self._fresh_stand_point(room_id, bounds)
                    if fresh is not None:
                        point, spawn_reason = fresh
                        write_position = True
            self._connect_room_participant(
                conn,
                room_id=room_id,
                participant_id=joiner_participant_id,
                identity_id=str(row["identity_id"]),
                role_label=str(row["role_label"]),
                transport_kind=str(row["transport_kind"]),
                visibility_policy=str(row["visibility_policy"]),
                continuity_policy=str(row["continuity_policy"]),
                client_context_ref=row["client_context_ref"],
                identity_row=joiner_identity,
            )
            now = _utcnow()
            if write_position and point is not None:
                self._write_spawn_position(
                    conn,
                    participant_id=joiner_participant_id,
                    room_id=room_id,
                    point=point,
                    reason=spawn_reason,
                    now=now,
                )
            conn.execute(
                """
                UPDATE room_join_requests
                SET request_state = 'allowed',
                    decision_reason = ?,
                    decided_by_identity_id = ?,
                    decided_at = ?,
                    updated_at = ?
                WHERE room_id = ? AND join_request_id = ?
                """,
                (str(reason or ""), identity_id, now, now, room_id, join_request_id),
            )
            conn.commit()
        return {
            "join_request_id": join_request_id,
            "room_id": room_id,
            "request_state": "allowed",
            "decision_reason": str(reason or ""),
            "decided_by_identity_id": identity_id,
        }

    def deny_room_join_request(
        self,
        *,
        room_id: str,
        join_request_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        reason: str = "",
    ) -> dict[str, Any]:
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            self._require_any_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_keys=["group.admin", "room.kick"],
            )
            row = conn.execute(
                """
                SELECT request_state
                FROM room_join_requests
                WHERE room_id = ? AND join_request_id = ?
                """,
                (room_id, join_request_id),
            ).fetchone()
            if not row:
                raise SprawlNodeError("room_join_request_not_found")
            if str(row["request_state"]) != "pending":
                raise SprawlNodeError("room_join_request_not_pending")
            now = _utcnow()
            conn.execute(
                """
                UPDATE room_join_requests
                SET request_state = 'denied',
                    decision_reason = ?,
                    decided_by_identity_id = ?,
                    decided_at = ?,
                    updated_at = ?
                WHERE room_id = ? AND join_request_id = ?
                """,
                (str(reason or ""), identity_id, now, now, room_id, join_request_id),
            )
            conn.commit()
        return {
            "join_request_id": join_request_id,
            "room_id": room_id,
            "request_state": "denied",
            "decision_reason": str(reason or ""),
            "decided_by_identity_id": identity_id,
        }

    def kick_room_participant(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        target_participant_id: str,
        reason: str = "",
    ) -> None:
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            self._require_any_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_keys=["group.admin", "room.kick"],
            )
            target = conn.execute(
                """
                SELECT participant_id, identity_id, membership_state
                FROM room_participants
                WHERE room_id = ? AND participant_id = ?
                """,
                (room_id, target_participant_id),
            ).fetchone()
            if not target:
                raise SprawlNodeError("room_participant_not_found")
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            target = conn.execute(
                """
                SELECT participant_id, identity_id, membership_state
                FROM room_participants
                WHERE room_id = ? AND participant_id = ?
                """,
                (room_id, target_participant_id),
            ).fetchone()
            if not target:
                raise SprawlNodeError("room_participant_not_found")
            self._require_any_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_keys=["group.admin", "room.kick"],
            )
            conn.execute(
                """
                UPDATE room_participants
                SET membership_state = 'left', left_at = ?
                WHERE room_id = ? AND participant_id = ?
                """,
                (_utcnow(), room_id, target_participant_id),
            )
            conn.commit()

    def ban_room_identity(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        target_identity_id: str,
        target_participant_id: str | None = None,
        reason: str = "",
    ) -> dict[str, Any]:
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_identity(target_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            self._require_any_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_keys=["group.admin", "room.kick"],
            )
        with self._connect(self.paths.runtime_db) as conn:
            group_id, group_scope = self._governing_group_ref(conn)
            if not group_id:
                raise SprawlNodeError("node_governing_group_required")
            self._require_any_group_permission(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=group_scope,
                permission_keys=["group.admin", "room.kick"],
            )
            now = _utcnow()
            conn.execute(
                """
                INSERT INTO room_policy_rules (
                    room_id, action_key, target_kind, target_ref, access_mode, reason,
                    expires_at, created_by_identity_id, created_at, updated_at
                ) VALUES (?, 'join', 'identity', ?, 'deny', ?, NULL, ?, ?, ?)
                ON CONFLICT(room_id, action_key, target_kind, target_ref) DO UPDATE SET
                    access_mode = excluded.access_mode,
                    reason = excluded.reason,
                    expires_at = NULL,
                    created_by_identity_id = excluded.created_by_identity_id,
                    updated_at = excluded.updated_at
                """,
                (room_id, target_identity_id, str(reason or ""), identity_id, now, now),
            )
            if target_participant_id:
                conn.execute(
                    """
                    UPDATE room_participants
                    SET membership_state = 'left', left_at = ?
                    WHERE room_id = ? AND participant_id = ?
                    """,
                    (now, room_id, target_participant_id),
                )
            conn.execute(
                """
                UPDATE room_participants
                SET membership_state = 'left', left_at = COALESCE(left_at, ?)
                WHERE room_id = ? AND identity_id = ? AND membership_state != 'left'
                """,
                (now, room_id, target_identity_id),
            )
            conn.commit()
            return {
                "room_id": room_id,
                "target_identity_id": target_identity_id,
                "rules": self.list_room_policy_rules(room_id),
            }

    def signing_public_key(self) -> str:
        """The public half of keys/node.key. Empty when that file cannot sign.

        This is what a connection sees. It is not a publish to the registry.
        """
        try:
            key = _SNAPSHOT.load_signing_key(self.paths.keys_dir / "node.key")
        except _SNAPSHOT.SnapshotError:
            return ""
        return base64.b64encode(
            key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
        ).decode("ascii")

    def sign_silence_snapshot(
        self,
        *,
        parcel_id: str,
        challenge_id: str,
        nonce: str,
        deadline_at: str,
    ) -> dict[str, Any]:
        """Sign the published rental's stored rooms. The caller does not choose them."""
        parcel_key = str(parcel_id or "").strip()
        rooms: list[dict[str, Any]] = []
        with self._connect(self.paths.runtime_db) as conn:
            locks = [
                lock
                for lock in _RENTAL.active_locks(conn)
                if lock["parcel_id"] == parcel_key
            ]
            if len(locks) != 1:
                raise RoomStateError("rental_not_recorded")
            for room_id in locks[0]["room_ids"]:
                row = conn.execute(
                    """
                    SELECT room_id, status, wall_thickness,
                           min_x, min_y, min_z, max_x, max_y, max_z
                    FROM rooms
                    WHERE room_id = ?
                    """,
                    (room_id,),
                ).fetchone()
                if row is None or str(row["status"]) == "deleted":
                    continue
                rooms.append(
                    {
                        "room_id": row["room_id"],
                        "wall_thickness": row["wall_thickness"],
                        "min_x": row["min_x"],
                        "min_y": row["min_y"],
                        "min_z": row["min_z"],
                        "max_x": row["max_x"],
                        "max_y": row["max_y"],
                        "max_z": row["max_z"],
                    }
                )
        try:
            key = _SNAPSHOT.load_signing_key(self.paths.keys_dir / "node.key")
            return _SNAPSHOT.sign_reading(
                private_key=key,
                parcel_id=parcel_key,
                rooms=rooms,
                challenge_id=challenge_id,
                nonce=nonce,
                deadline_at=deadline_at,
            )
        except _SNAPSHOT.SnapshotError as exc:
            raise RoomStateError(exc.code) from exc

    def set_property_for_rent(
        self,
        *,
        parcel_id: str,
        room_ids: list[str],
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """Lock the walls of the named rooms. An empty room list is not a listing."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        parcel_key = str(parcel_id or "").strip()
        if not parcel_key or not isinstance(room_ids, list):
            raise RoomStateError("for_rent_invalid")
        rooms: list[str] = []
        for item in room_ids:
            room_key = str(item or "").strip()
            if room_key and room_key not in rooms:
                rooms.append(room_key)
        if not rooms:
            raise RoomStateError("for_rent_invalid")
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["room.edit"],
            )
            for room_id in rooms:
                row = conn.execute(
                    "SELECT status FROM rooms WHERE room_id = ?",
                    (room_id,),
                ).fetchone()
                if row is None or str(row["status"]) == "deleted":
                    raise RoomNotFoundError(room_id)
            try:
                stored = _FOR_RENT.replace_listing(conn, parcel_id=parcel_key, room_ids=rooms)
            except _FOR_RENT.ForRentError as exc:
                raise RoomStateError(exc.code) from exc
            self._sync_wall_locks(conn)
            conn.commit()
        return {"parcel_id": parcel_key, "room_ids": stored, "walls_locked": True}

    def clear_property_for_rent(
        self,
        *,
        parcel_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """Take the property off the market. An active rental keeps the walls locked."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        parcel_key = str(parcel_id or "").strip()
        if not parcel_key:
            raise RoomStateError("for_rent_invalid")
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["room.edit"],
            )
            try:
                cleared = _FOR_RENT.clear_listing(conn, parcel_key)
            except _FOR_RENT.ForRentError as exc:
                raise RoomStateError(exc.code) from exc
            self._sync_wall_locks(conn)
            conn.commit()
        return {"parcel_id": parcel_key, "cleared": cleared}

    def _sync_wall_locks(self, conn: sqlite3.Connection) -> None:
        rental_rooms: set[str] = set()
        for lock in _RENTAL.active_locks(conn):
            rental_rooms.update(str(room) for room in lock["room_ids"])
        _FOR_RENT.sync(conn, rental_rooms)

    def _refuse_locked_wall_object(
        self,
        conn: sqlite3.Connection,
        *,
        room_id: str | None,
        object_kind: str | None,
    ) -> None:
        if str(object_kind or "").strip().lower() != "wall":
            return
        room_key = str(room_id or "").strip()
        if not room_key:
            return
        listed = room_key in _FOR_RENT.listing_map(conn)
        rented = _RENTAL.mutation_blocked(conn, action="room.edit", room_id=room_key)
        if listed or rented:
            raise RoomStateError("walls_locked")

    def list_rooms(self) -> list[dict[str, Any]]:
        with self._connect(self.paths.runtime_db) as conn:
            self._sync_wall_locks(conn)
            conn.commit()
            rows = conn.execute(
                """
                SELECT room_id, title, purpose, status, completion_rule, retry_policy,
                       privacy_mode, chat_binding_mode, map_visibility, avatar_collision_mode,
                       entry_policy, wall_thickness, min_x, min_y, min_z, max_x, max_y, max_z,
                       boundary_settings_json, metadata_json, walls_locked, created_at, completed_at, archived_at
                FROM rooms
                WHERE status != 'deleted' AND COALESCE(purpose, '') != 'group_chat'
                ORDER BY created_at ASC
                """
            ).fetchall()
            locks = _RENTAL.active_locks(conn)
            listed = _FOR_RENT.listing_map(conn)
        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["boundary_settings"] = _normalize_boundary_settings(json.loads(item.pop("boundary_settings_json") or "{}"))
            item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
            item["walls_locked"] = bool(int(item.pop("walls_locked") or 0))
            parcel = listed.get(str(item["room_id"]))
            if parcel:
                item["for_rent"] = True
                item["for_rent_parcel_id"] = parcel
            note = _RENTAL.cover_note(locks, str(item["room_id"]))
            if note is not None:
                item.update(note)
            items.append(item)
        return items

    def list_room_adjacencies(self, room_id: str) -> list[dict[str, Any]]:
        self._require_room(room_id)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT room_id, title, entry_policy, privacy_mode, boundary_settings_json,
                       min_x, min_y, min_z, max_x, max_y, max_z, created_at
                FROM rooms
                WHERE status != 'deleted'
                ORDER BY created_at ASC
                """
            ).fetchall()
        room_rows = {str(row["room_id"]): row for row in rows}
        source_row = room_rows.get(room_id)
        if source_row is None:
            raise RoomNotFoundError(room_id)
        source_boundaries = _normalize_boundary_settings(json.loads(source_row["boundary_settings_json"] or "{}"))
        source_bounds = _room_bounds_from_row(source_row)
        items: list[dict[str, Any]] = []
        for candidate in rows:
            candidate_room_id = str(candidate["room_id"])
            if candidate_room_id == room_id:
                continue
            shared = _shared_room_boundary(source_bounds, _room_bounds_from_row(candidate))
            if shared is None:
                continue
            source_boundary_name, destination_boundary_name = shared
            destination_boundaries = _normalize_boundary_settings(json.loads(candidate["boundary_settings_json"] or "{}"))
            movement_allowed = not _parcel_is_private(candidate)
            items.append(
                {
                    "room_id": room_id,
                    "boundary_name": source_boundary_name,
                    "adjacent_room_id": candidate_room_id,
                    "adjacent_room_title": str(candidate["title"]),
                    "adjacent_boundary_name": destination_boundary_name,
                    "source_boundary_traversal_mode": str(source_boundaries[source_boundary_name]["boundary_traversal_mode"]),
                    "adjacent_boundary_traversal_mode": str(destination_boundaries[destination_boundary_name]["boundary_traversal_mode"]),
                    "adjacent_entry_policy": str(candidate["entry_policy"]),
                    "movement_allowed": movement_allowed,
                }
            )
        return items

    def _active_room_membership_row(
        self,
        conn: sqlite3.Connection,
        *,
        participant_id: str,
        identity_id: str,
    ) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT room_id, participant_id, identity_id, role_label, transport_kind,
                   visibility_policy, continuity_policy, client_context_ref
            FROM room_participants
            WHERE participant_id = ? AND identity_id = ? AND membership_state != 'left'
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (participant_id, identity_id),
        ).fetchone()

    def _portal_route_edges_for_identity(
        self,
        *,
        identity: dict[str, Any],
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for portal_item in self.list_portals():
            if str(portal_item.get("effective_activation_state") or "") != "activated":
                continue
            if not self._identity_has_portal_access(identity=identity, portal_item=portal_item):
                continue
            parts_by_side = {str(part["portal_side"]): part for part in list(portal_item.get("parts") or [])}
            part_a = parts_by_side.get("a")
            part_b = parts_by_side.get("b")
            if not part_a or not part_b:
                continue
            room_a = str(part_a.get("room_id") or "")
            room_b = str(part_b.get("room_id") or "")
            if not room_a or not room_b:
                continue
            direction_mode = str(portal_item.get("direction_mode") or "bidirectional")
            if direction_mode in {"bidirectional", "a_to_b"}:
                items.append(
                    {
                        "step_kind": "portal",
                        "source_room_id": room_a,
                        "destination_room_id": room_b,
                        "portal_pair_id": str(portal_item["portal_pair_id"]),
                        "source_portal_id": str(part_a["portal_id"]),
                        "destination_portal_id": str(part_b["portal_id"]),
                        "source_boundary_name": part_a.get("boundary_name"),
                        "destination_boundary_name": part_b.get("boundary_name"),
                    }
                )
            if direction_mode in {"bidirectional", "b_to_a"}:
                items.append(
                    {
                        "step_kind": "portal",
                        "source_room_id": room_b,
                        "destination_room_id": room_a,
                        "portal_pair_id": str(portal_item["portal_pair_id"]),
                        "source_portal_id": str(part_b["portal_id"]),
                        "destination_portal_id": str(part_a["portal_id"]),
                        "source_boundary_name": part_b.get("boundary_name"),
                        "destination_boundary_name": part_a.get("boundary_name"),
                    }
                )
        return items

    def _plan_room_route(
        self,
        *,
        source_room_id: str,
        destination_room_id: str,
        identity: dict[str, Any],
    ) -> list[dict[str, Any]] | None:
        if source_room_id == destination_room_id:
            return []
        adjacency_edges: dict[str, list[dict[str, Any]]] = {}
        for room in self.list_rooms():
            room_id = str(room["room_id"])
            adjacency_edges[room_id] = []
            for item in self.list_room_adjacencies(room_id):
                source_passable = str(item["source_boundary_traversal_mode"]) == "passable"
                destination_passable = str(item["adjacent_boundary_traversal_mode"]) == "passable"
                destination_open = str(item["adjacent_entry_policy"]) == "open"
                if item["movement_allowed"] and source_passable and (destination_open or destination_passable):
                    adjacency_edges[room_id].append(
                        {
                            "step_kind": "boundary",
                            "source_room_id": room_id,
                            "destination_room_id": str(item["adjacent_room_id"]),
                            "source_boundary_name": str(item["boundary_name"]),
                            "destination_boundary_name": str(item["adjacent_boundary_name"]),
                        }
                    )
        portal_edges = self._portal_route_edges_for_identity(identity=identity)
        for item in portal_edges:
            adjacency_edges.setdefault(str(item["source_room_id"]), []).append(item)

        queue: list[str] = [source_room_id]
        visited = {source_room_id}
        previous: dict[str, tuple[str, dict[str, Any]]] = {}
        while queue:
            current_room_id = queue.pop(0)
            for step in adjacency_edges.get(current_room_id, []):
                next_room_id = str(step["destination_room_id"])
                if next_room_id in visited:
                    continue
                visited.add(next_room_id)
                previous[next_room_id] = (current_room_id, step)
                if next_room_id == destination_room_id:
                    queue.clear()
                    break
                queue.append(next_room_id)
        if destination_room_id not in previous:
            return None
        route: list[dict[str, Any]] = []
        cursor = destination_room_id
        while cursor != source_room_id:
            prev_room_id, step = previous[cursor]
            route.append(step)
            cursor = prev_room_id
        route.reverse()
        return route

    def _execute_room_route(
        self,
        *,
        route: list[dict[str, Any]],
        participant_id: str,
        identity_id: str,
        identity: dict[str, Any],
        movement_mode: str = "walk",
        metadata: dict[str, Any] | None = None,
        suppress_active_movement_cancel: bool = False,
    ) -> None:
        normalized_movement_mode = _normalize_movement_mode(movement_mode)
        for step in route:
            if str(step["step_kind"]) == "portal":
                self._traverse_portal_part_internal(
                    portal_id=str(step["source_portal_id"]),
                    identity_id=identity_id,
                    participant_id=participant_id,
                    identity=identity,
                    require_auth=False,
                )
                continue
            destination_room_id = str(step["destination_room_id"])
            destination_boundary_name = str(step.get("destination_boundary_name") or "")
            with self._connect(self.paths.runtime_db) as conn:
                destination_row = conn.execute(
                    """
                    SELECT min_x, min_y, min_z, max_x, max_y, max_z
                    FROM rooms
                    WHERE room_id = ? AND status != 'deleted'
                    """,
                    (destination_room_id,),
                ).fetchone()
            if not destination_row:
                raise RoomStateError("route_destination_unavailable")
            destination_position = _portal_boundary_entry_position(
                _room_bounds_from_row(destination_row),
                boundary_name=destination_boundary_name or None,
            )
            current_metadata = dict(metadata or {})
            current_metadata.setdefault("goto_step_kind", "boundary")
            current_metadata["goto_route_destination_room_id"] = destination_room_id
            self._set_participant_position_internal(
                room_id=str(step["source_room_id"]),
                participant_id=participant_id,
                identity_id=identity_id,
                x=destination_position[0],
                y=destination_position[1],
                z=destination_position[2],
                movement_mode=normalized_movement_mode,
                metadata=current_metadata,
                require_auth=False,
                suppress_active_movement_cancel=suppress_active_movement_cancel,
            )

    def _plan_route_preview(
        self,
        *,
        source_room_id: str,
        source_position: tuple[float, float, float],
        destination_room_id: str,
        destination_position: tuple[float, float, float],
        route: list[dict[str, Any]],
        identity_id: str,
        movement_mode: str,
    ) -> dict[str, Any]:
        normalized_movement_mode = _normalize_movement_mode(movement_mode)
        speed_limit_mps = self._effective_movement_speed_limit(
            identity_id=identity_id,
            movement_mode=normalized_movement_mode,
        )
        room_ids = {source_room_id, destination_room_id}
        for step in route:
            room_ids.add(str(step["source_room_id"]))
            room_ids.add(str(step["destination_room_id"]))
        placeholders = ", ".join("?" for _ in sorted(room_ids))
        with self._connect(self.paths.runtime_db) as conn:
            room_rows = conn.execute(
                f"""
                SELECT room_id, min_x, min_y, min_z, max_x, max_y, max_z
                FROM rooms
                WHERE room_id IN ({placeholders}) AND status != 'deleted'
                """,
                tuple(sorted(room_ids)),
            ).fetchall()
        bounds_by_room = {str(row["room_id"]): _room_bounds_from_row(row) for row in room_rows}

        current_point = source_position
        steps: list[dict[str, Any]] = []
        total_distance_m = 0.0
        for index, step in enumerate(route, start=1):
            step_kind = str(step["step_kind"])
            if step_kind == "boundary":
                destination_bounds = bounds_by_room[str(step["destination_room_id"])]
                entry_position = _portal_boundary_entry_position(
                    destination_bounds,
                    boundary_name=str(step.get("destination_boundary_name") or "") or None,
                )
                step_distance_m = _distance3(current_point, entry_position)
                total_distance_m += step_distance_m
                steps.append(
                    {
                        "step_index": index,
                        "step_kind": "boundary",
                        "source_room_id": str(step["source_room_id"]),
                        "destination_room_id": str(step["destination_room_id"]),
                        "source_boundary_name": str(step.get("source_boundary_name") or ""),
                        "destination_boundary_name": str(step.get("destination_boundary_name") or ""),
                        "entry_position": {
                            "x": entry_position[0],
                            "y": entry_position[1],
                            "z": entry_position[2],
                        },
                        "step_distance_m": step_distance_m,
                    }
                )
                current_point = entry_position
                continue

            source_bounds = bounds_by_room[str(step["source_room_id"])]
            destination_bounds = bounds_by_room[str(step["destination_room_id"])]
            source_entry = _portal_boundary_entry_position(
                source_bounds,
                boundary_name=str(step.get("source_boundary_name") or "") or None,
            )
            destination_entry = _portal_boundary_entry_position(
                destination_bounds,
                boundary_name=str(step.get("destination_boundary_name") or "") or None,
            )
            step_distance_m = _distance3(current_point, source_entry)
            total_distance_m += step_distance_m
            steps.append(
                {
                    "step_index": index,
                    "step_kind": "portal",
                    "source_room_id": str(step["source_room_id"]),
                    "destination_room_id": str(step["destination_room_id"]),
                    "portal_pair_id": str(step["portal_pair_id"]),
                    "source_portal_id": str(step["source_portal_id"]),
                    "destination_portal_id": str(step["destination_portal_id"]),
                    "source_boundary_name": str(step.get("source_boundary_name") or ""),
                    "destination_boundary_name": str(step.get("destination_boundary_name") or ""),
                    "source_entry_position": {
                        "x": source_entry[0],
                        "y": source_entry[1],
                        "z": source_entry[2],
                    },
                    "destination_entry_position": {
                        "x": destination_entry[0],
                        "y": destination_entry[1],
                        "z": destination_entry[2],
                    },
                    "step_distance_m": step_distance_m,
                }
            )
            current_point = destination_entry

        final_leg_distance_m = _distance3(current_point, destination_position)
        total_distance_m += final_leg_distance_m
        return {
            "movement_mode": normalized_movement_mode,
            "speed_limit_mps": speed_limit_mps,
            "source_room_id": source_room_id,
            "destination_room_id": destination_room_id,
            "route_length": len(route),
            "estimated_distance_m": total_distance_m,
            "estimated_duration_seconds": total_distance_m / speed_limit_mps if speed_limit_mps > 0 else 0.0,
            "final_leg_distance_m": final_leg_distance_m,
            "steps": steps,
            "destination_position": {
                "x": destination_position[0],
                "y": destination_position[1],
                "z": destination_position[2],
            },
        }

    def _active_participant_state(
        self,
        *,
        participant_id: str,
        identity_id: str,
    ) -> tuple[str, tuple[float, float, float]]:
        with self._connect(self.paths.runtime_db) as conn:
            membership = self._active_room_membership_row(
                conn,
                participant_id=participant_id,
                identity_id=identity_id,
            )
            if not membership:
                raise RoomStateError("participant_not_connected")
            room_id = str(membership["room_id"])
            position_row = conn.execute(
                """
                SELECT x, y, z
                FROM spatial_positions
                WHERE entity_kind = 'participant' AND entity_id = ?
                """,
                (participant_id,),
            ).fetchone()
            if position_row:
                return (
                    room_id,
                    (float(position_row["x"]), float(position_row["y"]), float(position_row["z"])),
                )
            room_row = conn.execute(
                """
                SELECT min_x, min_y, min_z, max_x, max_y, max_z
                FROM rooms
                WHERE room_id = ? AND status != 'deleted'
                """,
                (room_id,),
            ).fetchone()
        if not room_row:
            raise RoomNotFoundError(room_id)
        return room_id, _room_center(_room_bounds_from_row(room_row))

    def _list_portal_room_ids(
        self,
        conn: sqlite3.Connection,
        *,
        portal_pair_id: str,
    ) -> list[str]:
        rows = conn.execute(
            """
            SELECT DISTINCT room_id
            FROM portal_parts
            WHERE portal_pair_id = ? AND room_id IS NOT NULL
            ORDER BY room_id ASC
            """,
            (portal_pair_id,),
        ).fetchall()
        return [str(row["room_id"]) for row in rows if row["room_id"]]

    def _load_portal_item(
        self,
        conn: sqlite3.Connection,
        *,
        portal_pair_id: str,
        allow_deleted: bool = False,
    ) -> dict[str, Any]:
        pair_row = conn.execute(
            """
            SELECT portal_pair_id, created_by_identity_id, status, shape_type, shape_payload_json,
                   shape_symmetry_mode, direction_mode, visibility_mode, metadata_json,
                   created_at, updated_at
            FROM portal_pairs
            WHERE portal_pair_id = ?
            """,
            (portal_pair_id,),
        ).fetchone()
        if not pair_row:
            raise SprawlNodeError(f"unknown_portal_pair:{portal_pair_id}")
        if str(pair_row["status"]) == "deleted" and not allow_deleted:
            raise SprawlNodeError("portal_deleted")
        part_rows = conn.execute(
            """
            SELECT portal_id, portal_pair_id, portal_side, holder_identity_id, room_id, boundary_name,
                   anchoring_mode, anchor_payload_json, open_state, activation_state, access_mode,
                   allowed_owner_subjects_json, allowed_group_subjects_json, allowed_identity_subjects_json,
                   cooldown_seconds, capacity_mode, capacity_limit, discoverability_mode, fee_mode,
                   fee_terms_json, display_label_override, metadata_json, placed_at, updated_at
            FROM portal_parts
            WHERE portal_pair_id = ?
            ORDER BY portal_side ASC
            """,
            (portal_pair_id,),
        ).fetchall()
        room_ids = sorted({str(row["room_id"]) for row in part_rows if row["room_id"]})
        room_titles: dict[str, str] = {}
        if room_ids:
            placeholders = ",".join("?" for _ in room_ids)
            room_rows = conn.execute(
                f"SELECT room_id, title FROM rooms WHERE room_id IN ({placeholders})",
                tuple(room_ids),
            ).fetchall()
            room_titles = {str(row["room_id"]): str(row["title"]) for row in room_rows}
        return self._build_portal_item(
            pair_row=pair_row,
            part_rows=list(part_rows),
            room_titles=room_titles,
        )

    def _identity_has_portal_access(
        self,
        *,
        identity: dict[str, Any],
        portal_item: dict[str, Any],
    ) -> bool:
        if str(portal_item["effective_access_mode"]) == "all":
            return True
        identity_id = str(identity["identity_id"])
        if identity_id in set(portal_item.get("effective_allowed_owner_subjects") or []):
            return True
        if identity_id in set(portal_item.get("effective_allowed_identity_subjects") or []):
            return True
        allowed_groups = set(str(item) for item in (portal_item.get("effective_allowed_group_subjects") or []))
        if allowed_groups:
            owned_groups = set(self._identity_metadata_values(identity, "groups"))
            if owned_groups.intersection(allowed_groups):
                return True
        return False

    def _record_portal_traversal_event(
        self,
        *,
        conn: sqlite3.Connection,
        portal_pair_id: str,
        portal_id: str,
        source_room_id: str | None,
        destination_room_id: str | None,
        participant_id: str,
        identity_id: str,
        outcome: str,
        failure_reason: str = "",
        fee_mode: str = "",
        fee_amount: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        event_id = _uuid()
        conn.execute(
            """
            INSERT INTO portal_traversal_events (
                event_id, portal_pair_id, portal_id, source_room_id, destination_room_id,
                participant_id, identity_id, outcome, failure_reason, fee_mode,
                fee_amount, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                portal_pair_id,
                portal_id,
                source_room_id,
                destination_room_id,
                participant_id,
                identity_id,
                outcome,
                failure_reason,
                fee_mode,
                fee_amount,
                json.dumps(metadata or {}, sort_keys=True),
                _utcnow(),
            ),
        )
        return event_id

    def list_portals(self) -> list[dict[str, Any]]:
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT portal_pair_id
                FROM portal_pairs
                WHERE status != 'deleted'
                ORDER BY created_at ASC
                """
            ).fetchall()
            return [
                self._load_portal_item(conn, portal_pair_id=str(row["portal_pair_id"]))
                for row in rows
            ]

    def list_portal_parts(self, portal_pair_id: str) -> list[dict[str, Any]]:
        with self._connect(self.paths.runtime_db) as conn:
            item = self._load_portal_item(conn, portal_pair_id=portal_pair_id)
            return list(item["parts"])

    def list_portal_traversal_events(self, portal_pair_id: str) -> list[dict[str, Any]]:
        with self._connect(self.paths.runtime_db) as conn:
            self._require_portal_pair_row(conn, portal_pair_id=portal_pair_id)
            rows = conn.execute(
                """
                SELECT event_id, portal_pair_id, portal_id, source_room_id, destination_room_id,
                       participant_id, identity_id, outcome, failure_reason, fee_mode,
                       fee_amount, metadata_json, created_at
                FROM portal_traversal_events
                WHERE portal_pair_id = ?
                ORDER BY created_at ASC
                """,
                (portal_pair_id,),
            ).fetchall()
        return [
            {
                "event_id": str(row["event_id"]),
                "portal_pair_id": str(row["portal_pair_id"]),
                "portal_id": str(row["portal_id"]),
                "source_room_id": str(row["source_room_id"]) if row["source_room_id"] else None,
                "destination_room_id": str(row["destination_room_id"]) if row["destination_room_id"] else None,
                "participant_id": str(row["participant_id"]),
                "identity_id": str(row["identity_id"]),
                "outcome": str(row["outcome"]),
                "failure_reason": str(row["failure_reason"]),
                "fee_mode": str(row["fee_mode"]),
                "fee_amount": str(row["fee_amount"]),
                "metadata": json.loads(row["metadata_json"] or "{}"),
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]

    def create_portal(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        shape_type: str = "rectangle",
        shape_payload: dict[str, Any] | None = None,
        shape_symmetry_mode: str = "matched",
        direction_mode: str = "bidirectional",
        visibility_mode: str = "access_controlled",
        open_state: str = "open",
        activation_state: str = "activated",
        access_mode: str = "all",
        allowed_owner_subjects: list[str] | None = None,
        allowed_group_subjects: list[str] | None = None,
        allowed_identity_subjects: list[str] | None = None,
        cooldown_seconds: float = 0.0,
        capacity_mode: str = "unlimited",
        capacity_limit: int | None = None,
        discoverability_mode: str = "visible_on_map",
        anchoring_mode: str = "free_standing",
        fee_mode: str = "none",
        fee_terms: dict[str, Any] | None = None,
        source_display_label_override: str = "",
        destination_display_label_override: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        pair_values = self._normalize_portal_pair_values(
            shape_type=shape_type,
            shape_payload=shape_payload,
            shape_symmetry_mode=shape_symmetry_mode,
            direction_mode=direction_mode,
            visibility_mode=visibility_mode,
            metadata=metadata,
        )
        source_values = self._normalize_portal_part_values(
            open_state=open_state,
            activation_state=activation_state,
            access_mode=access_mode,
            allowed_owner_subjects=allowed_owner_subjects,
            allowed_group_subjects=allowed_group_subjects,
            allowed_identity_subjects=allowed_identity_subjects,
            cooldown_seconds=cooldown_seconds,
            capacity_mode=capacity_mode,
            capacity_limit=capacity_limit,
            discoverability_mode=discoverability_mode,
            anchoring_mode=anchoring_mode,
            fee_mode=fee_mode,
            fee_terms=fee_terms,
            display_label_override=source_display_label_override,
        )
        destination_values = self._normalize_portal_part_values(
            open_state=open_state,
            activation_state=activation_state,
            access_mode=access_mode,
            allowed_owner_subjects=allowed_owner_subjects,
            allowed_group_subjects=allowed_group_subjects,
            allowed_identity_subjects=allowed_identity_subjects,
            cooldown_seconds=cooldown_seconds,
            capacity_mode=capacity_mode,
            capacity_limit=capacity_limit,
            discoverability_mode=discoverability_mode,
            anchoring_mode=anchoring_mode,
            fee_mode=fee_mode,
            fee_terms=fee_terms,
            display_label_override=destination_display_label_override,
        )
        portal_pair_id = _uuid()
        source_portal_id = _uuid()
        destination_portal_id = _uuid()
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["portal.create"],
            )
            conn.execute(
                """
                INSERT INTO portal_pairs (
                    portal_pair_id, created_by_identity_id, status, shape_type, shape_payload_json,
                    shape_symmetry_mode, direction_mode, visibility_mode, metadata_json, created_at, updated_at
                ) VALUES (?, ?, 'active', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    portal_pair_id,
                    identity_id,
                    pair_values["shape_type"],
                    json.dumps(pair_values["shape_payload"], sort_keys=True),
                    pair_values["shape_symmetry_mode"],
                    pair_values["direction_mode"],
                    pair_values["visibility_mode"],
                    json.dumps(pair_values["metadata"], sort_keys=True),
                    now,
                    now,
                ),
            )
            for portal_id, portal_side, values in (
                (source_portal_id, "a", source_values),
                (destination_portal_id, "b", destination_values),
            ):
                conn.execute(
                    """
                    INSERT INTO portal_parts (
                        portal_id, portal_pair_id, portal_side, holder_identity_id, room_id, boundary_name,
                        anchoring_mode, anchor_payload_json, open_state, activation_state, access_mode,
                        allowed_owner_subjects_json, allowed_group_subjects_json, allowed_identity_subjects_json,
                        cooldown_seconds, capacity_mode, capacity_limit, discoverability_mode, fee_mode,
                        fee_terms_json, display_label_override, metadata_json, placed_at, updated_at
                    ) VALUES (?, ?, ?, ?, NULL, NULL, ?, '{}', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', NULL, ?)
                    """,
                    (
                        portal_id,
                        portal_pair_id,
                        portal_side,
                        identity_id,
                        values["anchoring_mode"],
                        values["open_state"],
                        values["activation_state"],
                        values["access_mode"],
                        json.dumps(values["allowed_owner_subjects"], sort_keys=True),
                        json.dumps(values["allowed_group_subjects"], sort_keys=True),
                        json.dumps(values["allowed_identity_subjects"], sort_keys=True),
                        values["cooldown_seconds"],
                        values["capacity_mode"],
                        values["capacity_limit"],
                        values["discoverability_mode"],
                        values["fee_mode"],
                        json.dumps(values["fee_terms"], sort_keys=True),
                        values["display_label_override"],
                        now,
                    ),
                )
            conn.commit()
            return self._load_portal_item(conn, portal_pair_id=portal_pair_id)

    def update_portal(
        self,
        *,
        portal_pair_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        shape_type: str | None = None,
        shape_payload: dict[str, Any] | None = None,
        shape_symmetry_mode: str | None = None,
        direction_mode: str | None = None,
        visibility_mode: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["portal.edit"],
            )
            row = self._require_portal_pair_row(conn, portal_pair_id=portal_pair_id)
            pair_values = self._normalize_portal_pair_values(
                shape_type=str(row["shape_type"] if shape_type is None else shape_type),
                shape_payload=json.loads(row["shape_payload_json"] or "{}") if shape_payload is None else shape_payload,
                shape_symmetry_mode=(
                    str(row["shape_symmetry_mode"] if shape_symmetry_mode is None else shape_symmetry_mode)
                ),
                direction_mode=str(row["direction_mode"] if direction_mode is None else direction_mode),
                visibility_mode=str(row["visibility_mode"] if visibility_mode is None else visibility_mode),
                metadata=json.loads(row["metadata_json"] or "{}") if metadata is None else metadata,
            )
            conn.execute(
                """
                UPDATE portal_pairs
                SET shape_type = ?, shape_payload_json = ?, shape_symmetry_mode = ?, direction_mode = ?,
                    visibility_mode = ?, metadata_json = ?, updated_at = ?
                WHERE portal_pair_id = ?
                """,
                (
                    pair_values["shape_type"],
                    json.dumps(pair_values["shape_payload"], sort_keys=True),
                    pair_values["shape_symmetry_mode"],
                    pair_values["direction_mode"],
                    pair_values["visibility_mode"],
                    json.dumps(pair_values["metadata"], sort_keys=True),
                    _utcnow(),
                    portal_pair_id,
                ),
            )
            conn.commit()
            item = self._load_portal_item(conn, portal_pair_id=portal_pair_id)
            room_ids = self._list_portal_room_ids(conn, portal_pair_id=portal_pair_id)
        for room_id in room_ids:
            self._emit_portal_topology_event(
                room_id=room_id,
                event_kind="portal.updated",
                payload=item,
            )
        return item

    def update_portal_part(
        self,
        *,
        portal_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        open_state: str | None = None,
        activation_state: str | None = None,
        access_mode: str | None = None,
        allowed_owner_subjects: list[str] | None = None,
        allowed_group_subjects: list[str] | None = None,
        allowed_identity_subjects: list[str] | None = None,
        cooldown_seconds: float | None = None,
        capacity_mode: str | None = None,
        capacity_limit: int | None = None,
        discoverability_mode: str | None = None,
        anchoring_mode: str | None = None,
        fee_mode: str | None = None,
        fee_terms: dict[str, Any] | None = None,
        display_label_override: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._require_portal_part_row(conn, portal_id=portal_id)
            if identity_id != str(row["holder_identity_id"]):
                self._require_node_governing_group_permission(
                    conn,
                    identity_id=identity_id,
                    permission_keys=["portal.edit"],
                )
            part_values = self._normalize_portal_part_values(
                open_state=str(row["open_state"] if open_state is None else open_state),
                activation_state=str(row["activation_state"] if activation_state is None else activation_state),
                access_mode=str(row["access_mode"] if access_mode is None else access_mode),
                allowed_owner_subjects=(
                    json.loads(row["allowed_owner_subjects_json"] or "[]")
                    if allowed_owner_subjects is None
                    else allowed_owner_subjects
                ),
                allowed_group_subjects=(
                    json.loads(row["allowed_group_subjects_json"] or "[]")
                    if allowed_group_subjects is None
                    else allowed_group_subjects
                ),
                allowed_identity_subjects=(
                    json.loads(row["allowed_identity_subjects_json"] or "[]")
                    if allowed_identity_subjects is None
                    else allowed_identity_subjects
                ),
                cooldown_seconds=float(row["cooldown_seconds"] if cooldown_seconds is None else cooldown_seconds),
                capacity_mode=str(row["capacity_mode"] if capacity_mode is None else capacity_mode),
                capacity_limit=(
                    int(row["capacity_limit"]) if capacity_limit is None and row["capacity_limit"] is not None else capacity_limit
                ),
                discoverability_mode=(
                    str(row["discoverability_mode"] if discoverability_mode is None else discoverability_mode)
                ),
                anchoring_mode=str(row["anchoring_mode"] if anchoring_mode is None else anchoring_mode),
                fee_mode=str(row["fee_mode"] if fee_mode is None else fee_mode),
                fee_terms=json.loads(row["fee_terms_json"] or "{}") if fee_terms is None else fee_terms,
                display_label_override=(
                    str(row["display_label_override"] if display_label_override is None else display_label_override)
                ),
                metadata=json.loads(row["metadata_json"] or "{}") if metadata is None else metadata,
            )
            conn.execute(
                """
                UPDATE portal_parts
                SET anchoring_mode = ?, open_state = ?, activation_state = ?, access_mode = ?,
                    allowed_owner_subjects_json = ?, allowed_group_subjects_json = ?,
                    allowed_identity_subjects_json = ?, cooldown_seconds = ?, capacity_mode = ?,
                    capacity_limit = ?, discoverability_mode = ?, fee_mode = ?, fee_terms_json = ?,
                    display_label_override = ?, metadata_json = ?, updated_at = ?
                WHERE portal_id = ?
                """,
                (
                    part_values["anchoring_mode"],
                    part_values["open_state"],
                    part_values["activation_state"],
                    part_values["access_mode"],
                    json.dumps(part_values["allowed_owner_subjects"], sort_keys=True),
                    json.dumps(part_values["allowed_group_subjects"], sort_keys=True),
                    json.dumps(part_values["allowed_identity_subjects"], sort_keys=True),
                    part_values["cooldown_seconds"],
                    part_values["capacity_mode"],
                    part_values["capacity_limit"],
                    part_values["discoverability_mode"],
                    part_values["fee_mode"],
                    json.dumps(part_values["fee_terms"], sort_keys=True),
                    part_values["display_label_override"],
                    json.dumps(part_values["metadata"], sort_keys=True),
                    _utcnow(),
                    portal_id,
                ),
            )
            conn.execute(
                "UPDATE portal_pairs SET updated_at = ? WHERE portal_pair_id = ?",
                (_utcnow(), str(row["portal_pair_id"])),
            )
            conn.commit()
            item = self._load_portal_item(conn, portal_pair_id=str(row["portal_pair_id"]))
            room_ids = self._list_portal_room_ids(conn, portal_pair_id=str(row["portal_pair_id"]))
        for room_id in room_ids:
            self._emit_portal_topology_event(
                room_id=room_id,
                event_kind="portal.updated",
                payload=item,
            )
        return item

    def place_portal_part(
        self,
        *,
        portal_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        room_id: str,
        boundary_name: str | None = None,
        anchoring_mode: str | None = None,
        anchor_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        self._require_room(room_id)
        if boundary_name is not None and str(boundary_name).strip().lower() not in ROOM_BOUNDARY_NAMES:
            raise SprawlNodeError(f"invalid_boundary_name:{boundary_name}")
        normalized_anchor_payload = _normalize_portal_payload_dict(
            anchor_payload,
            error_prefix="invalid_portal_anchor_payload",
        )
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["room.edit"],
            )
            row = self._require_portal_part_row(conn, portal_id=portal_id)
            if identity_id != str(row["holder_identity_id"]):
                self._require_node_governing_group_permission(
                    conn,
                    identity_id=identity_id,
                    permission_keys=["portal.edit"],
                )
            normalized_anchoring_mode = _normalize_room_mode(
                str(row["anchoring_mode"] if anchoring_mode is None else anchoring_mode),
                allowed=PORTAL_ANCHORING_MODES,
                error_prefix="invalid_portal_anchoring_mode",
            )
            old_room_id = str(row["room_id"]) if row["room_id"] else None
            conn.execute(
                """
                UPDATE portal_parts
                SET room_id = ?, boundary_name = ?, anchoring_mode = ?, anchor_payload_json = ?,
                    placed_at = COALESCE(placed_at, ?), updated_at = ?
                WHERE portal_id = ?
                """,
                (
                    room_id,
                    str(boundary_name).strip().lower() if boundary_name else None,
                    normalized_anchoring_mode,
                    json.dumps(normalized_anchor_payload, sort_keys=True),
                    _utcnow(),
                    _utcnow(),
                    portal_id,
                ),
            )
            conn.execute(
                "UPDATE portal_pairs SET updated_at = ? WHERE portal_pair_id = ?",
                (_utcnow(), str(row["portal_pair_id"])),
            )
            conn.commit()
            portal_pair_id = str(row["portal_pair_id"])
            item = self._load_portal_item(conn, portal_pair_id=portal_pair_id)
            room_ids = self._list_portal_room_ids(conn, portal_pair_id=portal_pair_id)
        if old_room_id and old_room_id != room_id:
            self._emit_portal_topology_event(
                room_id=old_room_id,
                event_kind="portal.unplaced",
                payload=item,
            )
        event_kind = "portal.updated" if old_room_id == room_id else "portal.placed"
        self._emit_portal_topology_event(
            room_id=room_id,
            event_kind=event_kind,
            payload=item,
        )
        for current_room_id in room_ids:
            if current_room_id in {room_id, old_room_id}:
                continue
            self._emit_portal_topology_event(
                room_id=current_room_id,
                event_kind="portal.updated",
                payload=item,
            )
        return item

    def unplace_portal_part(
        self,
        *,
        portal_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._require_portal_part_row(conn, portal_id=portal_id)
            old_room_id = str(row["room_id"]) if row["room_id"] else None
            if old_room_id:
                self._require_node_governing_group_permission(
                    conn,
                    identity_id=identity_id,
                    permission_keys=["room.edit"],
                )
            if identity_id != str(row["holder_identity_id"]):
                self._require_node_governing_group_permission(
                    conn,
                    identity_id=identity_id,
                    permission_keys=["portal.edit"],
                )
            conn.execute(
                """
                UPDATE portal_parts
                SET room_id = NULL, boundary_name = NULL, anchor_payload_json = '{}', updated_at = ?
                WHERE portal_id = ?
                """,
                (_utcnow(), portal_id),
            )
            conn.execute(
                "UPDATE portal_pairs SET updated_at = ? WHERE portal_pair_id = ?",
                (_utcnow(), str(row["portal_pair_id"])),
            )
            conn.commit()
            portal_pair_id = str(row["portal_pair_id"])
            item = self._load_portal_item(conn, portal_pair_id=portal_pair_id)
            room_ids = self._list_portal_room_ids(conn, portal_pair_id=portal_pair_id)
        if old_room_id:
            self._emit_portal_topology_event(
                room_id=old_room_id,
                event_kind="portal.unplaced",
                payload=item,
            )
        for current_room_id in room_ids:
            self._emit_portal_topology_event(
                room_id=current_room_id,
                event_kind="portal.updated",
                payload=item,
            )
        return item

    def _traverse_portal_part_internal(
        self,
        *,
        portal_id: str,
        identity_id: str,
        participant_id: str,
        identity: dict[str, Any] | None = None,
        auth_proof: str | None = None,
        require_auth: bool = True,
        fee_signature: object = None,
    ) -> dict[str, Any]:
        identity_row = identity or self._get_identity_record(identity_id)
        if require_auth:
            self._require_auth(
                str(auth_proof or ""),
                participant_id=participant_id,
                identity_id=identity_id,
                require_participant_binding=True,
            )
        with self._connect(self.paths.runtime_db) as conn:
            part_row = self._require_portal_part_row(conn, portal_id=portal_id)
            portal_item = self._load_portal_item(conn, portal_pair_id=str(part_row["portal_pair_id"]))
            source_part = next(item for item in portal_item["parts"] if item["portal_id"] == portal_id)
            destination_part = next(item for item in portal_item["parts"] if item["portal_id"] != portal_id)
            source_room_id = str(source_part["room_id"] or "")
            self._require_unfrozen(conn, source_room_id, identity_id)
            destination_room_id = str(destination_part["room_id"] or "")
            source_boundary_name = str(source_part["boundary_name"] or "")
            destination_boundary_name = str(destination_part["boundary_name"] or "")
            if str(portal_item["effective_activation_state"]) != "activated":
                fail_state = str(portal_item.get("effective_fail_state") or "deactivated")
                self._record_portal_traversal_event(
                    conn=conn,
                    portal_pair_id=str(part_row["portal_pair_id"]),
                    portal_id=portal_id,
                    source_room_id=source_room_id or None,
                    destination_room_id=destination_room_id or None,
                    participant_id=participant_id,
                    identity_id=identity_id,
                    outcome="denied",
                    failure_reason=f"not_traversable:{fail_state}",
                )
                conn.commit()
                raise RoomStateError(f"portal_not_traversable:{fail_state}")
            if not self._identity_has_portal_access(identity=identity_row, portal_item=portal_item):
                self._record_portal_traversal_event(
                    conn=conn,
                    portal_pair_id=str(part_row["portal_pair_id"]),
                    portal_id=portal_id,
                    source_room_id=source_room_id or None,
                    destination_room_id=destination_room_id or None,
                    participant_id=participant_id,
                    identity_id=identity_id,
                    outcome="denied",
                    failure_reason="access_denied",
                )
                conn.commit()
                raise RoomStateError("portal_access_denied")
            if not source_room_id or not destination_room_id:
                self._record_portal_traversal_event(
                    conn=conn,
                    portal_pair_id=str(part_row["portal_pair_id"]),
                    portal_id=portal_id,
                    source_room_id=source_room_id or None,
                    destination_room_id=destination_room_id or None,
                    participant_id=participant_id,
                    identity_id=identity_id,
                    outcome="denied",
                    failure_reason="unpaired",
                )
                conn.commit()
                raise RoomStateError("portal_not_traversable:unpaired")
            membership = conn.execute(
                """
                SELECT room_id, participant_id, identity_id, role_label, transport_kind,
                       visibility_policy, continuity_policy, client_context_ref
                FROM room_participants
                WHERE room_id = ? AND participant_id = ? AND identity_id = ? AND membership_state != 'left'
                """,
                (source_room_id, participant_id, identity_id),
            ).fetchone()
            if not membership:
                self._record_portal_traversal_event(
                    conn=conn,
                    portal_pair_id=str(part_row["portal_pair_id"]),
                    portal_id=portal_id,
                    source_room_id=source_room_id,
                    destination_room_id=destination_room_id,
                    participant_id=participant_id,
                    identity_id=identity_id,
                    outcome="denied",
                    failure_reason="participant_not_connected",
                )
                conn.commit()
                raise RoomStateError("participant_not_connected")

            cooldown_seconds = float(portal_item.get("effective_cooldown_seconds") or 0.0)
            if cooldown_seconds > 0:
                latest_success = conn.execute(
                    """
                    SELECT created_at
                    FROM portal_traversal_events
                    WHERE portal_pair_id = ? AND identity_id = ? AND outcome = 'success'
                    ORDER BY created_at DESC
                    LIMIT 1
                    """,
                    (str(part_row["portal_pair_id"]), identity_id),
                ).fetchone()
                if latest_success:
                    elapsed = datetime.now(UTC) - _parse_utc(str(latest_success["created_at"]))
                    if elapsed.total_seconds() < cooldown_seconds:
                        self._record_portal_traversal_event(
                            conn=conn,
                            portal_pair_id=str(part_row["portal_pair_id"]),
                            portal_id=portal_id,
                            source_room_id=source_room_id,
                            destination_room_id=destination_room_id,
                            participant_id=participant_id,
                            identity_id=identity_id,
                            outcome="denied",
                            failure_reason="cooldown_active",
                            metadata={"cooldown_seconds": cooldown_seconds},
                        )
                        conn.commit()
                        raise RoomStateError("portal_cooldown_active")

            destination_room = conn.execute(
                """
                SELECT room_id, privacy_mode, min_x, min_y, min_z, max_x, max_y, max_z
                FROM rooms
                WHERE room_id = ? AND status != 'deleted'
                """,
                (destination_room_id,),
            ).fetchone()
            if not destination_room:
                self._record_portal_traversal_event(
                    conn=conn,
                    portal_pair_id=str(part_row["portal_pair_id"]),
                    portal_id=portal_id,
                    source_room_id=source_room_id,
                    destination_room_id=destination_room_id,
                    participant_id=participant_id,
                    identity_id=identity_id,
                    outcome="denied",
                    failure_reason="destination_unavailable",
                )
                conn.commit()
                raise RoomStateError("portal_not_traversable:destination_unavailable")
            private_blocked = False
            if _parcel_is_private(destination_room):
                # No write may go above this commit.
                conn.commit()
                private_blocked = not self._private_parcel_admits(
                    room_id=destination_room_id,
                    identity_id=identity_id,
                )
            if private_blocked or not self._room_policy_allows(
                conn,
                room_id=destination_room_id,
                identity=identity_row,
                action_key="join",
            ):
                self._record_portal_traversal_event(
                    conn=conn,
                    portal_pair_id=str(part_row["portal_pair_id"]),
                    portal_id=portal_id,
                    source_room_id=source_room_id,
                    destination_room_id=destination_room_id,
                    participant_id=participant_id,
                    identity_id=identity_id,
                    outcome="denied",
                    failure_reason="parcel_excluded",
                )
                conn.commit()
                raise RoomStateError("parcel_excluded")
            capacity_mode = str(portal_item.get("effective_capacity_mode") or "unlimited")
            capacity_limit = portal_item.get("effective_capacity_limit")
            if capacity_mode != "unlimited":
                destination_count = int(
                    conn.execute(
                        """
                        SELECT COUNT(*)
                        FROM room_participants
                        WHERE room_id = ? AND membership_state != 'left'
                        """,
                        (destination_room_id,),
                    ).fetchone()[0]
                )
                if capacity_mode == "single_file":
                    limit = 1
                else:
                    limit = int(capacity_limit or 0)
                if destination_count >= limit:
                    self._record_portal_traversal_event(
                        conn=conn,
                        portal_pair_id=str(part_row["portal_pair_id"]),
                        portal_id=portal_id,
                        source_room_id=source_room_id,
                        destination_room_id=destination_room_id,
                        participant_id=participant_id,
                        identity_id=identity_id,
                        outcome="denied",
                        failure_reason="capacity_reached",
                        metadata={"capacity_mode": capacity_mode, "capacity_limit": limit},
                    )
                    conn.commit()
                    raise RoomStateError("portal_capacity_reached")
            destination_bounds = (
                float(destination_room["min_x"]),
                float(destination_room["min_y"]),
                float(destination_room["min_z"]),
                float(destination_room["max_x"]),
                float(destination_room["max_y"]),
                float(destination_room["max_z"]),
            )
            destination_position = _portal_boundary_entry_position(
                destination_bounds,
                boundary_name=destination_boundary_name or None,
            )
            import sprawl_seen_fee as seen_fee
            from sprawl_portal_entry_fee import PortalEntryFeeError, check_portal_entry_fee

            try:
                entry_fee = check_portal_entry_fee(
                    parts=portal_item["parts"],
                    stored=seen_fee.lookup(conn, fee_signature),
                    fee_signature=fee_signature,
                )
            except PortalEntryFeeError as exc:
                self._record_portal_traversal_event(
                    conn=conn,
                    portal_pair_id=str(part_row["portal_pair_id"]),
                    portal_id=portal_id,
                    source_room_id=source_room_id,
                    destination_room_id=destination_room_id,
                    participant_id=participant_id,
                    identity_id=identity_id,
                    outcome="denied",
                    failure_reason=exc.code,
                )
                conn.commit()
                raise RoomStateError(exc.code) from exc

            conn.execute(
                """
                UPDATE room_participants
                SET membership_state = 'left', left_at = COALESCE(left_at, ?)
                WHERE room_id = ? AND participant_id = ? AND identity_id = ? AND membership_state != 'left'
                """,
                (_utcnow(), source_room_id, participant_id, identity_id),
            )
            self._connect_room_participant(
                conn,
                room_id=destination_room_id,
                participant_id=participant_id,
                identity_id=identity_id,
                role_label=str(membership["role_label"]),
                transport_kind=str(membership["transport_kind"]),
                visibility_policy=str(membership["visibility_policy"]),
                continuity_policy=str(membership["continuity_policy"]),
                client_context_ref=membership["client_context_ref"],
                identity_row=identity_row,
            )
            conn.execute(
                """
                INSERT INTO spatial_positions (
                    entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
                ) VALUES ('participant', ?, ?, ?, ?, ?, NULL, NULL, NULL, ?, ?)
                ON CONFLICT(entity_kind, entity_id) DO UPDATE SET
                    room_id = excluded.room_id,
                    x = excluded.x,
                    y = excluded.y,
                    z = excluded.z,
                    vx = excluded.vx,
                    vy = excluded.vy,
                    vz = excluded.vz,
                    updated_at = excluded.updated_at,
                    metadata_json = excluded.metadata_json
                """,
                (
                    participant_id,
                    destination_room_id,
                    destination_position[0],
                    destination_position[1],
                    destination_position[2],
                    _utcnow(),
                    json.dumps(
                        {
                            "via_portal_id": portal_id,
                            "portal_pair_id": str(part_row["portal_pair_id"]),
                        },
                        sort_keys=True,
                    ),
                ),
            )
            paid_mode = ""
            paid_amount = ""
            if entry_fee["required"] is True:
                paid_mode = "flat_fee"
                paid_amount = str(entry_fee["principal"])
            self._record_portal_traversal_event(
                conn=conn,
                portal_pair_id=str(part_row["portal_pair_id"]),
                portal_id=portal_id,
                source_room_id=source_room_id,
                destination_room_id=destination_room_id,
                participant_id=participant_id,
                identity_id=identity_id,
                outcome="success",
                fee_mode=paid_mode,
                fee_amount=paid_amount,
                metadata={
                    "position": {"x": destination_position[0], "y": destination_position[1], "z": destination_position[2]},
                    "source_boundary_name": source_boundary_name or None,
                    "destination_boundary_name": destination_boundary_name or None,
                },
            )
            conn.commit()
            from sprawl_move_intent import movement_transition

            item = {
                "portal_pair_id": str(part_row["portal_pair_id"]),
                "source_portal_id": portal_id,
                "destination_portal_id": str(destination_part["portal_id"]),
                "source_room_id": source_room_id,
                "destination_room_id": destination_room_id,
                "source_boundary_name": source_boundary_name or None,
                "destination_boundary_name": destination_boundary_name or None,
                "position": {
                    "x": destination_position[0],
                    "y": destination_position[1],
                    "z": destination_position[2],
                },
                "transition": movement_transition(
                    prior_room_id=source_room_id,
                    current_room_id=destination_room_id,
                    kind="portal",
                ),
            }
            self._remember_landed_transition(
                participant_id=participant_id,
                transition=item["transition"],
            )
        for room_id in {source_room_id, destination_room_id}:
            self._emit_portal_topology_event(
                room_id=room_id,
                event_kind="portal.traversed",
                payload={
                    **item,
                    "participant_id": participant_id,
                    "identity_id": identity_id,
                },
            )
        return item

    def traverse_portal_part(
        self,
        *,
        portal_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        fee_signature: str | None = None,
    ) -> dict[str, Any]:
        return self._traverse_portal_part_internal(
            portal_id=portal_id,
            identity_id=identity_id,
            participant_id=participant_id,
            auth_proof=auth_proof,
            require_auth=True,
            fee_signature=fee_signature,
        )

    def delete_portal(
        self,
        *,
        portal_pair_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["portal.delete"],
            )
            self._require_portal_pair_row(conn, portal_pair_id=portal_pair_id)
            item = self._load_portal_item(conn, portal_pair_id=portal_pair_id)
            room_ids = self._list_portal_room_ids(conn, portal_pair_id=portal_pair_id)
            conn.execute(
                "UPDATE portal_pairs SET status = 'deleted', updated_at = ? WHERE portal_pair_id = ?",
                (_utcnow(), portal_pair_id),
            )
            conn.commit()
        for room_id in room_ids:
            self._emit_portal_topology_event(
                room_id=room_id,
                event_kind="portal.deleted",
                payload=item,
            )

    def issue_login_challenge(
        self,
        *,
        identity_id: str,
        session_binding: str,
        session_binding_kind: str,
        ttl_seconds: int | None = None,
        connection_generation: int = 1,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        login_id = _uuid()
        challenge = secrets.token_urlsafe(24)
        issued_at = _utcnow()
        ttl = self.SESSION_LOGIN_TTL_SECONDS if ttl_seconds is None else int(ttl_seconds)
        expires_at = datetime.fromtimestamp(datetime.now(UTC).timestamp() + ttl, UTC).isoformat()
        generation = int(connection_generation)
        with self._connect(self.paths.registry_db) as conn:
            if self._generation_disconnect_fence(
                conn,
                identity_id=identity_id,
                connection_generation=generation,
            ):
                highest = conn.execute(
                    """
                    SELECT MAX(connection_generation) AS max_generation,
                           MAX(disconnected_generation) AS max_disconnected
                    FROM session_logins
                    WHERE identity_id = ?
                    """,
                    (identity_id,),
                ).fetchone()
                generation = max(
                    generation,
                    int(highest["max_generation"] or 0),
                    int(highest["max_disconnected"] or 0),
                ) + 1
            conn.execute(
                """
                INSERT INTO session_logins (
                    login_id, identity_id, challenge, challenge_signed, session_token,
                    issued_at, expires_at, session_binding, session_binding_kind, status,
                    connection_generation
                ) VALUES (?, ?, ?, '', '', ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    login_id,
                    identity_id,
                    challenge,
                    issued_at,
                    expires_at,
                    session_binding,
                    session_binding_kind,
                    generation,
                ),
            )
            conn.commit()
        return {
            "login_id": login_id,
            "challenge": challenge,
            "issued_at": issued_at,
            "expires_at": expires_at,
        }

    def complete_login(
        self,
        *,
        login_id: str,
        challenge_signed: str,
    ) -> dict[str, Any]:
        if not str(challenge_signed or "").strip():
            raise SessionLoginError("missing_challenge_signature")
        now = _utcnow()
        with self._connect(self.paths.registry_db) as conn:
            self._begin_immediate(conn)
            row = conn.execute(
                """
                SELECT identity_id, challenge, expires_at, session_binding, session_binding_kind,
                       status, connection_generation
                FROM session_logins
                WHERE login_id = ?
                """,
                (login_id,),
            ).fetchone()
            if not row:
                raise SessionLoginError("unknown_login_id")
            if row["status"] != "pending" or not str(row["challenge"] or "").strip():
                raise SessionLoginError("login_not_usable")
            if row["expires_at"] <= now:
                conn.execute(
                    "UPDATE session_logins SET status = 'expired' WHERE login_id = ?",
                    (login_id,),
                )
                conn.commit()
                raise SessionLoginError("login_expired")
            generation = int(row["connection_generation"] or 0)
            if self._generation_disconnect_fence(
                conn,
                identity_id=str(row["identity_id"]),
                connection_generation=generation,
            ):
                raise SessionLoginError("stale_connection_generation")
            identity = self._get_identity_record(str(row["identity_id"]))
            self._verify_login_signature(
                identity=identity,
                challenge=str(row["challenge"]),
                challenge_signed=challenge_signed,
            )
            session_token = secrets.token_urlsafe(24)
            cursor = conn.execute(
                """
                UPDATE session_logins
                SET challenge = '', challenge_signed = '', session_token = ?, status = 'active',
                    last_heartbeat_at = ?
                WHERE login_id = ? AND status = 'pending' AND challenge != ''
                """,
                (session_token, now, login_id),
            )
            if int(cursor.rowcount or 0) != 1:
                raise SessionLoginError("login_not_usable")
            conn.commit()
        return {
            "login_id": login_id,
            "identity_id": row["identity_id"],
            "session_binding": row["session_binding"],
            "session_binding_kind": row["session_binding_kind"],
            "session_token": session_token,
            "expires_at": row["expires_at"],
        }

    def _verify_login_signature(
        self,
        *,
        identity: dict[str, Any],
        challenge: str,
        challenge_signed: str,
    ) -> None:
        key_type = str(identity.get("key_type") or "")
        if key_type != "ed25519":
            raise SessionLoginError(f"signature_verification_not_supported:{key_type}")
        public_key_raw = str(identity.get("public_key") or "")
        if not public_key_raw:
            raise SessionLoginError("missing_public_key")
        try:
            public_key_bytes = base64.b64decode(public_key_raw.encode("ascii"))
            signature_bytes = base64.b64decode(str(challenge_signed).encode("ascii"))
            public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
            public_key.verify(signature_bytes, challenge.encode("utf-8"))
        except Exception as exc:
            raise SessionLoginError("invalid_challenge_signature") from exc

    def accept_relay_envelope(
        self,
        *,
        relay_id: str,
        relay_session_id: str,
        packet_id: str,
        receipt_nonce: str,
        client_mode: str,
        envelope_ciphertext: str,
        expires_at: str,
        byte_count: int,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if str(self.config.relay_mode or "none").strip() == "none":
            raise RelayIngressError("relay_not_enabled")
        relay_mode = self._effective_relay_mode()
        if relay_mode not in {"direct_allowed", "relay_preferred", "relay_only"}:
            raise RelayIngressError("relay_not_enabled")
        if client_mode not in {"single_hop", "blind_single_hop"}:
            raise RelayIngressError(f"unsupported_relay_client_mode:{client_mode}")
        if not str(relay_id or "").strip():
            raise RelayIngressError("relay_id_required")
        if not str(relay_session_id or "").strip():
            raise RelayIngressError("relay_session_id_required")
        if not str(packet_id or "").strip():
            raise RelayIngressError("relay_packet_id_required")
        if not str(receipt_nonce or "").strip():
            raise RelayIngressError("relay_receipt_nonce_required")
        if not str(envelope_ciphertext or "").strip():
            raise RelayIngressError("relay_envelope_ciphertext_required")
        if int(byte_count) < 0:
            raise RelayIngressError("relay_byte_count_invalid")
        if _parse_utc(expires_at) <= datetime.now(UTC):
            raise RelayIngressError("relay_envelope_expired")
        # Decrypt before the packet row so a bad envelope does not consume packet_id.
        self.decrypt_relay_envelope(envelope_ciphertext)
        received_at = _utcnow()
        receipt_id = _uuid()
        conn = self._connect(self.paths.runtime_db)
        started = False
        try:
            if not conn.in_transaction:
                self._begin_immediate(conn)
                started = True
            duplicate = conn.execute(
                "SELECT receipt_id FROM relay_ingress_packets WHERE packet_id = ?",
                (packet_id,),
            ).fetchone()
            if duplicate:
                raise RelayIngressError("relay_packet_replay_detected")
            conn.execute(
                """
                INSERT INTO relay_ingress_packets (
                    receipt_id, receipt_nonce, relay_id, relay_session_id, packet_id,
                    client_mode, byte_count, received_at, expires_at, metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    receipt_id,
                    receipt_nonce,
                    relay_id,
                    relay_session_id,
                    packet_id,
                    client_mode,
                    int(byte_count),
                    received_at,
                    expires_at,
                    json.dumps(metadata or {}, sort_keys=True),
                ),
            )
            if started:
                conn.commit()
        except sqlite3.IntegrityError:
            if started and conn.in_transaction:
                conn.rollback()
            raise RelayIngressError("relay_packet_replay_detected") from None
        except Exception:
            if started and conn.in_transaction:
                conn.rollback()
            raise
        return {
            "receipt_id": receipt_id,
            "receipt_nonce": receipt_nonce,
            "relay_id": relay_id,
            "relay_session_id": relay_session_id,
            "destination_node_id": self.config.node_id,
            "receipt_kind": "accepted",
            "packet_count": 1,
            "byte_count": int(byte_count),
            "issued_at": received_at,
            "expires_at": expires_at,
            "signature": "",
            "metadata": {"client_mode": client_mode},
        }

    def _position_row(self, conn: sqlite3.Connection, participant_id: str) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT room_id, x, y, z, updated_at
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = ?
            """,
            (participant_id,),
        ).fetchone()

    def _room_stand_row(self, conn: sqlite3.Connection, room_id: str) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT room_id, privacy_mode, min_x, min_y, min_z, max_x, max_y, max_z
            FROM rooms
            WHERE room_id = ? AND status != 'deleted'
            """,
            (room_id,),
        ).fetchone()

    def _point_kept_in_room(
        self,
        row: sqlite3.Row | None,
        room_id: str,
        bounds: tuple[float, float, float, float, float, float],
    ) -> tuple[float, float, float] | None:
        """A saved point counts only when it is still inside this room."""
        if row is None or str(row["room_id"] or "") != str(room_id):
            return None
        x = _optional_finite(row["x"])
        y = _optional_finite(row["y"])
        z = _optional_finite(row["z"])
        if x is None or y is None or z is None:
            return None
        if not _room_contains_point(bounds, x=x, y=y, z=z):
            return None
        return (x, y, z)

    def _fresh_stand_point(
        self,
        room_id: str,
        bounds: tuple[float, float, float, float, float, float],
    ) -> tuple[tuple[float, float, float], str] | None:
        landing = self._default_entry_landing(room_id)
        if landing is not None:
            x = _optional_finite(landing.get("x"))
            y = _optional_finite(landing.get("y"))
            z = _optional_finite(landing.get("z"))
            if x is not None and y is not None and z is not None and _room_contains_point(bounds, x=x, y=y, z=z):
                return ((x, y, z), "room_entry_used")
        center = _ordered_room_center(bounds)
        if center is None:
            return None
        return (center, "room_bounds_used")

    def _usable_home_stand(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        identity_row: sqlite3.Row | dict[str, Any],
    ) -> tuple[str, tuple[float, float, float]] | None:
        destination = self.get_home_destination(identity_id=identity_id)
        if destination is None or str(destination.get("node_id") or "") != self.config.node_id:
            return None
        home_room_id = str(destination.get("room_id") or "").strip()
        if not home_room_id:
            return None
        room = self._room_stand_row(conn, home_room_id)
        if room is None or _parcel_is_private(room):
            return None
        position = destination.get("position") or {}
        x = _optional_finite(position.get("x"))
        y = _optional_finite(position.get("y"))
        z = _optional_finite(position.get("z"))
        if x is None or y is None or z is None:
            return None
        bounds = _room_bounds_from_row(room)
        if not _room_contains_point(bounds, x=x, y=y, z=z):
            return None
        if not self._room_policy_allows(conn, room_id=home_room_id, identity=identity_row, action_key="join"):
            return None
        return home_room_id, (x, y, z)

    def _write_spawn_position(
        self,
        conn: sqlite3.Connection,
        *,
        participant_id: str,
        room_id: str,
        point: tuple[float, float, float],
        reason: str,
        now: str,
    ) -> None:
        conn.execute(
            """
            INSERT INTO spatial_positions (
                entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
            ) VALUES ('participant', ?, ?, ?, ?, ?, NULL, NULL, NULL, ?, ?)
            ON CONFLICT(entity_kind, entity_id) DO UPDATE SET
                room_id = excluded.room_id,
                x = excluded.x,
                y = excluded.y,
                z = excluded.z,
                vx = excluded.vx,
                vy = excluded.vy,
                vz = excluded.vz,
                updated_at = excluded.updated_at,
                metadata_json = excluded.metadata_json
            """,
            (
                participant_id,
                room_id,
                point[0],
                point[1],
                point[2],
                now,
                json.dumps({"spawn_reason": reason}, sort_keys=True),
            ),
        )

    def _connect_spawn(
        self,
        conn: sqlite3.Connection,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        role_label: str,
        transport_kind: str,
        visibility_policy: str,
        continuity_policy: str,
        client_context_ref: str | None,
        identity_row: sqlite3.Row | dict[str, Any],
        point: tuple[float, float, float] | None,
        reason: str,
        write: bool,
    ) -> None:
        self._connect_room_participant(
            conn,
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            role_label=role_label,
            transport_kind=transport_kind,
            visibility_policy=visibility_policy,
            continuity_policy=continuity_policy,
            client_context_ref=client_context_ref,
            identity_row=identity_row,
        )
        if write and point is not None:
            self._write_spawn_position(
                conn,
                participant_id=participant_id,
                room_id=room_id,
                point=point,
                reason=reason,
                now=_utcnow(),
            )

    def join_room(
        self,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        role_label: str,
        transport_kind: str,
        visibility_policy: str = "full_room",
        continuity_policy: str = "native",
        client_context_ref: str | None = None,
        auth_proof: str,
    ) -> dict[str, Any]:
        """Join room B and stand in B. Home in another room is not a silent landing.

        A room that cannot hold a point redirects to a usable home, or refuses.
        A stale position for another room is replaced. It no longer blocks the landing.
        """
        identity_row = self._require_identity(identity_id)
        self._require_room(room_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            room_row = self._room_stand_row(conn, room_id)
            if room_row is None:
                raise RoomNotFoundError(room_id)
            private = _parcel_is_private(room_row)
        if private and not self._private_parcel_admits(room_id=room_id, identity_id=identity_id):
            raise SprawlNodeError("parcel_excluded")
        with self._connect(self.paths.runtime_db) as conn:
            room_row = self._room_stand_row(conn, room_id)
            if room_row is None:
                raise RoomNotFoundError(room_id)
            if _parcel_is_private(room_row) and not private:
                raise SprawlNodeError("parcel_excluded")
            if not self._room_policy_allows(conn, room_id=room_id, identity=identity_row, action_key="join"):
                raise SprawlNodeError("room_policy_denied:join")
            bounds = _room_bounds_from_row(room_row)
            existing = self._position_row(conn, participant_id)
            kept = self._point_kept_in_room(existing, room_id, bounds)
            stand_room = room_id
            write = False
            if kept is not None:
                point: tuple[float, float, float] = kept
                reason = "saved_location_kept"
            else:
                fresh = self._fresh_stand_point(room_id, bounds)
                if fresh is not None:
                    point, reason = fresh
                    write = True
                else:
                    home = self._usable_home_stand(conn, identity_id=identity_id, identity_row=identity_row)
                    if home is None:
                        raise SprawlNodeError("spawn_unavailable")
                    stand_room, point = home
                    reason = "home_redirect"
                    write = True
            conn.execute(
                """
                UPDATE room_participants
                SET membership_state = 'left', left_at = ?
                WHERE participant_id = ? AND identity_id = ? AND room_id != ?
                  AND membership_state = 'connected'
                """,
                (_utcnow(), participant_id, identity_id, stand_room),
            )
            self._connect_spawn(
                conn,
                room_id=stand_room,
                participant_id=participant_id,
                identity_id=identity_id,
                role_label=role_label,
                transport_kind=transport_kind,
                visibility_policy=visibility_policy,
                continuity_policy=continuity_policy,
                client_context_ref=client_context_ref,
                identity_row=identity_row,
                point=point,
                reason=reason,
                write=write,
            )
            conn.commit()
        return _spawn_record(
            requested_room_id=room_id,
            room_id=stand_room,
            x=point[0],
            y=point[1],
            z=point[2],
            reason=reason,
        )

    def restore_presence(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        role_label: str = "resident",
        transport_kind: str = "native",
        visibility_policy: str = "full_room",
        continuity_policy: str = "native",
        client_context_ref: str | None = None,
    ) -> dict[str, Any]:
        """Reconnect that names no room. Last authorized spot, else home, else public.

        This is not called from login. An explicit join still uses join_room.
        """
        identity_row = self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        chosen: dict[str, Any] | None = None
        saved_room_id = ""
        connect_kwargs = {
            "participant_id": participant_id,
            "identity_id": identity_id,
            "role_label": role_label,
            "transport_kind": transport_kind,
            "visibility_policy": visibility_policy,
            "continuity_policy": continuity_policy,
            "client_context_ref": client_context_ref,
            "identity_row": identity_row,
        }
        with self._connect(self.paths.runtime_db) as conn:
            existing = self._position_row(conn, participant_id)
            if existing is not None and existing["room_id"]:
                saved_room_id = str(existing["room_id"]).strip()
            if saved_room_id:
                room_row = self._room_stand_row(conn, saved_room_id)
                if room_row is not None and not _parcel_is_private(room_row):
                    kept = self._point_kept_in_room(existing, saved_room_id, _room_bounds_from_row(room_row))
                    if kept is not None and self._room_policy_allows(
                        conn,
                        room_id=saved_room_id,
                        identity=identity_row,
                        action_key="join",
                    ):
                        self._connect_spawn(
                            conn,
                            room_id=saved_room_id,
                            point=kept,
                            reason="saved_location_kept",
                            write=False,
                            **connect_kwargs,
                        )
                        conn.commit()
                        chosen = _spawn_record(
                            requested_room_id=saved_room_id,
                            room_id=saved_room_id,
                            x=kept[0],
                            y=kept[1],
                            z=kept[2],
                            reason="saved_location_kept",
                        )
            if chosen is None:
                home = self._usable_home_stand(conn, identity_id=identity_id, identity_row=identity_row)
                if home is not None:
                    home_room, point = home
                    self._connect_spawn(
                        conn,
                        room_id=home_room,
                        point=point,
                        reason="home_redirect",
                        write=True,
                        **connect_kwargs,
                    )
                    conn.commit()
                    chosen = _spawn_record(
                        requested_room_id=saved_room_id or None,
                        room_id=home_room,
                        x=point[0],
                        y=point[1],
                        z=point[2],
                        reason="home_redirect",
                    )
        if chosen is not None:
            return chosen
        public_id = self.ensure_default_public_room()
        with self._connect(self.paths.runtime_db) as conn:
            room_row = self._room_stand_row(conn, public_id)
            if room_row is None or _parcel_is_private(room_row):
                raise SprawlNodeError("spawn_unavailable")
            if not self._room_policy_allows(conn, room_id=public_id, identity=identity_row, action_key="join"):
                raise SprawlNodeError("spawn_unavailable")
            fresh = self._fresh_stand_point(public_id, _room_bounds_from_row(room_row))
            if fresh is None:
                raise SprawlNodeError("spawn_unavailable")
            point, _entry_reason = fresh
            self._connect_spawn(
                conn,
                room_id=public_id,
                point=point,
                reason="node_safe_spawn",
                write=True,
                **connect_kwargs,
            )
            conn.commit()
        return _spawn_record(
            requested_room_id=saved_room_id or None,
            room_id=public_id,
            x=point[0],
            y=point[1],
            z=point[2],
            reason="node_safe_spawn",
        )

    def leave_room(
        self,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
    ) -> None:
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_auth(
            auth_proof,
            participant_id=participant_id,
            identity_id=identity_id,
            require_participant_binding=True,
        )
        with self._connect(self.paths.runtime_db) as conn:
            self._require_room_membership(
                conn=conn,
                room_id=room_id,
                participant_id=participant_id,
                identity_id=identity_id,
            )
            now = _utcnow()
            conn.execute(
                """
                UPDATE room_participants
                SET membership_state = 'left', left_at = ?
                WHERE room_id = ? AND participant_id = ? AND identity_id = ?
                  AND membership_state != 'left'
                """,
                (now, room_id, participant_id, identity_id),
            )
            remaining = conn.execute(
                """
                SELECT 1 FROM room_participants
                WHERE identity_id = ? AND membership_state != 'left'
                LIMIT 1
                """,
                (identity_id,),
            ).fetchone()
            if not remaining:
                conn.execute(
                    "DELETE FROM connection_identity_keys WHERE identity_id = ?",
                    (identity_id,),
                )
            conn.commit()

    def complete_room(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        stop_reason: str | None = None,
    ) -> None:
        self._require_room_lifecycle_login(
            room_id=room_id,
            identity_id=identity_id,
            participant_id=participant_id,
            auth_proof=auth_proof,
        )
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["room.delete"],
            )
            self._sync_wall_locks(conn)
            conn.commit()
            if _RENTAL.mutation_blocked(conn, action="room.complete", room_id=room_id):
                raise RoomStateError("rented_room_locked")
            if _FOR_RENT.walls_locked(conn, room_id):
                raise RoomStateError("walls_locked")
            conn.execute(
                """
                UPDATE rooms
                SET status = 'complete', completed_at = COALESCE(completed_at, ?)
                WHERE room_id = ?
                """,
                (_utcnow(), room_id),
            )
            conn.commit()

    def archive_room(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_room_lifecycle_login(
            room_id=room_id,
            identity_id=identity_id,
            participant_id=participant_id,
            auth_proof=auth_proof,
        )
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["room.delete"],
            )
            room = conn.execute(
                "SELECT status FROM rooms WHERE room_id = ?",
                (room_id,),
            ).fetchone()
            if not room:
                raise RoomNotFoundError(room_id)
            self._sync_wall_locks(conn)
            conn.commit()
            if _RENTAL.mutation_blocked(conn, action="room.archive", room_id=room_id):
                raise RoomStateError("rented_room_locked")
            if _FOR_RENT.walls_locked(conn, room_id):
                raise RoomStateError("walls_locked")
            if room["status"] not in {"complete", "archived"}:
                raise RoomStateError("room_must_be_complete_before_archive")
            conn.execute(
                """
                UPDATE rooms
                SET status = 'archived', archived_at = COALESCE(archived_at, ?)
                WHERE room_id = ?
                """,
                (_utcnow(), room_id),
            )
            conn.commit()

    def _require_room_lifecycle_login(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)

    def delete_room(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_node_governing_group_permission(
                conn,
                identity_id=identity_id,
                permission_keys=["room.delete"],
            )
            room = conn.execute(
                "SELECT status, title, metadata_json FROM rooms WHERE room_id = ?",
                (room_id,),
            ).fetchone()
            if not room:
                raise RoomNotFoundError(room_id)
            if str(room["status"]) == "deleted":
                return
            self._sync_wall_locks(conn)
            conn.commit()
            if _RENTAL.mutation_blocked(conn, action="room.delete", room_id=room_id):
                raise RoomStateError("rented_room_locked")
            if _FOR_RENT.walls_locked(conn, room_id):
                raise RoomStateError("walls_locked")
            if _room_is_public_system_room(
                title=str(room["title"] or ""),
                metadata=json.loads(room["metadata_json"] or "{}"),
            ):
                raise RoomStateError("room_is_public_default")
            active_participants = conn.execute(
                """
                SELECT participant_id, identity_id
                FROM room_participants
                WHERE room_id = ? AND membership_state != 'left'
                """,
                (room_id,),
            ).fetchall()
            default_group = conn.execute(
                """
                SELECT group_id
                FROM groups
                WHERE default_room_id = ?
                LIMIT 1
                """,
                (room_id,),
            ).fetchone()
            if default_group:
                raise RoomStateError("room_is_group_default")
            self._emit_room_topology_event(
                room_id=room_id,
                event_kind="room.deleted",
                payload={"status": "deleted"},
            )
            now = _utcnow()
            for active_participant in active_participants:
                self._cancel_active_participant_movement(
                    conn,
                    participant_id=str(active_participant["participant_id"]),
                    identity_id=str(active_participant["identity_id"]),
                    reason=f"room_deleted:{room_id}",
                )
            if active_participants:
                conn.execute(
                    """
                    UPDATE room_participants
                    SET membership_state = 'left', left_at = COALESCE(left_at, ?)
                    WHERE room_id = ? AND membership_state != 'left'
                    """,
                    (now, room_id),
                )
                conn.execute(
                    """
                    UPDATE spatial_positions
                    SET room_id = NULL,
                        updated_at = ?,
                        metadata_json = ?
                    WHERE entity_kind = 'participant' AND room_id = ?
                    """,
                    (
                        now,
                        json.dumps(
                            {
                                "movement_mode": "forced_leave",
                                "leave_reason": "room_deleted",
                            },
                            sort_keys=True,
                        ),
                        room_id,
                    ),
                )
            if self._parcel_table(conn):
                land = conn.execute(
                    "SELECT parcel_id FROM parcels WHERE parcel_id = ?",
                    (room_id,),
                ).fetchone()
                if land is not None:
                    self._refuse_parcel_land_lock(conn, room_id)
                    self._release_parcel_artifacts(conn, parcel_id=room_id, reason="room_deleted")
                    conn.execute("DELETE FROM parcels WHERE parcel_id = ?", (room_id,))
            conn.execute(
                """
                UPDATE rooms
                SET status = 'deleted', archived_at = COALESCE(archived_at, ?)
                WHERE room_id = ?
                """,
                (now, room_id),
            )
            conn.commit()

    def _ensure_chat_reach_table(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_message_reach (
                message_id TEXT PRIMARY KEY,
                chat_mode TEXT NOT NULL,
                parcel_id TEXT NOT NULL DEFAULT '',
                x REAL,
                y REAL,
                z REAL,
                emit_public INTEGER NOT NULL DEFAULT 1
            )
            """
        )

    def _chat_place(
        self,
        conn: sqlite3.Connection,
        participant_id: str,
    ) -> tuple[float, float, float] | None:
        row = conn.execute(
            """
            SELECT x, y, z
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = ?
            """,
            (participant_id,),
        ).fetchone()
        if row is None or row["x"] is None or row["y"] is None or row["z"] is None:
            return None
        return (float(row["x"]), float(row["y"]), float(row["z"]))

    def _parcel_table(self, conn: sqlite3.Connection) -> bool:
        found = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'parcels'"
        ).fetchone()
        return found is not None

    def _has_parcel_geometry(self, conn: sqlite3.Connection) -> bool:
        """A stored footprint. An empty or missing table is not land yet."""
        if not self._parcel_table(conn):
            return False
        row = conn.execute(
            """
            SELECT 1 FROM parcels
            WHERE min_x IS NOT NULL AND min_y IS NOT NULL
              AND max_x IS NOT NULL AND max_y IS NOT NULL
            LIMIT 1
            """
        ).fetchone()
        return row is not None

    def _parcel_id_at(self, conn: sqlite3.Connection, x: float, y: float) -> str:
        if not self._parcel_table(conn):
            return ""
        rows = conn.execute(
            f"""
            SELECT {PARCEL_COLUMNS}
            FROM parcels
            ORDER BY created_at ASC, parcel_id ASC
            """
        ).fetchall()
        for row in rows:
            edges = self._parcel_edges(row)
            if edges is None:
                continue
            if edges["min_x"] <= x <= edges["max_x"] and edges["min_y"] <= y <= edges["max_y"]:
                return str(row["parcel_id"])
        return ""

    def _chat_origin(
        self,
        conn: sqlite3.Connection,
        place: tuple[float, float, float] | None,
    ) -> dict[str, Any]:
        chat = _load_chat_reach().read_parcel_chat({})
        origin = {
            "parcel_id": "",
            "emit_public": chat["emit_public"],
            "receive_outside": chat["receive_outside"],
            "max_chars": chat["max_chars"],
            "max_per_minute": chat["max_per_minute"],
            "owner_identity_id": "",
        }
        if place is None:
            return origin
        parcel_id = self._parcel_id_at(conn, place[0], place[1])
        if not parcel_id:
            return origin
        row = self._require_parcel_row(conn, parcel_id)
        stored = _load_chat_reach().read_parcel_chat(json.loads(row["metadata_json"] or "{}"))
        stored["parcel_id"] = parcel_id
        stored["owner_identity_id"] = str(row["created_by_identity_id"] or "")
        return stored

    def _active_renters(self, conn: sqlite3.Connection, parcel_id: str) -> set[str]:
        chat = _load_chat_reach()
        found = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'parcel_rentals'"
        ).fetchone()
        if found is None:
            self._ensure_rental_hold_table(conn)
            rows = conn.execute(
                "SELECT renter_identity_id FROM parcel_rental_holds WHERE parcel_id = ?",
                (parcel_id,),
            ).fetchall()
            return {
                str(row["renter_identity_id"] or "").strip()
                for row in rows
                if str(row["renter_identity_id"] or "").strip()
            }
        columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(parcel_rentals)")}
        if "parcel_id" not in columns or "renter_identity_id" not in columns:
            return set()
        status_sql = "rental_status" if "rental_status" in columns else "'' AS rental_status"
        end_sql = "rental_end_at" if "rental_end_at" in columns else "'' AS rental_end_at"
        evicted_sql = "evicted_at" if "evicted_at" in columns else "'' AS evicted_at"
        import sprawl_rental_count as rental_count

        count_sql = rental_count.sql_columns(columns)
        rows = conn.execute(
            f"""
            SELECT renter_identity_id, {status_sql}, {end_sql}, {evicted_sql}, {count_sql}
            FROM parcel_rentals
            WHERE parcel_id = ?
            """,
            (parcel_id,),
        ).fetchall()
        renters: set[str] = set()
        for row in rows:
            renter = str(row["renter_identity_id"] or "").strip()
            if (
                renter
                and chat.rental_held(row["rental_status"], row["rental_end_at"], row["evicted_at"])
                and rental_count.phase(conn, row) in ("legacy", "open")
            ):
                renters.add(renter)
        return renters

    def _store_parcel_chat(self, conn: sqlite3.Connection, parcel_id: str, chat: dict[str, Any]) -> None:
        row = self._require_parcel_row(conn, parcel_id)
        metadata = json.loads(row["metadata_json"] or "{}")
        if not isinstance(metadata, dict):
            metadata = {}
        metadata["chat"] = {
            "emit_public": bool(chat["emit_public"]),
            "receive_outside": bool(chat["receive_outside"]),
            "max_chars": chat["max_chars"],
            "max_per_minute": chat["max_per_minute"],
        }
        conn.execute(
            """
            UPDATE parcels
            SET metadata_json = ?, updated_at = ?
            WHERE parcel_id = ?
            """,
            (json.dumps(metadata, sort_keys=True), _utcnow(), parcel_id),
        )

    def _insert_chat_reach(self, conn: sqlite3.Connection, message_id: str, reach: dict[str, Any]) -> None:
        self._ensure_chat_reach_table(conn)
        conn.execute(
            """
            INSERT INTO chat_message_reach (message_id, chat_mode, parcel_id, x, y, z, emit_public)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                message_id,
                reach["mode"],
                reach["parcel_id"],
                reach["x"],
                reach["y"],
                reach["z"],
                1 if reach["emit_public"] else 0,
            ),
        )

    def chat_policy(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """The node cap, and the parcel the caller is standing in."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        return self._chat_policy_view(identity_id, participant_id)

    def _can_manage_images(self, conn, identity_id):
        return self._is_node_owner(identity_id) or self._identity_has_node_governing_group_permission(
            conn, identity_id=identity_id, permission_key="chat.images.manage"
        )

    def _image_storage_available(self):
        return self.config.log_public_chat and min(
            self.config.chat_image_days, self.config.public_room_log_retention_days,
            self.config.chat_image_storage_mib,
        ) > 0

    def _images_enabled(self, conn):
        row = conn.execute("SELECT enabled FROM chat_image_policy WHERE singleton=1").fetchone()
        return self._image_storage_available() and (row is None or bool(row[0]))

    def report_chat_image(self, *, identity_id, participant_id, auth_proof, image_message_id):
        if not image_message_id or not self.page_audible_messages(
            identity_id=identity_id, participant_id=participant_id, auth_proof=auth_proof,
            image_message_id=image_message_id, image_size="thumb",
        )["items"]:
            raise SprawlNodeError("chat_image_unavailable")
        with self._connect(self.paths.runtime_db) as conn:
            now = _utcnow()
            conn.execute(
                """INSERT OR IGNORE INTO chat_image_reports
                   SELECT message_id, ?, ? FROM chat_images WHERE message_id=? AND expires_at>?""",
                (identity_id, now, image_message_id, now),
            )
            if not conn.execute(
                "SELECT 1 FROM chat_image_reports WHERE message_id=? AND reporter_identity_id=?",
                (image_message_id, identity_id),
            ).fetchone():
                raise SprawlNodeError("chat_image_unavailable")
        return {"reported": True}

    def set_chat_images(self, *, identity_id, participant_id, auth_proof, enabled):
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id,
                           require_participant_binding=True)
        with self._connect(self.paths.runtime_db) as conn:
            if not self._can_manage_images(conn, identity_id):
                raise AuthProofError("chat_images_forbidden")
            if enabled and not self._image_storage_available():
                raise SprawlNodeError("chat_images_disabled")
            conn.execute("INSERT OR REPLACE INTO chat_image_policy VALUES (1, ?)", (enabled,))
            conn.commit()
        return self._chat_policy_view(identity_id, participant_id)

    def _chat_policy_view(self, identity_id: str, participant_id: str) -> dict[str, Any]:
        node = dict(self.get_node_settings()["chat_limits"])
        node["can_set"] = self._is_node_owner(identity_id)
        parcel = None
        with self._connect(self.paths.runtime_db) as conn:
            node["images_enabled"] = self._images_enabled(conn)
            node["can_set_images"] = self._image_storage_available() and self._can_manage_images(conn, identity_id)
            if node["can_set_images"]:
                count, used = conn.execute(
                    "SELECT COUNT(*), COALESCE(SUM(length(original)+length(thumb)),0) FROM chat_images"
                ).fetchone()
                flagged = conn.execute(
                    "SELECT COUNT(DISTINCT message_id) FROM chat_image_reports JOIN chat_images USING(message_id) WHERE expires_at>?",
                    (_utcnow(),),
                ).fetchone()[0]
                node["image_storage"] = {
                    "count": count, "used_bytes": used, "reported_images": flagged,
                    "quota_bytes": self.config.chat_image_storage_mib * 1024 * 1024,
                    "retention_days": min(self.config.chat_image_days, self.config.public_room_log_retention_days),
                }
            place = self._chat_place(conn, participant_id)
            if place is not None:
                origin = self._chat_origin(conn, place)
                if origin["parcel_id"]:
                    chat = _load_chat_reach()
                    eff_chars, eff_rate = chat.effective_limits(
                        node["max_chars"],
                        node["max_per_minute"],
                        origin["max_chars"],
                        origin["max_per_minute"],
                    )
                    parcel = {
                        "parcel_id": origin["parcel_id"],
                        "emit_public": origin["emit_public"],
                        "receive_outside": origin["receive_outside"],
                        "max_chars": origin["max_chars"],
                        "max_per_minute": origin["max_per_minute"],
                        "effective_max_chars": eff_chars,
                        "effective_max_per_minute": eff_rate,
                        "can_set_privacy": identity_id == origin["owner_identity_id"],
                        "can_set_limits": identity_id in self._active_renters(conn, origin["parcel_id"]),
                    }
        return {"node": node, "parcel": parcel, "ranges": _load_chat_reach().range_card()}

    def set_node_chat_limits(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        max_chars: int,
        max_per_minute: int,
    ) -> dict[str, Any]:
        """The node owner sets the longest message and the fastest rate."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if not self._is_node_owner(identity_id):
            raise SprawlNodeError("chat_limit_forbidden")
        chat = _load_chat_reach()
        try:
            chars, rate = chat.node_chat_limits(max_chars, max_per_minute)
        except chat.ChatReachError as exc:
            raise SprawlNodeError(exc.code) from exc
        self.ensure_local_node_record()
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                "SELECT metadata_json FROM nodes WHERE node_id = ?",
                (self.config.node_id,),
            ).fetchone()
            metadata = json.loads(row["metadata_json"] or "{}") if row else {}
            if not isinstance(metadata, dict):
                metadata = {}
            metadata["chat_limits"] = {"max_chars": chars, "max_per_minute": rate}
            conn.execute(
                """
                UPDATE nodes
                SET metadata_json = ?, last_heartbeat_at = ?
                WHERE node_id = ?
                """,
                (json.dumps(metadata, sort_keys=True), _utcnow(), self.config.node_id),
            )
            conn.commit()
        return self._chat_policy_view(identity_id, participant_id)

    def set_parcel_chat_limits(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        parcel_id: str,
        max_chars: int | None,
        max_per_minute: int | None,
    ) -> dict[str, Any]:
        """The renter may set a shorter message or a slower rate. Null inherits the node."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        parcel_key = self._normalize_parcel_id(parcel_id)
        chat = _load_chat_reach()
        node = self.get_node_settings()["chat_limits"]
        with self._connect(self.paths.runtime_db) as conn:
            if identity_id not in self._active_renters(conn, parcel_key):
                raise SprawlNodeError("chat_limit_forbidden")
            current = self._chat_origin_for_parcel(conn, parcel_key)
            try:
                current["max_chars"] = chat.parcel_cap(max_chars, node["max_chars"])
                current["max_per_minute"] = chat.parcel_cap(max_per_minute, node["max_per_minute"])
            except chat.ChatReachError as exc:
                raise SprawlNodeError(exc.code) from exc
            self._store_parcel_chat(conn, parcel_key, current)
            conn.commit()
        return self._chat_policy_view(identity_id, participant_id)

    def _chat_origin_for_parcel(self, conn: sqlite3.Connection, parcel_id: str) -> dict[str, Any]:
        row = self._require_parcel_row(conn, parcel_id)
        stored = _load_chat_reach().read_parcel_chat(json.loads(row["metadata_json"] or "{}"))
        stored["parcel_id"] = parcel_id
        stored["owner_identity_id"] = str(row["created_by_identity_id"] or "")
        return stored

    def set_parcel_chat_privacy(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        parcel_id: str,
        emit_public: bool,
        receive_outside: bool,
    ) -> dict[str, Any]:
        """The parcel owner sets whether chat leaves, and whether outside chat comes in."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        parcel_key = self._normalize_parcel_id(parcel_id)
        chat = _load_chat_reach()
        try:
            privacy = chat.parcel_privacy(emit_public, receive_outside)
        except chat.ChatReachError as exc:
            raise SprawlNodeError(exc.code) from exc
        with self._connect(self.paths.runtime_db) as conn:
            current = self._chat_origin_for_parcel(conn, parcel_key)
            if identity_id != current["owner_identity_id"]:
                raise SprawlNodeError("chat_privacy_forbidden")
            current["emit_public"] = privacy["emit_public"]
            current["receive_outside"] = privacy["receive_outside"]
            self._store_parcel_chat(conn, parcel_key, current)
            conn.commit()
        return self._chat_policy_view(identity_id, participant_id)

    def _mark_chat_images(self, conn, items):
        if not self._images_enabled(conn):
            return
        for offset in range(0, len(items), 500):
            group = items[offset:offset + 500]
            ids = [item["message_id"] for item in group]
            placeholders = ",".join("?" for _ in ids)
            found = {row[0] for row in conn.execute(
                f"SELECT message_id FROM chat_images WHERE expires_at > ? AND message_id IN ({placeholders})",
                [_utcnow(), *ids],
            )}
            for item in group:
                if item["message_id"] in found:
                    item["has_image"] = True
                    item["image_link"] = {"command": "audible", "payload": {
                        "image_message_id": item["message_id"], "image_size": "thumb",
                    }}

    def page_audible_messages(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        limit: int = 50,
        image_message_id: str | None = None,
        image_size: str = "thumb",
    ) -> dict[str, Any]:
        """Chat this person can hear from where they stand. A room log stays complete."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id,
                           require_participant_binding=image_message_id is not None)
        chat = _load_chat_reach()
        try:
            scan = int(limit)
        except (TypeError, ValueError):
            scan = 50
        if scan < 1:
            scan = 1
        if scan > 100:
            scan = 100
        with self._connect(self.paths.runtime_db) as conn:
            self._ensure_chat_reach_table(conn)
            place = self._chat_place(conn, participant_id)
            origin = self._chat_origin(conn, place)
            membership = self._active_room_membership_row(
                conn,
                participant_id=participant_id,
                identity_id=identity_id,
            )
            room_id = str(membership["room_id"]) if membership else ""
            image_filter = ""
            image_args = ()
            if image_message_id is not None:
                if not room_id or image_size not in ("thumb", "medium", "large", "full"):
                    return {"items": []}
                image_filter = "AND m.message_id = ? AND m.room_id = ?"
                if not self._images_enabled(conn):
                    return {"items": []}
                image_args = (image_message_id, room_id)
            # A fixed window of newer inaudible rows used to hide an older one
            # this person can hear. Keep reading until the page is full.
            heard: list[dict[str, Any]] = []
            batch = scan * 8
            cursor_time: str | None = None
            cursor_id: str | None = None
            while len(heard) < scan:
                rows = conn.execute(
                    f"""
                    SELECT m.message_id, m.room_id, m.sender_participant_id, m.sender_identity_id,
                           m.sender_display_name, m.message_kind, m.body, m.timestamp,
                           r.chat_mode, r.parcel_id AS reach_parcel_id, r.x, r.y, r.z, r.emit_public
                    FROM room_messages m
                    LEFT JOIN chat_message_reach r ON r.message_id = m.message_id
                    WHERE m.message_kind IN ('chat', 'artifact') {image_filter}
                      AND (
                        ? IS NULL
                        OR m.timestamp < ?
                        OR (m.timestamp = ? AND m.message_id < ?)
                      )
                    ORDER BY m.timestamp DESC, m.message_id DESC
                    LIMIT ?
                    """,
                    (*image_args, cursor_time, cursor_time, cursor_time, cursor_id, batch),
                ).fetchall()
                if not rows:
                    break
                for row in rows:
                    item = {
                        "message_id": str(row["message_id"]),
                        "room_id": str(row["room_id"]),
                        "sender_participant_id": str(row["sender_participant_id"]),
                        "sender_identity_id": str(row["sender_identity_id"]),
                        "sender_display_name": str(row["sender_display_name"]),
                        "message_kind": str(row["message_kind"]),
                        "body": str(row["body"] or ""),
                        "timestamp": str(row["timestamp"] or ""),
                        "chat_mode": str(row["chat_mode"] or "") or None,
                    }
                    if row["chat_mode"] is None:
                        if room_id and item["room_id"] == room_id:
                            heard.append(item)
                    else:
                        speaker_pos = None
                        if row["x"] is not None and row["y"] is not None and row["z"] is not None:
                            speaker_pos = (float(row["x"]), float(row["y"]), float(row["z"]))
                        decision = chat.hears(
                            mode=row["chat_mode"],
                            speaker_parcel=row["reach_parcel_id"],
                            listener_parcel=origin["parcel_id"],
                            speaker_position=speaker_pos,
                            listener_position=place,
                            speaker_emits_public=bool(int(row["emit_public"] or 0)),
                            listener_receives_outside=bool(origin["receive_outside"]),
                        )
                        if decision["hears"]:
                            item["chat_mode"] = decision["mode"]
                            heard.append(item)
                    if len(heard) >= scan:
                        break
                if len(heard) >= scan or len(rows) < batch:
                    break
                last = rows[-1]
                next_time = str(last["timestamp"] or "")
                next_id = str(last["message_id"])
                if next_time == cursor_time and next_id == cursor_id:
                    break
                cursor_time = next_time
                cursor_id = next_id
            if image_message_id is not None:
                if not heard:
                    return {"items": []}
                column = "thumb" if image_size == "thumb" else "original"
                row = conn.execute(
                    f"SELECT {column} FROM chat_images WHERE message_id=? AND expires_at>?",
                    (image_message_id, _utcnow()),
                ).fetchone()
                if not row:
                    return {"items": []}
                data = row[0]
                if image_size == "medium":
                    try:
                        from sprawl_chat_images import medium
                    except ImportError:
                        from .sprawl_chat_images import medium
                    try:
                        data = medium(data)
                    except ValueError as exc:
                        raise SprawlNodeError(str(exc)) from exc
                image = {"message_id": image_message_id, "image_base64": base64.b64encode(data).decode("ascii")}
                if self._can_manage_images(conn, identity_id):
                    image["report_count"] = conn.execute(
                        "SELECT COUNT(*) FROM chat_image_reports WHERE message_id=?", (image_message_id,)
                    ).fetchone()[0]
                return {"items": [image]}
            self._mark_chat_images(conn, heard)
        heard.reverse()
        return {"items": heard}

    def publish_sound(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        source: str,
        mode: str = "say",
        x: float | None = None,
        y: float | None = None,
        z: float | None = None,
    ) -> dict[str, Any]:
        """Who can hear a voice, a stream, a sound effect, or a plugin sound.

        The list is the same reach as chat. This does not store the sound.
        """
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        chat = _load_chat_reach()
        kind = str(source or "").strip().lower()
        try:
            if kind not in chat.SOUND_SOURCES:
                raise chat.ChatReachError("bad_sound_source")
            normalized = chat.normalize_mode(mode)
        except chat.ChatReachError as exc:
            raise SprawlNodeError(exc.code) from exc
        named = sum(value is not None for value in (x, y, z))
        if named not in (0, 3):
            raise SprawlNodeError("position_invalid")
        with self._connect(self.paths.runtime_db) as conn:
            if named == 3:
                try:
                    place = (float(x), float(y), float(z))
                except (TypeError, ValueError) as exc:
                    raise SprawlNodeError("position_invalid") from exc
                if not all(math.isfinite(number) for number in place):
                    raise SprawlNodeError("position_invalid")
            else:
                place = self._chat_place(conn, participant_id)
            if place is None:
                return {
                    "listeners": [],
                    "source": kind,
                    "mode": normalized,
                    "reason": "position_missing",
                    "stored": False,
                    "holds_sol": False,
                }
            origin = self._chat_origin(conn, place)
            rows = conn.execute(
                """
                SELECT entity_id, x, y, z
                FROM spatial_positions
                WHERE entity_kind = 'participant' AND x IS NOT NULL
                """
            ).fetchall()
            listeners: list[str] = []
            for row in rows:
                listener_id = str(row["entity_id"] or "").strip()
                if not listener_id or row["y"] is None or row["z"] is None:
                    continue
                listener_place = (float(row["x"]), float(row["y"]), float(row["z"]))
                listener_origin = self._chat_origin(conn, listener_place)
                decision = chat.check_sound_reach(
                    source=kind,
                    mode=normalized,
                    speaker_parcel=origin["parcel_id"],
                    listener_parcel=listener_origin["parcel_id"],
                    speaker_position=place,
                    listener_position=listener_place,
                    speaker_emits_public=origin["emit_public"],
                    listener_receives_outside=listener_origin["receive_outside"],
                )
                if decision["hears"]:
                    listeners.append(listener_id)
        return {
            "listeners": listeners,
            "source": kind,
            "mode": normalized,
            "reason": "published",
            "stored": False,
            "holds_sol": False,
        }

    def _ensure_status_table(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS participant_status_lines (
                participant_id TEXT PRIMARY KEY,
                identity_id TEXT NOT NULL,
                body TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

    def _status_lines_enabled(self) -> bool:
        return self.get_node_settings().get("status_lines_enabled") is not False

    def _status_membership(
        self,
        conn: sqlite3.Connection,
        *,
        participant_id: str,
        identity_id: str,
    ) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT room_id, identity_id
            FROM room_participants
            WHERE participant_id = ? AND identity_id = ? AND membership_state != 'left'
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (participant_id, identity_id),
        ).fetchone()

    def _stored_status_line(
        self,
        conn: sqlite3.Connection,
        participant_id: str,
    ) -> tuple[str, str]:
        """The stored line when this body still belongs to the same identity."""
        self._ensure_status_table(conn)
        row = conn.execute(
            """
            SELECT identity_id, body, updated_at
            FROM participant_status_lines
            WHERE participant_id = ?
            """,
            (participant_id,),
        ).fetchone()
        if row is None:
            return "", ""
        member = conn.execute(
            """
            SELECT identity_id
            FROM room_participants
            WHERE participant_id = ? AND membership_state != 'left'
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (participant_id,),
        ).fetchone()
        if member is None or str(member["identity_id"] or "") != str(row["identity_id"] or ""):
            return "", ""
        return str(row["body"] or ""), str(row["updated_at"] or "")

    def _viewer_place_row(
        self,
        conn: sqlite3.Connection,
        participant_id: str,
    ) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT room_id, x, y
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND entity_id = ?
              AND x IS NOT NULL AND y IS NOT NULL
            """,
            (participant_id,),
        ).fetchone()

    def _viewer_parcel(self, conn: sqlite3.Connection, participant_id: str) -> str:
        row = self._viewer_place_row(conn, participant_id)
        if row is None:
            return ""
        return self._parcel_id_at(conn, float(row["x"]), float(row["y"]))

    def _in_person_key(
        self,
        conn: sqlite3.Connection,
        *,
        x: float,
        y: float,
        room_id: str,
        geometry: bool,
    ) -> str:
        """The parcel, or the room while no parcel volume is stored."""
        parcel_id = self._parcel_id_at(conn, x, y)
        if parcel_id:
            return parcel_id
        if geometry:
            return ""
        room = str(room_id or "").strip()
        return f"room:{room}" if room else ""

    def _viewer_in_person(self, conn: sqlite3.Connection, participant_id: str) -> str:
        row = self._viewer_place_row(conn, participant_id)
        if row is None:
            return ""
        return self._in_person_key(
            conn,
            x=float(row["x"]),
            y=float(row["y"]),
            room_id=str(row["room_id"] or ""),
            geometry=self._has_parcel_geometry(conn),
        )

    def _status_lines_for_viewer(
        self,
        conn: sqlite3.Connection,
        viewer_participant_id: str,
    ) -> dict[str, tuple[str, str]]:
        """Lines for people in the same parcel, or the same room when no parcel is stored."""
        viewer_key = self._viewer_in_person(conn, viewer_participant_id)
        if not viewer_key:
            return {}
        geometry = self._has_parcel_geometry(conn)
        rows = conn.execute(
            """
            SELECT entity_id, room_id, x, y
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND x IS NOT NULL AND y IS NOT NULL
            """
        ).fetchall()
        found: dict[str, tuple[str, str]] = {}
        for row in rows:
            subject = str(row["entity_id"] or "").strip()
            if not subject:
                continue
            key = self._in_person_key(
                conn,
                x=float(row["x"]),
                y=float(row["y"]),
                room_id=str(row["room_id"] or ""),
                geometry=geometry,
            )
            if key != viewer_key:
                continue
            body, updated = self._stored_status_line(conn, subject)
            if body:
                found[subject] = (body, updated)
        return found

    def _rooms_holding_parcel(self, conn: sqlite3.Connection, parcel_id: str) -> list[str]:
        rows = conn.execute(
            """
            SELECT room_id, x, y
            FROM spatial_positions
            WHERE entity_kind = 'participant' AND x IS NOT NULL AND y IS NOT NULL
            """
        ).fetchall()
        rooms: set[str] = set()
        for row in rows:
            if self._parcel_id_at(conn, float(row["x"]), float(row["y"])) != parcel_id:
                continue
            room_id = str(row["room_id"] or "").strip()
            if room_id:
                rooms.add(room_id)
        return sorted(rooms)

    def _status_line_view(self, identity_id: str, participant_id: str) -> dict[str, Any]:
        enabled = self._status_lines_enabled()
        text = ""
        parcel_id = ""
        visible = "same_parcel"
        with self._connect(self.paths.runtime_db) as conn:
            parcel_id = self._viewer_parcel(conn, participant_id)
            if self._viewer_in_person(conn, participant_id).startswith("room:"):
                visible = "same_room"
            if enabled:
                text, _updated = self._stored_status_line(conn, participant_id)
        return {
            "enabled": enabled,
            "can_disable": self._is_node_owner(identity_id),
            "text": text,
            "max_chars": _load_status_line().MAX_CHARS,
            "parcel_id": parcel_id,
            "visible": visible,
            "holds_sol": False,
        }

    def status_line(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """This person's line. Other people see it only while they share the parcel."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        return self._status_line_view(identity_id, participant_id)

    def set_status_line(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        text: str,
    ) -> dict[str, Any]:
        """Set or clear this body's line. People present in the parcel are told to look again."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if not self._status_lines_enabled():
            raise SprawlNodeError("status_disabled")
        lines = _load_status_line()
        try:
            cleaned = lines.normalize(text)
        except lines.StatusLineError as exc:
            raise SprawlNodeError(exc.code) from exc
        parcel_id = ""
        rooms: list[str] = []
        with self._connect(self.paths.runtime_db) as conn:
            if self._status_membership(
                conn,
                participant_id=participant_id,
                identity_id=identity_id,
            ) is None:
                raise SprawlNodeError("participant_not_connected")
            self._ensure_status_table(conn)
            if cleaned == "":
                conn.execute(
                    "DELETE FROM participant_status_lines WHERE participant_id = ?",
                    (participant_id,),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO participant_status_lines (
                        participant_id, identity_id, body, updated_at
                    ) VALUES (?, ?, ?, ?)
                    ON CONFLICT(participant_id) DO UPDATE SET
                        identity_id = excluded.identity_id,
                        body = excluded.body,
                        updated_at = excluded.updated_at
                    """,
                    (participant_id, identity_id, cleaned, _utcnow()),
                )
            parcel_id = self._viewer_parcel(conn, participant_id)
            key = self._viewer_in_person(conn, participant_id)
            if parcel_id:
                rooms = self._rooms_holding_parcel(conn, parcel_id)
            elif key.startswith("room:") and key.split(":", 1)[1]:
                rooms = [key.split(":", 1)[1]]
            conn.commit()
        for room_id in rooms:
            self._emit_room_topology_event(
                room_id=room_id,
                event_kind="participant.status_changed",
                payload={"participant_id": participant_id},
            )
        return self._status_line_view(identity_id, participant_id)

    def set_status_enabled(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        enabled: bool,
    ) -> dict[str, Any]:
        """The node owner turns status lines on or off. Stored lines stay."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        if not self._is_node_owner(identity_id):
            raise SprawlNodeError("status_forbidden")
        if type(enabled) is not bool:
            raise SprawlNodeError("status_enabled_invalid")
        self.ensure_local_node_record()
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                "SELECT metadata_json FROM nodes WHERE node_id = ?",
                (self.config.node_id,),
            ).fetchone()
            metadata = json.loads(row["metadata_json"] or "{}") if row else {}
            if not isinstance(metadata, dict):
                metadata = {}
            metadata["status_lines_enabled"] = enabled
            conn.execute(
                """
                UPDATE nodes
                SET metadata_json = ?, last_heartbeat_at = ?
                WHERE node_id = ?
                """,
                (json.dumps(metadata, sort_keys=True), _utcnow(), self.config.node_id),
            )
            conn.commit()
        return self._status_line_view(identity_id, participant_id)

    def present_status(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """Status lines of people standing in this parcel. A renderer uses this."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        enabled = self._status_lines_enabled()
        parcel_id = ""
        items: list[dict[str, Any]] = []
        with self._connect(self.paths.runtime_db) as conn:
            parcel_id = self._viewer_parcel(conn, participant_id)
            if enabled and self._viewer_in_person(conn, participant_id):
                for subject, (body, updated) in self._status_lines_for_viewer(
                    conn, participant_id
                ).items():
                    items.append(
                        {
                            "participant_id": subject,
                            "text": body,
                            "updated_at": updated,
                        }
                    )
        items.sort(key=lambda item: str(item["participant_id"]))
        return {
            "enabled": enabled,
            "parcel_id": parcel_id,
            "items": items,
            "holds_sol": False,
        }

    def delete_room_message(self, *, room_id: str, message_id: str, identity_id: str,
                            participant_id: str, auth_proof: str) -> None:
        """Erase chat content but keep the cursor stable for existing readers."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id,
                           require_participant_binding=True)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_room_membership(conn=conn, room_id=room_id,
                                          participant_id=participant_id, identity_id=identity_id)
            if not self._identity_has_node_governing_group_permission(
                conn, identity_id=identity_id, permission_key="room.mute"
            ):
                raise AuthProofError("message_delete_forbidden")
            result = conn.execute("""
                UPDATE room_messages SET body='', artifact_links_json='[]', message_kind='deleted'
                WHERE room_id=? AND message_id=? AND message_kind='chat' AND is_system_authored=0
            """, (room_id, message_id))
            if result.rowcount != 1:
                raise RoomStateError("message_not_deletable")
            conn.execute("DELETE FROM chat_images WHERE message_id=?", (message_id,))
            conn.commit()

    def _chat_display_name(self, identity_id: str) -> str:
        """Snapshot the authenticated speaker's public name at send time."""
        if self._registry_backed_enabled():
            try:
                identity = self._registry_request(f"/identities/{quote(identity_id, safe='')}")
            except (RegistryUnavailableError, OSError, ValueError):
                identity = None
            if identity and identity.get("identity_id") == identity_id:
                name = identity.get("authoritative_display_name") or identity.get("public_display_name")
                if name and str(name).strip():
                    return str(name).strip()
        return self._get_identity_record(identity_id)["display_name"]

    def post_room_message(
        self,
        *,
        room_id: str,
        sender_participant_id: str,
        sender_identity_id: str,
        sender_display_name: str,
        body: str,
        auth_proof: str,
        target: str = "room",
        message_kind: str = "chat",
        image_base64: str | None = None,
        artifact_links: list[str] | None = None,
        is_system_authored: bool = False,
        chat_mode: str = "say",
    ) -> str:
        self._require_room(room_id)
        spoken = str(body or "")
        if message_kind == "chat_image" and image_base64 is not None:
            message_kind = "chat"
        sender_identity = None
        limits = None
        node_rate = None
        if not is_system_authored:
            if str(message_kind or "") != "chat":
                raise SprawlNodeError("message_kind_rejected")
            if str(target or "") != "room":
                raise SprawlNodeError("message_target_rejected")
            sender_identity = self._require_identity(sender_identity_id)
            self._require_auth(
                auth_proof,
                participant_id=sender_participant_id,
                identity_id=sender_identity_id,
                require_participant_binding=True,
            )
            sender_display_name = self._chat_display_name(sender_identity_id)
            limits = self.get_node_settings()["chat_limits"]
            if limits["rate_configured"]:
                node_rate = int(limits["max_per_minute"])
        if image_base64 is not None:
            days = min(self.config.chat_image_days, self.config.public_room_log_retention_days)
            quota = self.config.chat_image_storage_mib * 1024 * 1024
            if not self._image_storage_available():
                raise SprawlNodeError("chat_images_disabled")
            # Check access before decoding, then recheck at insertion. Never hold
            # the SQLite writer lock through a multi-frame WebP encode.
            with self._connect(self.paths.runtime_db) as conn:
                if not self._images_enabled(conn):
                    raise SprawlNodeError("chat_images_disabled")
                self._require_room_membership(conn=conn, room_id=room_id,
                    participant_id=sender_participant_id, identity_id=sender_identity_id)
                if not self._room_policy_allows(conn, room_id=room_id, identity=sender_identity, action_key="speak"):
                    raise SprawlNodeError("room_policy_denied:speak")
            self._enforce_rate_limit(identity_id=sender_identity_id, action_id="chat_image",
                                     room_id=room_id, per_minute=node_rate)
            try:
                import sprawl_chat_images
            except ImportError:
                from . import sprawl_chat_images
            try:
                original, thumb = sprawl_chat_images.encode(image_base64)
            except ValueError as exc:
                raise SprawlNodeError(str(exc)) from exc
        message_id = _uuid()
        reach_row = None
        with self._connect(self.paths.runtime_db) as conn:
            if not is_system_authored:
                self._require_room_membership(
                    conn=conn,
                    room_id=room_id,
                    participant_id=sender_participant_id,
                    identity_id=sender_identity_id,
                )
                if not self._room_policy_allows(
                    conn,
                    room_id=room_id,
                    identity=sender_identity,
                    action_key="speak",
                ):
                    raise SprawlNodeError("room_policy_denied:speak")
                chat = _load_chat_reach()
                try:
                    mode = chat.normalize_mode(chat_mode)
                except chat.ChatReachError as exc:
                    raise SprawlNodeError(exc.code) from exc
                self._ensure_chat_reach_table(conn)
                place = self._chat_place(conn, sender_participant_id)
                origin = self._chat_origin(conn, place)
                parcel_chars = origin["max_chars"] if place is not None and origin["parcel_id"] else None
                parcel_rate = origin["max_per_minute"] if place is not None and origin["parcel_id"] else None
                eff_chars, _eff_rate = chat.effective_limits(
                    limits["max_chars"],
                    limits["max_per_minute"],
                    parcel_chars,
                    parcel_rate,
                )
                if len(spoken) > eff_chars:
                    raise SprawlNodeError(f"message_too_long:{len(spoken)}>{eff_chars}")
                if place is not None and origin["parcel_id"] and origin["max_per_minute"] is not None:
                    cap = min(int(origin["max_per_minute"]), int(limits["max_per_minute"]))
                    window = int(self.config.rate_limit_window_seconds or 60)
                    cutoff = (datetime.now(UTC) - timedelta(seconds=window)).isoformat()
                    prior = conn.execute(
                        """
                        SELECT COUNT(*) AS total
                        FROM chat_message_reach r
                        JOIN room_messages m ON m.message_id = r.message_id
                        WHERE m.sender_identity_id = ?
                          AND r.parcel_id = ?
                          AND m.timestamp >= ?
                        """,
                        (sender_identity_id, origin["parcel_id"], cutoff),
                    ).fetchone()
                    if prior and int(prior["total"]) >= cap:
                        raise SprawlNodeError("chat_frequency_exceeded")
                if place is not None:
                    reach_row = {
                        "mode": mode,
                        "parcel_id": origin["parcel_id"],
                        "x": place[0],
                        "y": place[1],
                        "z": place[2],
                        "emit_public": bool(origin["emit_public"]),
                    }
            self._enforce_rate_limit(
                identity_id=sender_identity_id,
                action_id="room_message",
                room_id=room_id,
                conn=conn,
                per_minute=None if is_system_authored else node_rate,
            )
            conn.execute(
                """
                INSERT INTO room_messages (
                    message_id, room_id, sender_participant_id, sender_identity_id,
                    sender_display_name, target, message_kind, body,
                    artifact_links_json, auth_proof, timestamp, is_system_authored
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    room_id,
                    sender_participant_id,
                    sender_identity_id,
                    sender_display_name,
                    target,
                    message_kind,
                    body if self.config.log_public_chat else "",
                    json.dumps(artifact_links or []),
                    "",
                    _utcnow(),
                    1 if is_system_authored else 0,
                ),
            )
            if image_base64 is not None:
                if not self._images_enabled(conn):
                    raise SprawlNodeError("chat_images_disabled")
                conn.execute("DELETE FROM chat_images WHERE expires_at <= ?", (_utcnow(),))
                used = conn.execute(
                    "SELECT COALESCE(SUM(length(original) + length(thumb)), 0) FROM chat_images"
                ).fetchone()[0]
                if used + len(original) + len(thumb) > quota:
                    raise SprawlNodeError("chat_image_storage_full")
                expires = (datetime.now(UTC) + timedelta(days=days)).isoformat()
                conn.execute("INSERT INTO chat_images VALUES (?, ?, ?, ?)",
                             (message_id, original, thumb, expires))
            if reach_row is not None:
                self._insert_chat_reach(conn, message_id, reach_row)
            conn.commit()
        return message_id

    def post_direct_message(
        self,
        *,
        room_id: str,
        sender_participant_id: str,
        sender_identity_id: str,
        recipient_participant_id: str,
        auth_proof: str,
        body_encrypted: str | None = None,
        delivery_metadata: dict[str, Any] | None = None,
    ) -> str:
        del room_id, sender_participant_id, sender_identity_id, recipient_participant_id
        del auth_proof, body_encrypted, delivery_metadata
        self._cleanup_dm_bodies()
        raise SprawlNodeError("direct_messages_not_on_nodes")

    def list_direct_messages(
        self,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        del room_id, participant_id, identity_id, auth_proof
        self._cleanup_dm_bodies()
        raise SprawlNodeError("direct_messages_not_on_nodes")

    def _is_node_owner(self, identity_id: str) -> bool:
        owner_id = str(self.config.registry_owner_identity_id or "").strip()
        return bool(owner_id) and owner_id == str(identity_id or "").strip()

    def _identity_has_artifact_group_grant(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        group_id: str,
    ) -> bool:
        group = conn.execute(
            """
            SELECT owner_identity_id, status
            FROM groups
            WHERE group_id = ?
            """,
            (group_id,),
        ).fetchone()
        if group is None or str(group["status"] or "") != "active":
            return False
        if str(group["owner_identity_id"] or "") == identity_id:
            return True
        member = conn.execute(
            """
            SELECT 1
            FROM group_memberships
            WHERE group_id = ? AND identity_id = ? AND membership_state = 'active'
            """,
            (group_id, identity_id),
        ).fetchone()
        return member is not None

    def _artifact_permission_allows(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        action: str,
        artifact_id: str = "",
    ) -> bool:
        if self._is_node_owner(identity_id):
            return True
        scoped_id = "" if action == "create" else str(artifact_id or "")
        if action != "create" and not scoped_id:
            return False
        rows = conn.execute(
            """
            SELECT subject_kind, subject_id
            FROM artifact_permission_grants
            WHERE artifact_id = ? AND action = ?
            """,
            (scoped_id, action),
        ).fetchall()
        for row in rows:
            kind = str(row["subject_kind"] or "")
            subject_id = str(row["subject_id"] or "")
            if kind == "identity" and subject_id == identity_id:
                return True
            if kind == "group" and self._identity_has_artifact_group_grant(
                conn,
                identity_id=identity_id,
                group_id=subject_id,
            ):
                return True
        return False

    def _require_artifact_permission(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        action: str,
        artifact_id: str = "",
    ) -> None:
        if not self._artifact_permission_allows(
            conn,
            identity_id=identity_id,
            action=action,
            artifact_id=artifact_id,
        ):
            raise SprawlNodeError(f"artifact_permission_denied:{action}")

    def _require_node_owner_artifact_admin(self, identity_id: str) -> None:
        if not self._is_node_owner(identity_id):
            raise SprawlNodeError("artifact_permission_denied:grant")

    def _normalize_artifact_grant(
        self,
        *,
        action: str,
        subject_kind: str,
        subject_id: str,
        artifact_id: str | None,
    ) -> tuple[str, str, str, str]:
        normalized_action = str(action or "").strip().lower()
        if normalized_action not in ARTIFACT_PERMISSION_ACTIONS:
            raise SprawlNodeError(f"invalid_artifact_action:{action}")
        normalized_kind = str(subject_kind or "").strip().lower()
        if normalized_kind not in ARTIFACT_SUBJECT_KINDS:
            raise SprawlNodeError(f"invalid_artifact_subject:{subject_kind}")
        normalized_subject = str(subject_id or "").strip()
        if not normalized_subject:
            raise SprawlNodeError("artifact_subject_missing")
        if normalized_action == "create":
            if str(artifact_id or "").strip():
                raise SprawlNodeError("artifact_grant_scope")
            return normalized_action, normalized_kind, normalized_subject, ""
        if normalized_action not in ARTIFACT_RECORD_ACTIONS:
            raise SprawlNodeError(f"invalid_artifact_action:{action}")
        normalized_artifact = str(artifact_id or "").strip()
        if not normalized_artifact:
            raise SprawlNodeError("artifact_grant_scope")
        return normalized_action, normalized_kind, normalized_subject, normalized_artifact

    def _artifact_grant_record(self, row: sqlite3.Row) -> dict[str, Any]:
        stored_artifact_id = str(row["artifact_id"] or "")
        return {
            "grant_id": str(row["grant_id"]),
            "artifact_id": stored_artifact_id or None,
            "action": str(row["action"]),
            "subject_kind": str(row["subject_kind"]),
            "subject_id": str(row["subject_id"]),
            "granted_by_identity_id": str(row["granted_by_identity_id"]),
            "created_at": str(row["created_at"]),
        }

    def _restore_carried_artifact_grants(
        self,
        conn: sqlite3.Connection,
        *,
        artifact_id: str,
        carried_grants: Any,
    ) -> int:
        """Re-attach the grants an artifact had before it was taken into inventory.

        Grants are stored per artifact instance, and take -> place reuses the same
        uuid, so without this the new instance silently starts with no grants.
        """
        if not isinstance(carried_grants, list):
            return 0
        restored = 0
        for item in carried_grants:
            if not isinstance(item, dict):
                continue
            action = str(item.get("action") or "").strip().lower()
            kind = str(item.get("subject_kind") or "").strip().lower()
            subject = str(item.get("subject_id") or "").strip()
            if action not in ARTIFACT_RECORD_ACTIONS or kind not in ARTIFACT_SUBJECT_KINDS or not subject:
                continue
            existing = conn.execute(
                """
                SELECT 1 FROM artifact_permission_grants
                WHERE artifact_id = ? AND action = ? AND subject_kind = ? AND subject_id = ?
                """,
                (artifact_id, action, kind, subject),
            ).fetchone()
            if existing is not None:
                continue
            grant_id = str(item.get("grant_id") or "").strip()
            if not grant_id or conn.execute(
                "SELECT 1 FROM artifact_permission_grants WHERE grant_id = ?",
                (grant_id,),
            ).fetchone():
                grant_id = _uuid()
            conn.execute(
                """
                INSERT INTO artifact_permission_grants (
                    grant_id, artifact_id, action, subject_kind, subject_id,
                    granted_by_identity_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    grant_id,
                    artifact_id,
                    action,
                    kind,
                    subject,
                    str(item.get("granted_by_identity_id") or ""),
                    str(item.get("created_at") or _utcnow()),
                ),
            )
            restored += 1
        return restored

    def _artifact_record(self, row: sqlite3.Row) -> dict[str, Any]:
        metadata = json.loads(row["metadata_json"] or "{}")
        room_id = str(row["room_id"] or "").strip() or None
        parcel_id = str(row["parcel_id"] or "").strip() or None
        location, rotation = _pose_from_row(row)
        return {
            "artifact_id": str(row["artifact_id"]),
            "scope": str(row["scope"] or "room"),
            "room_id": room_id,
            "parcel_id": parcel_id,
            "artifact_kind": str(row["artifact_kind"]),
            "title": str(row["title"]),
            "path": row["path"],
            "content_hash": row["content_hash"],
            "copyable": bool(int(row["copyable"] or 0)),
            "created_by_identity_id": str(row["created_by_identity_id"]),
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
            "location": location,
            "rotation": rotation,
            "metadata": metadata if isinstance(metadata, dict) else {},
        }

    def _load_artifact_row(self, conn: sqlite3.Connection, artifact_id: str) -> sqlite3.Row:
        row = conn.execute(
            """
            SELECT artifact_id, scope, room_id, parcel_id, artifact_kind, title, path, content_hash,
                   created_by_identity_id, created_at, updated_at, metadata_json, copyable, loc_x, loc_y, loc_z, rot_x, rot_y, rot_z
            FROM artifacts
            WHERE artifact_id = ?
            """,
            (artifact_id,),
        ).fetchone()
        if row is None:
            raise ArtifactNotFoundError(artifact_id)
        return row

    def _refuse_foreign_artifact_lock(
        self,
        conn: sqlite3.Connection,
        *,
        artifact_id: str,
        identity_id: str,
    ) -> None:
        now = _utcnow()
        lock = conn.execute(
            """
            SELECT locked_by_identity_id, expires_at
            FROM artifact_locks
            WHERE artifact_id = ?
            """,
            (artifact_id,),
        ).fetchone()
        if lock and str(lock["expires_at"]) > now and str(lock["locked_by_identity_id"]) != identity_id:
            raise ArtifactLockedError("artifact_locked")

    def _normalize_parcel_id(self, parcel_id: str) -> str:
        key = str(parcel_id or "").strip()
        if (
            not key
            or len(key) > 128
            or not key[0].isalnum()
            or any(not (char.isalnum() or char in "._-") for char in key)
        ):
            raise SprawlNodeError("invalid_parcel_id")
        return key

    def _normalize_artifact_placement(
        self,
        *,
        scope: str,
        room_id: str | None,
        parcel_id: str | None,
    ) -> tuple[str, str | None, str]:
        normalized = str(scope or "room").strip().lower()
        if normalized not in ARTIFACT_SCOPES:
            raise SprawlNodeError(f"invalid_artifact_scope:{scope}")
        room_key = str(room_id or "").strip()
        parcel_key = str(parcel_id or "").strip()
        if normalized == "node":
            if room_key or parcel_key:
                raise SprawlNodeError("artifact_scope_mismatch")
            return "node", None, ""
        if normalized == "parcel":
            if room_key or not parcel_key:
                raise SprawlNodeError("artifact_scope_mismatch")
            return "parcel", None, self._normalize_parcel_id(parcel_key)
        if not room_key or parcel_key:
            raise SprawlNodeError("artifact_scope_mismatch")
        return "room", room_key, ""

    def _require_parcel_row(self, conn: sqlite3.Connection, parcel_id: str) -> sqlite3.Row:
        row = conn.execute(
            f"""
            SELECT {PARCEL_COLUMNS}
            FROM parcels
            WHERE parcel_id = ?
            """,
            (parcel_id,),
        ).fetchone()
        if row is None:
            raise SprawlNodeError("parcel_not_found")
        return row

    def _parcel_edges(self, row: sqlite3.Row) -> dict[str, float] | None:
        if any(row[name] is None for name in ("min_x", "min_y", "max_x", "max_y")):
            return None
        return {
            "min_x": float(row["min_x"]),
            "min_y": float(row["min_y"]),
            "max_x": float(row["max_x"]),
            "max_y": float(row["max_y"]),
        }

    def _require_rezzed_point(
        self,
        row: sqlite3.Row,
        *,
        x: Any,
        y: Any,
        z: Any,
    ) -> tuple[float, float, float]:
        """Meters. The footprint is x and y. Height stays inside the node."""
        point = (
            _finite_coordinate(x, "invalid_artifact_location"),
            _finite_coordinate(y, "invalid_artifact_location"),
            _finite_coordinate(z, "invalid_artifact_location"),
        )
        edges = self._parcel_edges(row)
        if edges is None:
            raise SprawlNodeError("parcel_edges_missing")
        inside_footprint = (
            edges["min_x"] <= point[0] <= edges["max_x"]
            and edges["min_y"] <= point[1] <= edges["max_y"]
        )
        bounds = self.get_node_settings()["node_bounds"]
        inside_height = float(bounds["min_z"]) <= point[2] <= float(bounds["max_z"])
        if not inside_footprint or not inside_height:
            raise SprawlNodeError("artifact_outside_parcel")
        return point

    def _next_artifact_pose(
        self,
        conn: sqlite3.Connection,
        row: sqlite3.Row,
        *,
        x: Any,
        y: Any,
        z: Any,
        rotation_x: Any,
        rotation_y: Any,
        rotation_z: Any,
    ) -> tuple[Any, ...]:
        """Leave a document pose alone. A rezzed edit can move, turn, or both."""
        location_named = sum(value is not None for value in (x, y, z))
        rotation_values = (rotation_x, rotation_y, rotation_z)
        rotation_named = any(value is not None for value in rotation_values)
        if location_named == 0 and not rotation_named:
            return _raw_pose(row)
        if str(row["scope"] or "") != "parcel" or not str(row["parcel_id"] or "").strip():
            raise SprawlNodeError("artifact_not_rezzed")
        if location_named not in (0, 3):
            raise SprawlNodeError("artifact_location_incomplete")
        stored_location, stored_rotation = _pose_from_row(row)
        if location_named == 3:
            parcel_row = self._require_parcel_row(conn, str(row["parcel_id"]))
            point = self._require_rezzed_point(parcel_row, x=x, y=y, z=z)
        elif stored_location is None:
            raise SprawlNodeError("artifact_location_missing")
        else:
            point = (stored_location["x"], stored_location["y"], stored_location["z"])
        base = stored_rotation or {"x": 0.0, "y": 0.0, "z": 0.0}
        named = {"x": rotation_x, "y": rotation_y, "z": rotation_z}
        rotation = tuple(
            _normalize_degrees(base[axis] if named[axis] is None else named[axis])
            for axis in ("x", "y", "z")
        )
        return (*point, *rotation)

    def _parcel_edge_tuple(self, row: sqlite3.Row) -> tuple[float, float, float, float] | None:
        edges = self._parcel_edges(row)
        if edges is None:
            return None
        return (edges["min_x"], edges["min_y"], edges["max_x"], edges["max_y"])

    def _parcel_record(self, row: sqlite3.Row) -> dict[str, Any]:
        metadata = json.loads(row["metadata_json"] or "{}")
        return {
            "parcel_id": str(row["parcel_id"]),
            "node_ref": {
                "node_id": self.config.node_id,
                "display_name": self.config.display_name,
                "registry_path": ("/nodes/" + quote(self.config.node_id, safe="")
                                  if self._registry_backed_enabled() else None),
            },
            "title": str(row["title"]),
            "created_by_identity_id": str(row["created_by_identity_id"]),
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
            "metadata": metadata if isinstance(metadata, dict) else {},
            "edges": self._parcel_edges(row),
            "chat": _load_chat_reach().read_parcel_chat(metadata if isinstance(metadata, dict) else {}),
        }

    def _normalize_parcel_edges(
        self,
        *,
        min_x: float,
        min_y: float,
        max_x: float,
        max_y: float,
    ) -> tuple[float, float, float, float]:
        """A parcel edge is the footprint. The column runs the full height of the node."""
        try:
            edges = (float(min_x), float(min_y), float(max_x), float(max_y))
        except (TypeError, ValueError) as exc:
            raise SprawlNodeError("invalid_parcel_edges") from exc
        if not all(math.isfinite(value) for value in edges) or edges[2] <= edges[0] or edges[3] <= edges[1]:
            raise SprawlNodeError("invalid_parcel_edges")
        node_bounds = self.get_node_settings()["node_bounds"]
        if (
            edges[0] < float(node_bounds["min_x"])
            or edges[2] > float(node_bounds["max_x"])
            or edges[1] < float(node_bounds["min_y"])
            or edges[3] > float(node_bounds["max_y"])
        ):
            raise SprawlNodeError("parcel_outside_node")
        return edges

    def _assert_parcel_edges_free(
        self,
        conn: sqlite3.Connection,
        *,
        edges: tuple[float, float, float, float],
        exclude_parcel_id: str,
    ) -> None:
        rows = conn.execute(
            """
            SELECT parcel_id, min_x, min_y, max_x, max_y
            FROM parcels
            WHERE parcel_id != ?
              AND min_x IS NOT NULL AND min_y IS NOT NULL
              AND max_x IS NOT NULL AND max_y IS NOT NULL
            """,
            (exclude_parcel_id,),
        ).fetchall()
        for row in rows:
            other = (float(row["min_x"]), float(row["min_y"]), float(row["max_x"]), float(row["max_y"]))
            if _parcel_footprints_overlap(edges, other):
                raise SprawlNodeError(f"parcel_edges_overlap:{row['parcel_id']}")

    def _refuse_parcel_land_lock(self, conn: sqlite3.Connection, parcel_id: str) -> None:
        if _FOR_RENT.create_blocked(conn, parcel_id):
            raise RoomStateError("walls_locked")
        for lock in _RENTAL.active_locks(conn):
            if str(lock.get("parcel_id") or "") == parcel_id:
                raise RoomStateError("rented_room_locked")


    def _ensure_land_under_room(
        self,
        conn: sqlite3.Connection,
        room_id: str,
        owner_identity_id: str,
    ) -> str:
        """One land column for a room the desk treats as a parcel.

        An existing column with this room id is kept. A column that already
        covers the room center is kept too. Edges outside the node, or edges
        that overlap other land, leave the room without a new column.
        The caller commits. A read does not call this.
        """
        room_key = str(room_id or "").strip()
        if not room_key or not self._parcel_table(conn):
            return ""
        try:
            room_key = self._normalize_parcel_id(room_key)
        except SprawlNodeError:
            return ""
        existing = conn.execute(
            "SELECT parcel_id FROM parcels WHERE parcel_id = ?",
            (room_key,),
        ).fetchone()
        if existing is not None:
            return room_key
        room = conn.execute(
            """
            SELECT title, min_x, min_y, max_x, max_y
            FROM rooms
            WHERE room_id = ? AND status != 'deleted'
            """,
            (room_key,),
        ).fetchone()
        if room is None or room["min_x"] is None or room["min_y"] is None:
            return ""
        if room["max_x"] is None or room["max_y"] is None:
            return ""
        try:
            edges = self._normalize_parcel_edges(
                min_x=float(room["min_x"]),
                min_y=float(room["min_y"]),
                max_x=float(room["max_x"]),
                max_y=float(room["max_y"]),
            )
            center = self._parcel_id_at(conn, (edges[0] + edges[2]) / 2, (edges[1] + edges[3]) / 2)
            if center:
                return center
            self._assert_parcel_edges_free(conn, edges=edges, exclude_parcel_id=room_key)
        except SprawlNodeError:
            return ""
        title = str(room["title"] or "").strip() or "Parcel"
        now = _utcnow()
        conn.execute(
            """
            INSERT INTO parcels (
                parcel_id, title, created_by_identity_id, created_at, updated_at, metadata_json,
                min_x, min_y, max_x, max_y
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                room_key,
                title,
                str(owner_identity_id or ""),
                now,
                now,
                "{}",
                edges[0],
                edges[1],
                edges[2],
                edges[3],
            ),
        )
        return room_key

    def _follow_room_land(
        self,
        conn: sqlite3.Connection,
        room_id: str,
        bounds: tuple[float, float, float, float, float, float],
        *,
        strict: bool = True,
    ) -> None:
        """Move the column that shares this room id onto the room footprint.

        No matching column stays absent. The same footprint is left alone.
        A move sends placed documents back to inventory, the same as an edge edit.
        Startup passes strict False so a bad overlap cannot stop the node.
        """
        room_key = str(room_id or "").strip()
        if not room_key or not self._parcel_table(conn):
            return
        row = conn.execute(
            """
            SELECT min_x, min_y, max_x, max_y
            FROM parcels
            WHERE parcel_id = ?
            """,
            (room_key,),
        ).fetchone()
        if row is None:
            return
        try:
            edges = self._normalize_parcel_edges(
                min_x=float(bounds[0]),
                min_y=float(bounds[1]),
                max_x=float(bounds[3]),
                max_y=float(bounds[4]),
            )
        except (TypeError, ValueError, SprawlNodeError):
            if strict:
                raise
            return
        current = None
        if None not in (row["min_x"], row["min_y"], row["max_x"], row["max_y"]):
            current = (float(row["min_x"]), float(row["min_y"]), float(row["max_x"]), float(row["max_y"]))
        if current == edges:
            return
        try:
            self._assert_parcel_edges_free(conn, edges=edges, exclude_parcel_id=room_key)
            self._release_parcel_artifacts(conn, parcel_id=room_key, reason="parcel_edges")
            conn.execute(
                """
                UPDATE parcels
                SET min_x = ?, min_y = ?, max_x = ?, max_y = ?, updated_at = ?
                WHERE parcel_id = ?
                """,
                (*edges, _utcnow(), room_key),
            )
        except (SprawlNodeError, RoomStateError):
            if strict:
                raise

    def _place_artifact_in_inventory(
        self,
        conn: sqlite3.Connection,
        *,
        artifact_id: str,
        artifact_kind: str,
        title: str,
        path: str | None,
        content_hash: str | None,
        scope: str,
        room_id: str | None,
        parcel_id: str,
        placed_by_identity_id: str,
        owner_identity_id: str,
        source_artifact_id: str,
        reason: str,
        metadata_json: str,
        copyable: bool = False,
        carried_grants: list[dict[str, Any]] | None = None,
    ) -> str:
        """An artifact in inventory is an object with no room. Ownership stays with the holder."""
        now = _utcnow()
        object_id = _uuid()
        try:
            carried = json.loads(metadata_json or "{}")
        except json.JSONDecodeError:
            carried = {}
        if not isinstance(carried, dict):
            carried = {}
        metadata = {
            "artifact_id": artifact_id,
            "source_artifact_id": source_artifact_id,
            "artifact_kind": artifact_kind,
            "content_hash": content_hash,
            "path": path,
            "scope": scope,
            "room_id": room_id,
            "parcel_id": parcel_id or None,
            "placed_by_identity_id": placed_by_identity_id,
            "intake_reason": reason,
            "copyable": bool(copyable),
            "artifact_metadata": carried,
        }
        if carried_grants:
            metadata["carried_artifact_grants"] = carried_grants
        for key in ("plugin_id", "definition_id", "definition_type"):
            value = carried.get(key)
            if isinstance(value, str) and value.strip():
                metadata[key] = value.strip()
        state = {
            "title": title,
            "artifact_kind": artifact_kind,
            "content_hash": content_hash,
            "path": path,
            "copyable": bool(copyable),
        }
        conn.execute(
            """
            INSERT INTO objects (
                object_id, room_id, owner_identity_id, object_kind, display_name,
                state_json, metadata_json, created_at, updated_at
            ) VALUES (?, NULL, ?, 'artifact', ?, ?, ?, ?, ?)
            """,
            (
                object_id,
                owner_identity_id,
                title,
                json.dumps(state, sort_keys=True),
                json.dumps(metadata, sort_keys=True),
                now,
                now,
            ),
        )
        object_row = conn.execute(
            """
            SELECT object_id, room_id, owner_identity_id, object_kind, display_name,
                   state_json, metadata_json, created_at, updated_at
            FROM objects
            WHERE object_id = ?
            """,
            (object_id,),
        ).fetchone()
        assert object_row is not None
        self._ensure_object_asset_records(conn, object_row)
        return object_id

    def _release_parcel_artifacts(
        self,
        conn: sqlite3.Connection,
        *,
        parcel_id: str,
        reason: str,
    ) -> list[dict[str, Any]]:
        """Send each placed parcel document to the inventory of the identity that placed it."""
        rows = conn.execute(
            """
            SELECT artifact_id, scope, room_id, parcel_id, artifact_kind, title, path, content_hash,
                   created_by_identity_id, created_at, updated_at, metadata_json, copyable, loc_x, loc_y, loc_z, rot_x, rot_y, rot_z
            FROM artifacts
            WHERE scope = 'parcel' AND parcel_id = ?
            ORDER BY created_at ASC, artifact_id ASC
            """,
            (parcel_id,),
        ).fetchall()
        released: list[dict[str, Any]] = []
        for row in rows:
            artifact_id = str(row["artifact_id"])
            owner_id = str(row["created_by_identity_id"])
            object_id = self._place_artifact_in_inventory(
                conn,
                artifact_id=artifact_id,
                artifact_kind=str(row["artifact_kind"]),
                title=str(row["title"]),
                path=row["path"],
                content_hash=row["content_hash"],
                scope="parcel",
                room_id=None,
                parcel_id=parcel_id,
                placed_by_identity_id=owner_id,
                owner_identity_id=owner_id,
                source_artifact_id=artifact_id,
                reason=reason,
                metadata_json=str(row["metadata_json"] or "{}"),
                copyable=bool(int(row["copyable"] or 0)),
            )
            conn.execute(
                "DELETE FROM artifact_permission_grants WHERE artifact_id = ?",
                (artifact_id,),
            )
            conn.execute("DELETE FROM artifact_locks WHERE artifact_id = ?", (artifact_id,))
            conn.execute("DELETE FROM artifacts WHERE artifact_id = ?", (artifact_id,))
            released.append(
                {
                    "artifact_id": artifact_id,
                    "title": str(row["title"]),
                    "owner_identity_id": owner_id,
                    "inventory_object_id": object_id,
                }
            )
        return released

    def _artifact_storage_dir(self, *, scope: str, room_id: str | None, parcel_id: str) -> Path:
        if scope == "node":
            return self.paths.sprawl_home / "artifacts" / "node"
        if scope == "parcel":
            return self.paths.sprawl_home / "artifacts" / "parcels" / parcel_id
        return self.paths.rooms_dir / str(room_id) / "artifacts"

    def register_parcel(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        title: str,
        parcel_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        min_x: float | None = None,
        min_y: float | None = None,
        max_x: float | None = None,
        max_y: float | None = None,
    ) -> dict[str, Any]:
        """Name a parcel. Edges, when set, are the column footprint and do not store height."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        self._require_node_owner_artifact_admin(identity_id)
        parcel_title = str(title or "").strip()
        if not parcel_title:
            raise SprawlNodeError("parcel_title_missing")
        supplied = (min_x, min_y, max_x, max_y)
        edges = None
        if any(value is not None for value in supplied):
            if any(value is None for value in supplied):
                raise SprawlNodeError("parcel_edges_incomplete")
            edges = self._normalize_parcel_edges(min_x=min_x, min_y=min_y, max_x=max_x, max_y=max_y)
        parcel_key = self._normalize_parcel_id(parcel_id) if str(parcel_id or "").strip() else _uuid()
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            existing = conn.execute(
                f"""
                SELECT {PARCEL_COLUMNS}
                FROM parcels
                WHERE parcel_id = ?
                """,
                (parcel_key,),
            ).fetchone()
            if existing is not None:
                return self._parcel_record(existing)
            if edges is not None:
                self._assert_parcel_edges_free(conn, edges=edges, exclude_parcel_id=parcel_key)
            conn.execute(
                """
                INSERT INTO parcels (
                    parcel_id, title, created_by_identity_id, created_at, updated_at, metadata_json,
                    min_x, min_y, max_x, max_y
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    parcel_key,
                    parcel_title,
                    identity_id,
                    now,
                    now,
                    json.dumps(metadata or {}, sort_keys=True),
                    None if edges is None else edges[0],
                    None if edges is None else edges[1],
                    None if edges is None else edges[2],
                    None if edges is None else edges[3],
                ),
            )
            conn.commit()
            row = self._require_parcel_row(conn, parcel_key)
        return self._parcel_record(row)

    def list_parcels(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                f"""
                SELECT {PARCEL_COLUMNS}
                FROM parcels
                ORDER BY created_at ASC, parcel_id ASC
                """
            ).fetchall()
        return [self._parcel_record(row) for row in rows]

    def update_parcel_edges(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        parcel_id: str,
        min_x: float,
        min_y: float,
        max_x: float,
        max_y: float,
    ) -> dict[str, Any]:
        """Clear parcel artifacts, then store the new footprint.

        Documents go to the inventory of the identity that placed them before the
        edges change. An unchanged footprint does not clear them.
        """
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        self._require_node_owner_artifact_admin(identity_id)
        parcel_key = self._normalize_parcel_id(parcel_id)
        edges = self._normalize_parcel_edges(min_x=min_x, min_y=min_y, max_x=max_x, max_y=max_y)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._require_parcel_row(conn, parcel_key)
            self._refuse_parcel_land_lock(conn, parcel_key)
            self._assert_parcel_edges_free(conn, edges=edges, exclude_parcel_id=parcel_key)
            cleared: list[dict[str, Any]] = []
            if self._parcel_edge_tuple(row) != edges:
                cleared = self._release_parcel_artifacts(conn, parcel_id=parcel_key, reason="parcel_edges")
                conn.execute(
                    """
                    UPDATE parcels
                    SET min_x = ?, min_y = ?, max_x = ?, max_y = ?, updated_at = ?
                    WHERE parcel_id = ?
                    """,
                    (*edges, _utcnow(), parcel_key),
                )
                conn.commit()
                row = self._require_parcel_row(conn, parcel_key)
        recorded = self._parcel_record(row)
        recorded["cleared_artifacts"] = cleared
        return recorded

    def delete_parcel(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        parcel_id: str,
    ) -> dict[str, Any]:
        """Delete the parcel and send each placed document to the placer's inventory."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        self._require_node_owner_artifact_admin(identity_id)
        parcel_key = self._normalize_parcel_id(parcel_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_parcel_row(conn, parcel_key)
            self._refuse_parcel_land_lock(conn, parcel_key)
            returned = self._release_parcel_artifacts(conn, parcel_id=parcel_key, reason="parcel_deleted")
            conn.execute("DELETE FROM parcels WHERE parcel_id = ?", (parcel_key,))
            conn.commit()
        return {
            "deleted": True,
            "parcel_id": parcel_key,
            "returned_artifacts": returned,
        }

    def list_owner_inventory(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT objects.object_id, objects.owner_identity_id, objects.object_kind,
                       objects.display_name, objects.room_id, objects.state_json, objects.metadata_json,
                       objects.created_at,
                       asset_possession_records.location_type, asset_possession_records.location_ref
                FROM objects
                JOIN asset_possession_records
                  ON asset_possession_records.asset_class = ?
                 AND asset_possession_records.asset_id = objects.object_id
                 AND asset_possession_records.effective_until IS NULL
                WHERE objects.owner_identity_id = ?
                  AND asset_possession_records.location_type = 'owner_inventory'
                  AND asset_possession_records.location_ref = ?
                ORDER BY objects.created_at ASC, objects.object_id ASC
                """,
                (ASSET_CLASS_OBJECT, identity_id, identity_id),
            ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            metadata = json.loads(row["metadata_json"] or "{}")
            state = json.loads(row["state_json"] or "{}")
            items.append(
                {
                    "object_id": str(row["object_id"]),
                    "owner_identity_id": str(row["owner_identity_id"]),
                    "object_kind": str(row["object_kind"]),
                    "display_name": str(row["display_name"]),
                    "room_id": row["room_id"],
                    "location_type": str(row["location_type"]),
                    "location_ref": str(row["location_ref"]),
                    "state": state if isinstance(state, dict) else {},
                    "metadata": metadata if isinstance(metadata, dict) else {},
                    "created_at": str(row["created_at"]),
                }
            )
        return items

    def _inventory_folders_call(self, identity_id: str, participant_id: str, auth_proof: str, work):
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        folders = _load_inventory_folders()
        conn = self._connect(self.paths.runtime_db)
        try:
            result = work(folders, conn)
            conn.commit()
        except folders.InventoryFolderError as exc:
            conn.rollback()
            raise SprawlNodeError(str(exc)) from exc
        except Exception:
            conn.rollback()
            raise
        return result

    def list_inventory_skeleton(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """Folders only. object is the system folder, and this payload has no items."""
        return self._inventory_folders_call(
            identity_id,
            participant_id,
            auth_proof,
            lambda folders, conn: folders.list_skeleton(conn, identity_id),
        )

    def list_inventory_folder(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        path: str,
    ) -> dict[str, Any]:
        """Items directly in one folder. Child folders stay out of this page."""
        return self._inventory_folders_call(
            identity_id,
            participant_id,
            auth_proof,
            lambda folders, conn: folders.list_folder(conn, identity_id, path),
        )

    def create_inventory_folder(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        parent_path: str,
        name: str,
    ) -> dict[str, Any]:
        def work(folders, conn):
            folder = folders.create_folder(
                conn,
                identity_id,
                parent_path=parent_path,
                name=name,
            )
            listed = folders.list_skeleton(conn, identity_id)
            listed["folder"] = folder
            return listed

        return self._inventory_folders_call(identity_id, participant_id, auth_proof, work)

    def move_inventory_item(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        object_id: str,
        folder_path: str,
    ) -> dict[str, Any]:
        def work(folders, conn):
            item = folders.move_item(
                conn,
                identity_id,
                object_id=object_id,
                folder_path=folder_path,
            )
            return {"item": item}

        return self._inventory_folders_call(identity_id, participant_id, auth_proof, work)

    def copy_inventory_into(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        object_id: str,
        folder_path: str,
    ) -> dict[str, Any]:
        def work(folders, conn):
            def ensure(row):
                self._ensure_object_asset_records(conn, row)

            item = folders.copy_item(
                conn,
                identity_id,
                object_id=object_id,
                folder_path=folder_path,
                new_object_id=_uuid(),
                ensure_assets=ensure,
            )
            return {"item": item}

        return self._inventory_folders_call(identity_id, participant_id, auth_proof, work)

    def create_inventory_item(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        folder_path: str,
        plugin_id: str,
        definition_id: str,
        definition_type: str,
        name: str,
        template: dict[str, Any] | None = None,
        content_hash: str | None = None,
    ) -> dict[str, Any]:
        """One entry from the type template. The reply is the header, not the body."""

        def work(folders, conn):
            def ensure(row):
                self._ensure_object_asset_records(conn, row)

            item = folders.create_typed_item(
                conn,
                identity_id,
                folder_path=folder_path,
                plugin_id=plugin_id,
                definition_id=definition_id,
                definition_type=definition_type,
                name=name,
                template=template,
                content_hash=content_hash,
                new_object_id=_uuid(),
                ensure_assets=ensure,
            )
            return {"item": item}

        return self._inventory_folders_call(identity_id, participant_id, auth_proof, work)

    def edit_inventory_item(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        object_id: str,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        """Fork this entry when the body changes. Other copies keep the old hash."""

        def work(folders, conn):
            item = folders.edit_typed_item(
                conn,
                identity_id,
                object_id=object_id,
                body=body,
            )
            return {"item": item}

        return self._inventory_folders_call(identity_id, participant_id, auth_proof, work)

    def read_inventory_content(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        content_hash: str,
    ) -> dict[str, Any]:
        """The body for a hash this identity holds."""

        def work(folders, conn):
            return folders.read_content(conn, identity_id, content_hash)

        return self._inventory_folders_call(identity_id, participant_id, auth_proof, work)

    def register_artifact(
        self,
        *,
        created_by_identity_id: str,
        artifact_kind: str,
        title: str,
        participant_id: str,
        auth_proof: str,
        room_id: str | None = None,
        scope: str = "room",
        parcel_id: str | None = None,
        relative_path: str | None = None,
        content_hash: str | None = None,
        metadata: dict[str, Any] | None = None,
        copyable: bool = False,
    ) -> str:
        placement, room_key, parcel_key = self._normalize_artifact_placement(
            scope=scope,
            room_id=room_id,
            parcel_id=parcel_id,
        )
        self._require_identity(created_by_identity_id)
        if placement == "room":
            self._require_room(str(room_key))
        if not str(participant_id or "").strip() or not str(auth_proof or "").strip():
            raise AuthProofError("missing_auth_proof")
        self._require_auth(
            auth_proof,
            participant_id=participant_id,
            identity_id=created_by_identity_id,
        )
        artifact_id = _uuid()
        with self._connect(self.paths.runtime_db) as conn:
            if placement == "room":
                self._require_room_membership(
                    conn=conn,
                    room_id=str(room_key),
                    participant_id=participant_id,
                    identity_id=created_by_identity_id,
                )
            if placement == "parcel":
                self._require_parcel_row(conn, parcel_key)
            self._require_artifact_permission(
                conn,
                identity_id=created_by_identity_id,
                action="create",
            )
            self._enforce_rate_limit(
                identity_id=created_by_identity_id,
                action_id="artifact_register",
                room_id=room_key,
                conn=conn,
            )
            conn.execute(
                """
                INSERT INTO artifacts (
                    artifact_id, scope, room_id, parcel_id, artifact_kind, title, path, content_hash,
                    created_by_identity_id, created_at, updated_at, metadata_json, copyable, loc_x, loc_y, loc_z, rot_x, rot_y, rot_z
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    artifact_id,
                    placement,
                    room_key,
                    parcel_key,
                    artifact_kind,
                    title,
                    relative_path,
                    content_hash,
                    created_by_identity_id,
                    _utcnow(),
                    _utcnow(),
                    json.dumps(metadata or {}),
                    1 if copyable else 0,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                ),
            )
            conn.commit()
        artifact_dir = self._artifact_storage_dir(
            scope=placement,
            room_id=room_key,
            parcel_id=parcel_key,
        )
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_id

    def grant_artifact_permission(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        action: str,
        subject_kind: str,
        subject_id: str,
        artifact_id: str | None = None,
    ) -> dict[str, Any]:
        """Node owner grants one artifact action to one group or one user."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        self._require_node_owner_artifact_admin(identity_id)
        normalized_action, normalized_kind, normalized_subject, stored_artifact_id = self._normalize_artifact_grant(
            action=action,
            subject_kind=subject_kind,
            subject_id=subject_id,
            artifact_id=artifact_id,
        )
        if normalized_kind == "identity":
            self._require_identity(normalized_subject)
        else:
            self._require_group(normalized_subject)
        if stored_artifact_id:
            self._require_artifact(stored_artifact_id)
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            existing = conn.execute(
                """
                SELECT grant_id, artifact_id, action, subject_kind, subject_id,
                       granted_by_identity_id, created_at
                FROM artifact_permission_grants
                WHERE artifact_id = ? AND action = ? AND subject_kind = ? AND subject_id = ?
                """,
                (stored_artifact_id, normalized_action, normalized_kind, normalized_subject),
            ).fetchone()
            if existing is not None:
                return self._artifact_grant_record(existing)
            grant_id = _uuid()
            conn.execute(
                """
                INSERT INTO artifact_permission_grants (
                    grant_id, artifact_id, action, subject_kind, subject_id,
                    granted_by_identity_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    grant_id,
                    stored_artifact_id,
                    normalized_action,
                    normalized_kind,
                    normalized_subject,
                    identity_id,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute(
                """
                SELECT grant_id, artifact_id, action, subject_kind, subject_id,
                       granted_by_identity_id, created_at
                FROM artifact_permission_grants
                WHERE grant_id = ?
                """,
                (grant_id,),
            ).fetchone()
        assert row is not None
        return self._artifact_grant_record(row)

    def revoke_artifact_permission(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        action: str,
        subject_kind: str,
        subject_id: str,
        artifact_id: str | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        self._require_node_owner_artifact_admin(identity_id)
        normalized_action, normalized_kind, normalized_subject, stored_artifact_id = self._normalize_artifact_grant(
            action=action,
            subject_kind=subject_kind,
            subject_id=subject_id,
            artifact_id=artifact_id,
        )
        with self._connect(self.paths.runtime_db) as conn:
            deleted = conn.execute(
                """
                DELETE FROM artifact_permission_grants
                WHERE artifact_id = ? AND action = ? AND subject_kind = ? AND subject_id = ?
                """,
                (stored_artifact_id, normalized_action, normalized_kind, normalized_subject),
            ).rowcount
            conn.commit()
        if not deleted:
            raise SprawlNodeError("artifact_grant_not_found")
        return {
            "revoked": True,
            "artifact_id": stored_artifact_id or None,
            "action": normalized_action,
            "subject_kind": normalized_kind,
            "subject_id": normalized_subject,
        }

    def list_artifact_permissions(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        artifact_id: str | None = None,
    ) -> list[dict[str, Any]]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        self._require_node_owner_artifact_admin(identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            if artifact_id is None:
                rows = conn.execute(
                    """
                    SELECT grant_id, artifact_id, action, subject_kind, subject_id,
                           granted_by_identity_id, created_at
                    FROM artifact_permission_grants
                    ORDER BY created_at ASC, grant_id ASC
                    """
                ).fetchall()
            else:
                stored_artifact_id = str(artifact_id or "").strip()
                rows = conn.execute(
                    """
                    SELECT grant_id, artifact_id, action, subject_kind, subject_id,
                           granted_by_identity_id, created_at
                    FROM artifact_permission_grants
                    WHERE artifact_id = ?
                    ORDER BY created_at ASC, grant_id ASC
                    """,
                    (stored_artifact_id,),
                ).fetchall()
        return [self._artifact_grant_record(row) for row in rows]

    def read_artifact(
        self,
        *,
        artifact_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._load_artifact_row(conn, artifact_id)
            self._require_artifact_permission(
                conn,
                identity_id=identity_id,
                action="read",
                artifact_id=artifact_id,
            )
        return self._artifact_record(row)

    def list_room_artifacts(
        self,
        *,
        room_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        self._require_room(room_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        visible: list[dict[str, Any]] = []
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT artifact_id, scope, room_id, parcel_id, artifact_kind, title, path, content_hash,
                       created_by_identity_id, created_at, updated_at, metadata_json, copyable, loc_x, loc_y, loc_z, rot_x, rot_y, rot_z
                FROM artifacts
                WHERE room_id = ? AND scope = 'room'
                ORDER BY created_at ASC, artifact_id ASC
                """,
                (room_id,),
            ).fetchall()
            for row in rows:
                if self._artifact_permission_allows(
                    conn,
                    identity_id=identity_id,
                    action="read",
                    artifact_id=str(row["artifact_id"]),
                ):
                    visible.append(self._artifact_record(row))
        return visible

    def _list_scoped_artifacts(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        scope: str,
        parcel_id: str = "",
    ) -> list[dict[str, Any]]:
        if scope == "parcel":
            rows = conn.execute(
                """
                SELECT artifact_id, scope, room_id, parcel_id, artifact_kind, title, path, content_hash,
                       created_by_identity_id, created_at, updated_at, metadata_json, copyable, loc_x, loc_y, loc_z, rot_x, rot_y, rot_z
                FROM artifacts
                WHERE scope = 'parcel' AND parcel_id = ?
                ORDER BY created_at ASC, artifact_id ASC
                """,
                (parcel_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT artifact_id, scope, room_id, parcel_id, artifact_kind, title, path, content_hash,
                       created_by_identity_id, created_at, updated_at, metadata_json, copyable, loc_x, loc_y, loc_z, rot_x, rot_y, rot_z
                FROM artifacts
                WHERE scope = 'node'
                ORDER BY created_at ASC, artifact_id ASC
                """
            ).fetchall()
        visible: list[dict[str, Any]] = []
        for row in rows:
            if self._artifact_permission_allows(
                conn,
                identity_id=identity_id,
                action="read",
                artifact_id=str(row["artifact_id"]),
            ):
                visible.append(self._artifact_record(row))
        return visible

    def list_node_artifacts(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            return self._list_scoped_artifacts(conn, identity_id=identity_id, scope="node")

    def list_parcel_artifacts(
        self,
        *,
        parcel_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        parcel_key = self._normalize_parcel_id(parcel_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_parcel_row(conn, parcel_key)
            return self._list_scoped_artifacts(
                conn,
                identity_id=identity_id,
                scope="parcel",
                parcel_id=parcel_key,
            )

    def update_artifact(
        self,
        *,
        artifact_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        title: str | None = None,
        relative_path: str | None = None,
        content_hash: str | None = None,
        metadata: dict[str, Any] | None = None,
        copyable: bool | None = None,
        x: float | None = None,
        y: float | None = None,
        z: float | None = None,
        rotation_x: float | None = None,
        rotation_y: float | None = None,
        rotation_z: float | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._load_artifact_row(conn, artifact_id)
            self._require_artifact_permission(
                conn,
                identity_id=identity_id,
                action="edit",
                artifact_id=artifact_id,
            )
            self._refuse_foreign_artifact_lock(conn, artifact_id=artifact_id, identity_id=identity_id)
            self._enforce_rate_limit(
                identity_id=identity_id,
                action_id="artifact_update",
                room_id=row["room_id"] or None,
                conn=conn,
            )
            next_pose = self._next_artifact_pose(
                conn,
                row,
                x=x,
                y=y,
                z=z,
                rotation_x=rotation_x,
                rotation_y=rotation_y,
                rotation_z=rotation_z,
            )
            next_title = str(row["title"] if title is None else title)
            if not next_title.strip():
                raise SprawlNodeError("artifact_title_missing")
            next_path = row["path"] if relative_path is None else relative_path
            next_hash = row["content_hash"] if content_hash is None else content_hash
            next_metadata = row["metadata_json"] if metadata is None else json.dumps(metadata, sort_keys=True)
            next_copyable = int(row["copyable"] or 0) if copyable is None else (1 if copyable else 0)
            conn.execute(
                """
                UPDATE artifacts
                SET title = ?, path = ?, content_hash = ?, metadata_json = ?, copyable = ?,
                    loc_x = ?, loc_y = ?, loc_z = ?, rot_x = ?, rot_y = ?, rot_z = ?,
                    updated_at = ?
                WHERE artifact_id = ?
                """,
                (
                    next_title,
                    next_path,
                    next_hash,
                    next_metadata,
                    next_copyable,
                    *next_pose,
                    _utcnow(),
                    artifact_id,
                ),
            )
            conn.commit()
            updated = self._load_artifact_row(conn, artifact_id)
        return self._artifact_record(updated)


    def _consume_inventory_object(self, conn: sqlite3.Connection, object_id: str) -> None:
        """Drop an inventory object so the same artifact can be rezzed."""
        _load_inventory_folders().clear_item_folder(conn, object_id)
        for table in (
            "asset_ownership_records",
            "asset_possession_records",
            "asset_control_grants",
            "asset_custody_records",
            "asset_role_events",
        ):
            conn.execute(
                f"DELETE FROM {table} WHERE asset_class = ? AND asset_id = ?",
                (ASSET_CLASS_OBJECT, object_id),
            )
        conn.execute(
            "DELETE FROM spatial_positions WHERE entity_kind = 'object' AND entity_id = ?",
            (object_id,),
        )
        conn.execute("DELETE FROM object_channel_events WHERE object_id = ?", (object_id,))
        conn.execute("DELETE FROM objects WHERE object_id = ?", (object_id,))

    def _inventory_copyable(self, metadata: dict[str, Any], state: dict[str, Any]) -> bool:
        if "copyable" in metadata:
            return bool(metadata["copyable"])
        if "copyable" in state:
            return bool(state["copyable"])
        return False

    def _require_inventory_artifact(
        self,
        conn: sqlite3.Connection,
        *,
        object_id: str,
        identity_id: str,
    ) -> tuple[sqlite3.Row, dict[str, Any], dict[str, Any]]:
        row = conn.execute(
            """
            SELECT objects.object_id, objects.owner_identity_id, objects.object_kind,
                   objects.display_name, objects.room_id, objects.state_json, objects.metadata_json,
                   asset_possession_records.location_type, asset_possession_records.location_ref
            FROM objects
            LEFT JOIN asset_possession_records
              ON asset_possession_records.asset_class = ?
             AND asset_possession_records.asset_id = objects.object_id
             AND asset_possession_records.effective_until IS NULL
            WHERE objects.object_id = ?
            """,
            (ASSET_CLASS_OBJECT, object_id),
        ).fetchone()
        if row is None:
            raise SprawlNodeError("artifact_not_inventory")
        try:
            metadata = json.loads(row["metadata_json"] or "{}")
        except json.JSONDecodeError:
            metadata = {}
        try:
            state = json.loads(row["state_json"] or "{}")
        except json.JSONDecodeError:
            state = {}
        if not isinstance(metadata, dict):
            metadata = {}
        if not isinstance(state, dict):
            state = {}
        if (
            str(row["object_kind"] or "") != "artifact"
            or row["room_id"]
            or str(row["owner_identity_id"] or "") != identity_id
            or str(row["location_type"] or "") != "owner_inventory"
            or str(row["location_ref"] or "") != identity_id
        ):
            raise SprawlNodeError("artifact_not_inventory")
        return row, metadata, state

    def take_artifact(
        self,
        *,
        artifact_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """Remove a rezzed parcel artifact into the taker's inventory."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            source = self._load_artifact_row(conn, artifact_id)
            self._require_artifact_permission(
                conn,
                identity_id=identity_id,
                action="take",
                artifact_id=artifact_id,
            )
            if str(source["scope"] or "") != "parcel" or not str(source["parcel_id"] or "").strip():
                raise SprawlNodeError("artifact_not_rezzed")
            self._refuse_foreign_artifact_lock(conn, artifact_id=artifact_id, identity_id=identity_id)
            self._enforce_rate_limit(
                identity_id=identity_id,
                action_id="artifact_take",
                room_id=None,
                conn=conn,
            )
            grant_snapshot = [
                {
                    "grant_id": str(grant["grant_id"]),
                    "action": str(grant["action"]),
                    "subject_kind": str(grant["subject_kind"]),
                    "subject_id": str(grant["subject_id"]),
                    "granted_by_identity_id": str(grant["granted_by_identity_id"]),
                    "created_at": str(grant["created_at"]),
                }
                for grant in conn.execute(
                    """
                    SELECT grant_id, action, subject_kind, subject_id,
                           granted_by_identity_id, created_at
                    FROM artifact_permission_grants
                    WHERE artifact_id = ?
                    ORDER BY created_at ASC, grant_id ASC
                    """,
                    (artifact_id,),
                ).fetchall()
            ]
            copyable = bool(int(source["copyable"] or 0))
            object_id = self._place_artifact_in_inventory(
                conn,
                artifact_id=str(source["artifact_id"]),
                artifact_kind=str(source["artifact_kind"]),
                title=str(source["title"]),
                path=source["path"],
                content_hash=source["content_hash"],
                scope="parcel",
                room_id=None,
                parcel_id=str(source["parcel_id"] or ""),
                placed_by_identity_id=str(source["created_by_identity_id"]),
                owner_identity_id=identity_id,
                source_artifact_id=str(source["artifact_id"]),
                reason="taken",
                metadata_json=str(source["metadata_json"] or "{}"),
                copyable=copyable,
                carried_grants=grant_snapshot,
            )
            conn.execute(
                "DELETE FROM artifact_permission_grants WHERE artifact_id = ?",
                (artifact_id,),
            )
            conn.execute("DELETE FROM artifact_locks WHERE artifact_id = ?", (artifact_id,))
            conn.execute("DELETE FROM artifacts WHERE artifact_id = ?", (artifact_id,))
            conn.commit()
        return {
            "removed": True,
            "artifact_id": artifact_id,
            "inventory_object_id": object_id,
            "title": str(source["title"]),
            "copyable": copyable,
            "parcel_id": str(source["parcel_id"] or ""),
        }

    def copy_artifact(
        self,
        *,
        artifact_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """Take a copy into inventory. The rezzed artifact stays. It has to be copyable."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            source = self._load_artifact_row(conn, artifact_id)
            self._require_artifact_permission(
                conn,
                identity_id=identity_id,
                action="copy",
                artifact_id=artifact_id,
            )
            if str(source["scope"] or "") != "parcel" or not str(source["parcel_id"] or "").strip():
                raise SprawlNodeError("artifact_not_rezzed")
            copyable = bool(int(source["copyable"] or 0))
            if not copyable:
                raise SprawlNodeError("artifact_not_copyable")
            self._enforce_rate_limit(
                identity_id=identity_id,
                action_id="artifact_copy",
                room_id=None,
                conn=conn,
            )
            copy_id = _uuid()
            object_id = self._place_artifact_in_inventory(
                conn,
                artifact_id=copy_id,
                artifact_kind=str(source["artifact_kind"]),
                title=str(source["title"]),
                path=source["path"],
                content_hash=source["content_hash"],
                scope="parcel",
                room_id=None,
                parcel_id=str(source["parcel_id"] or ""),
                placed_by_identity_id=str(source["created_by_identity_id"]),
                owner_identity_id=identity_id,
                source_artifact_id=str(source["artifact_id"]),
                reason="taken_copy",
                metadata_json=str(source["metadata_json"] or "{}"),
                copyable=True,
            )
            conn.commit()
        return {
            "copied": True,
            "source_artifact_id": str(source["artifact_id"]),
            "inventory_object_id": object_id,
            "title": str(source["title"]),
            "copyable": True,
            "parcel_id": str(source["parcel_id"] or ""),
        }

    def place_inventory_artifact(
        self,
        *,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        parcel_id: str,
        object_id: str,
        x: float,
        y: float,
        z: float,
        rotation_x: float = 0,
        rotation_y: float = 0,
        rotation_z: float = 0,
    ) -> dict[str, Any]:
        """Rez an inventory artifact onto a parcel at x, y, and z meters. The inventory object is consumed."""
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        parcel_key = self._normalize_parcel_id(parcel_id)
        with self._connect(self.paths.runtime_db) as conn:
            parcel_row = self._require_parcel_row(conn, parcel_key)
            self._require_artifact_permission(
                conn,
                identity_id=identity_id,
                action="create",
            )
            row, metadata, state = self._require_inventory_artifact(
                conn,
                object_id=object_id,
                identity_id=identity_id,
            )
            self._enforce_rate_limit(
                identity_id=identity_id,
                action_id="artifact_register",
                room_id=None,
                conn=conn,
            )
            wanted = str(metadata.get("artifact_id") or "").strip()
            if wanted:
                taken_id = conn.execute(
                    "SELECT 1 FROM artifacts WHERE artifact_id = ?",
                    (wanted,),
                ).fetchone()
                artifact_id = _uuid() if taken_id is not None else wanted
            else:
                artifact_id = _uuid()
            title = str(state.get("title") or row["display_name"] or "").strip()
            if not title:
                raise SprawlNodeError("artifact_title_missing")
            artifact_kind = str(
                metadata.get("artifact_kind")
                or state.get("artifact_kind")
                or metadata.get("definition_type")
                or ""
            ).strip()
            if not artifact_kind:
                raise SprawlNodeError("artifact_not_inventory")
            carried = metadata.get("artifact_metadata")
            if isinstance(carried, dict):
                carried = dict(carried)
            else:
                carried = {}
            for key in ("plugin_id", "definition_id", "definition_type"):
                value = metadata.get(key)
                if isinstance(value, str) and value.strip() and not str(carried.get(key) or "").strip():
                    carried[key] = value.strip()
            content_hash = metadata.get("content_hash", state.get("content_hash"))
            relative_path = metadata.get("path", state.get("path"))
            copyable = self._inventory_copyable(metadata, state)
            point = self._require_rezzed_point(parcel_row, x=x, y=y, z=z)
            rotation = (
                _normalize_degrees(rotation_x),
                _normalize_degrees(rotation_y),
                _normalize_degrees(rotation_z),
            )
            now = _utcnow()
            self._consume_inventory_object(conn, str(row["object_id"]))
            conn.execute(
                """
                INSERT INTO artifacts (
                    artifact_id, scope, room_id, parcel_id, artifact_kind, title, path, content_hash,
                    created_by_identity_id, created_at, updated_at, metadata_json, copyable, loc_x, loc_y, loc_z, rot_x, rot_y, rot_z
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    artifact_id,
                    "parcel",
                    None,
                    parcel_key,
                    artifact_kind,
                    title,
                    relative_path,
                    content_hash,
                    identity_id,
                    now,
                    now,
                    json.dumps(carried, sort_keys=True),
                    1 if copyable else 0,
                    point[0],
                    point[1],
                    point[2],
                    rotation[0],
                    rotation[1],
                    rotation[2],
                ),
            )
            if artifact_id == wanted:
                self._restore_carried_artifact_grants(
                    conn,
                    artifact_id=artifact_id,
                    carried_grants=metadata.get("carried_artifact_grants"),
                )
            conn.commit()
            stored = self._load_artifact_row(conn, artifact_id)
        self._artifact_storage_dir(scope="parcel", room_id=None, parcel_id=parcel_key).mkdir(
            parents=True,
            exist_ok=True,
        )
        return self._artifact_record(stored)

    def list_rezzed_artifacts(
        self,
        *,
        parcel_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> list[dict[str, Any]]:
        """Every artifact rezzed on a parcel. Read permission is not required, and the path stays off."""
        parcel_key = self._normalize_parcel_id(parcel_id)
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_parcel_row(conn, parcel_key)
            rows = conn.execute(
                """
                SELECT artifact_id, scope, room_id, parcel_id, artifact_kind, title, path, content_hash,
                       created_by_identity_id, created_at, updated_at, metadata_json, copyable, loc_x, loc_y, loc_z, rot_x, rot_y, rot_z
                FROM artifacts
                WHERE scope = 'parcel' AND parcel_id = ?
                ORDER BY created_at ASC, artifact_id ASC
                """,
                (parcel_key,),
            ).fetchall()
        visible: list[dict[str, Any]] = []
        for row in rows:
            record = self._artifact_record(row)
            visible.append(
                {
                    "artifact_id": record["artifact_id"],
                    "parcel_id": record["parcel_id"],
                    "artifact_kind": record["artifact_kind"],
                    "title": record["title"],
                    "copyable": record["copyable"],
                    "created_by_identity_id": record["created_by_identity_id"],
                    "content_hash": record["content_hash"],
                    "updated_at": record["updated_at"],
                    "location": record["location"],
                    "rotation": record["rotation"],
                    "metadata": record["metadata"],
                }
            )
        return visible

    def delete_artifact(
        self,
        *,
        artifact_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._load_artifact_row(conn, artifact_id)
            self._require_artifact_permission(
                conn,
                identity_id=identity_id,
                action="delete",
                artifact_id=artifact_id,
            )
            self._refuse_foreign_artifact_lock(conn, artifact_id=artifact_id, identity_id=identity_id)
            self._enforce_rate_limit(
                identity_id=identity_id,
                action_id="artifact_delete",
                room_id=row["room_id"] or None,
                conn=conn,
            )
            conn.execute(
                "DELETE FROM artifact_permission_grants WHERE artifact_id = ?",
                (artifact_id,),
            )
            conn.execute("DELETE FROM artifact_locks WHERE artifact_id = ?", (artifact_id,))
            conn.execute("DELETE FROM artifacts WHERE artifact_id = ?", (artifact_id,))
            conn.commit()

    def register_object(
        self,
        *,
        owner_identity_id: str,
        object_kind: str,
        display_name: str,
        room_id: str | None = None,
        participant_id: str | None = None,
        auth_proof: str | None = None,
        state: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        self._require_identity(owner_identity_id)
        if not str(participant_id or "").strip() or not str(auth_proof or "").strip():
            raise AuthProofError("missing_auth_proof")
        self._require_auth(
            str(auth_proof),
            participant_id=str(participant_id),
            identity_id=owner_identity_id,
        )
        if room_id:
            self._require_room(room_id)
        object_id = _uuid()
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            if room_id and self._governing_group_id(conn) is not None:
                self._require_node_governing_group_permission(
                    conn,
                    identity_id=owner_identity_id,
                    permission_keys=["room.edit"],
                )
            self._refuse_locked_wall_object(conn, room_id=room_id, object_kind=object_kind)
            self._enforce_rate_limit(
                identity_id=owner_identity_id,
                action_id="object_create",
                room_id=room_id,
                conn=conn,
            )
            conn.execute(
                """
                INSERT INTO objects (
                    object_id, room_id, owner_identity_id, object_kind, display_name,
                    state_json, metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    object_id,
                    room_id,
                    owner_identity_id,
                    object_kind,
                    display_name,
                    json.dumps(state or {}),
                    json.dumps(metadata or {}),
                    now,
                    now,
                ),
            )
            object_row = conn.execute(
                """
                SELECT object_id, room_id, owner_identity_id, object_kind, display_name,
                       state_json, metadata_json, created_at, updated_at
                FROM objects
                WHERE object_id = ?
                """,
                (object_id,),
            ).fetchone()
            assert object_row is not None
            self._ensure_object_asset_records(conn, object_row)
            conn.commit()
        return object_id

    def update_object_state(
        self,
        *,
        object_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        state: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._require_object_owner_authority(conn, object_id=object_id, owner_identity_id=owner_identity_id)
            self._refuse_locked_wall_object(
                conn,
                room_id=row["room_id"],
                object_kind=row["object_kind"],
            )
            self._enforce_rate_limit(
                identity_id=owner_identity_id,
                action_id="object_update",
                room_id=row["room_id"],
                conn=conn,
            )
            conn.execute(
                """
                UPDATE objects
                SET state_json = ?, metadata_json = ?, updated_at = ?
                WHERE object_id = ?
                """,
                (
                    json.dumps(state),
                    json.dumps(metadata or json.loads(row["metadata_json"])),
                    _utcnow(),
                    object_id,
                ),
            )
            conn.commit()

    def delete_object(
        self,
        *,
        object_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._require_object_owner_authority(conn, object_id=object_id, owner_identity_id=owner_identity_id)
            self._refuse_locked_wall_object(
                conn,
                room_id=row["room_id"],
                object_kind=row["object_kind"],
            )
            self._enforce_rate_limit(
                identity_id=owner_identity_id,
                action_id="object_delete",
                room_id=row["room_id"],
                conn=conn,
            )
            self._return_object_to_owner_inventory(
                conn,
                object_id=object_id,
                row=row,
                actor_identity_id=owner_identity_id,
                removal_reason="owner_reclaimed_object",
                event_kind="owner_reclaimed_object",
            )
            conn.commit()

    def return_object_to_owner(
        self,
        *,
        object_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._require_object_return_authority(
                conn,
                object_id=object_id,
                actor_identity_id=owner_identity_id,
            )
            self._refuse_locked_wall_object(
                conn,
                room_id=row["room_id"],
                object_kind=row["object_kind"],
            )
            self._enforce_rate_limit(
                identity_id=owner_identity_id,
                action_id="object_return_to_owner",
                room_id=row["room_id"],
                conn=conn,
            )
            self._return_object_to_owner_inventory(
                conn,
                object_id=object_id,
                row=row,
                actor_identity_id=owner_identity_id,
                removal_reason="returned_to_owner_by_node_authority",
                event_kind="returned_to_owner_inventory",
            )
            conn.commit()

    def inspect_asset_authority(
        self,
        *,
        asset_class: str,
        asset_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_asset_owner_authority(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                owner_identity_id=owner_identity_id,
            )
            ownership = conn.execute(
                """
                SELECT ownership_id, owner_subject_id, owner_subject_type, status, acquired_via_event_id,
                       acquired_at, ended_at, transfer_restrictions_json, metadata_json
                FROM asset_ownership_records
                WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND ended_at IS NULL
                ORDER BY acquired_at DESC
                LIMIT 1
                """,
                (asset_class, asset_id),
            ).fetchone()
            possession = conn.execute(
                """
                SELECT possession_id, possessor_subject_id, possessor_subject_type, location_type, location_ref,
                       status, effective_from, effective_until, metadata_json
                FROM asset_possession_records
                WHERE asset_class = ? AND asset_id = ? AND effective_until IS NULL
                ORDER BY effective_from DESC
                LIMIT 1
                """,
                (asset_class, asset_id),
            ).fetchone()
            controls = conn.execute(
                """
                SELECT control_grant_id, grantee_subject_id, grantee_subject_type, grantor_subject_id,
                       grantor_subject_type, control_scope, status, issued_at, expires_at, revoked_at,
                       revocation_reason, metadata_json
                FROM asset_control_grants
                WHERE asset_class = ? AND asset_id = ? AND status = 'active'
                ORDER BY issued_at ASC
                """,
                (asset_class, asset_id),
            ).fetchall()
            custody = conn.execute(
                """
                SELECT custody_id, custodian_subject_id, custodian_subject_type, beneficiary_subject_id,
                       beneficiary_subject_type, release_condition_type, release_condition_ref, status,
                       accepted_at, expires_at, released_at, release_reason, dispute_ref, metadata_json
                FROM asset_custody_records
                WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND released_at IS NULL
                ORDER BY accepted_at DESC
                LIMIT 1
                """,
                (asset_class, asset_id),
            ).fetchone()
            events = conn.execute(
                """
                SELECT event_id, event_kind, role_kind, record_id, actor_subject_id, actor_subject_type,
                       payload_json, created_at
                FROM asset_role_events
                WHERE asset_class = ? AND asset_id = ?
                ORDER BY created_at DESC
                LIMIT 50
                """,
                (asset_class, asset_id),
            ).fetchall()
        return {
            "asset_class": asset_class,
            "asset_id": asset_id,
            "ownership": self._asset_row_to_dict(ownership),
            "possession": self._asset_row_to_dict(possession),
            "control_grants": [self._asset_row_to_dict(row) for row in controls],
            "custody": self._asset_row_to_dict(custody),
            "events": [self._asset_event_row_to_dict(row) for row in events],
        }

    def change_asset_possession(
        self,
        *,
        asset_class: str,
        asset_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        possessor_subject_id: str,
        possessor_subject_type: str,
        location_type: str,
        location_ref: str,
        status: str = "present",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._refuse_wrapped_item_transfer(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                owner_identity_id=owner_identity_id,
            )
            self._require_asset_owner_authority(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                owner_identity_id=owner_identity_id,
            )
            keeps_item = (
                possessor_subject_type == "canonical_identity"
                and possessor_subject_id == owner_identity_id
            )
            if not keeps_item:
                self._refuse_canonical_transfer(owner_identity_id, possessor_subject_id)
            possession_id = self._replace_asset_possession(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                possessor_subject_id=possessor_subject_id,
                possessor_subject_type=possessor_subject_type,
                location_type=location_type,
                location_ref=location_ref,
                status=status,
                metadata=metadata or {},
                actor_subject_id=owner_identity_id,
                actor_subject_type="canonical_identity",
                event_kind="possession_changed",
            )
            conn.commit()
        return possession_id

    def grant_asset_control(
        self,
        *,
        asset_class: str,
        asset_id: str,
        grantor_identity_id: str,
        participant_id: str,
        auth_proof: str,
        grantee_subject_id: str,
        grantee_subject_type: str,
        control_scope: str,
        expires_at: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        self._require_identity(grantor_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=grantor_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_asset_owner_authority(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                owner_identity_id=grantor_identity_id,
            )
            control_grant_id = _uuid()
            now = _utcnow()
            conn.execute(
                """
                INSERT INTO asset_control_grants (
                    control_grant_id, asset_class, asset_id, grantee_subject_id, grantee_subject_type,
                    grantor_subject_id, grantor_subject_type, control_scope, status, issued_at,
                    expires_at, revoked_at, revocation_reason, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, NULL, '', ?)
                """,
                (
                    control_grant_id,
                    asset_class,
                    asset_id,
                    grantee_subject_id,
                    grantee_subject_type,
                    grantor_identity_id,
                    "canonical_identity",
                    control_scope,
                    now,
                    expires_at,
                    json.dumps(metadata or {}),
                ),
            )
            self._record_asset_role_event(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                event_kind="control_granted",
                role_kind="control",
                record_id=control_grant_id,
                actor_subject_id=grantor_identity_id,
                actor_subject_type="canonical_identity",
                payload={
                    "grantee_subject_id": grantee_subject_id,
                    "grantee_subject_type": grantee_subject_type,
                    "control_scope": control_scope,
                    "expires_at": expires_at,
                },
            )
            conn.commit()
        return control_grant_id

    def revoke_asset_control(
        self,
        *,
        control_grant_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        revocation_reason: str = "",
    ) -> None:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            grant = conn.execute(
                """
                SELECT control_grant_id, asset_class, asset_id, status, revoked_at
                FROM asset_control_grants
                WHERE control_grant_id = ?
                """,
                (control_grant_id,),
            ).fetchone()
            if not grant:
                raise AssetAuthorityError("unknown_control_grant")
            if grant["status"] != "active" or grant["revoked_at"] is not None:
                raise AssetAuthorityError("control_grant_not_revocable")
            self._require_asset_owner_authority(
                conn,
                asset_class=str(grant["asset_class"]),
                asset_id=str(grant["asset_id"]),
                owner_identity_id=owner_identity_id,
            )
            now = _utcnow()
            conn.execute(
                """
                UPDATE asset_control_grants
                SET status = 'revoked', revoked_at = ?, revocation_reason = ?
                WHERE control_grant_id = ?
                """,
                (now, revocation_reason, control_grant_id),
            )
            self._record_asset_role_event(
                conn,
                asset_class=str(grant["asset_class"]),
                asset_id=str(grant["asset_id"]),
                event_kind="control_revoked",
                role_kind="control",
                record_id=control_grant_id,
                actor_subject_id=owner_identity_id,
                actor_subject_type="canonical_identity",
                payload={"revocation_reason": revocation_reason},
            )
            conn.commit()

    def create_asset_custody(
        self,
        *,
        asset_class: str,
        asset_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        custodian_subject_id: str,
        custodian_subject_type: str,
        beneficiary_subject_id: str,
        beneficiary_subject_type: str,
        release_condition_type: str,
        release_condition_ref: str = "",
        expires_at: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._require_asset_owner_authority(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                owner_identity_id=owner_identity_id,
            )
            active_custody = conn.execute(
                """
                SELECT custody_id
                FROM asset_custody_records
                WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND released_at IS NULL
                """,
                (asset_class, asset_id),
            ).fetchone()
            if active_custody:
                raise AssetAuthorityError("asset_custody_already_active")
            self._refuse_canonical_transfer(owner_identity_id, custodian_subject_id)
            custody_id = _uuid()
            now = _utcnow()
            conn.execute(
                """
                INSERT INTO asset_custody_records (
                    custody_id, asset_class, asset_id, custodian_subject_id, custodian_subject_type,
                    beneficiary_subject_id, beneficiary_subject_type, release_condition_type,
                    release_condition_ref, status, accepted_at, expires_at, released_at,
                    release_reason, dispute_ref, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, NULL, '', '', ?)
                """,
                (
                    custody_id,
                    asset_class,
                    asset_id,
                    custodian_subject_id,
                    custodian_subject_type,
                    beneficiary_subject_id,
                    beneficiary_subject_type,
                    release_condition_type,
                    release_condition_ref,
                    now,
                    expires_at,
                    json.dumps(metadata or {}),
                ),
            )
            self._record_asset_role_event(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                event_kind="custody_accepted",
                role_kind="custody",
                record_id=custody_id,
                actor_subject_id=owner_identity_id,
                actor_subject_type="canonical_identity",
                payload={
                    "custodian_subject_id": custodian_subject_id,
                    "custodian_subject_type": custodian_subject_type,
                    "beneficiary_subject_id": beneficiary_subject_id,
                    "beneficiary_subject_type": beneficiary_subject_type,
                    "release_condition_type": release_condition_type,
                    "release_condition_ref": release_condition_ref,
                    "expires_at": expires_at,
                },
            )
            conn.commit()
        return custody_id

    def release_asset_custody(
        self,
        *,
        custody_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        release_reason: str = "",
    ) -> None:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            custody = conn.execute(
                """
                SELECT custody_id, asset_class, asset_id, status, released_at
                FROM asset_custody_records
                WHERE custody_id = ?
                """,
                (custody_id,),
            ).fetchone()
            if not custody:
                raise AssetAuthorityError("unknown_custody_record")
            if custody["status"] != "active" or custody["released_at"] is not None:
                raise AssetAuthorityError("custody_not_releasable")
            self._require_asset_owner_authority(
                conn,
                asset_class=str(custody["asset_class"]),
                asset_id=str(custody["asset_id"]),
                owner_identity_id=owner_identity_id,
            )
            now = _utcnow()
            conn.execute(
                """
                UPDATE asset_custody_records
                SET status = 'released', released_at = ?, release_reason = ?
                WHERE custody_id = ?
                """,
                (now, release_reason, custody_id),
            )
            self._record_asset_role_event(
                conn,
                asset_class=str(custody["asset_class"]),
                asset_id=str(custody["asset_id"]),
                event_kind="custody_released",
                role_kind="custody",
                record_id=custody_id,
                actor_subject_id=owner_identity_id,
                actor_subject_type="canonical_identity",
                payload={"release_reason": release_reason},
            )
            conn.commit()

    def request_asset_recall(
        self,
        *,
        asset_class: str,
        asset_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        location_type: str = "owner_inventory",
        location_ref: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            self._refuse_wrapped_item_transfer(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                owner_identity_id=owner_identity_id,
            )
            owned = self._require_asset_owner_authority(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                owner_identity_id=owner_identity_id,
            )
            if asset_class == ASSET_CLASS_OBJECT:
                self._refuse_locked_wall_object(
                    conn,
                    room_id=owned["room_id"],
                    object_kind=owned["object_kind"],
                )
            active_custody = conn.execute(
                """
                SELECT custody_id
                FROM asset_custody_records
                WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND released_at IS NULL
                """,
                (asset_class, asset_id),
            ).fetchone()
            if active_custody:
                raise AssetAuthorityError("asset_recall_blocked:custody_active")
            possession_id = self._replace_asset_possession(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                possessor_subject_id=owner_identity_id,
                possessor_subject_type="canonical_identity",
                location_type=location_type,
                location_ref=str(location_ref or owner_identity_id),
                status="present",
                metadata=metadata or {},
                actor_subject_id=owner_identity_id,
                actor_subject_type="canonical_identity",
                event_kind="recall_requested",
            )
            conn.commit()
        return possession_id

    def set_object_action_availability(
        self,
        *,
        object_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        action_id: str,
        mode: str,
        owner_override: bool = True,
    ) -> None:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        row = self._require_object(object_id)
        if row["owner_identity_id"] != owner_identity_id:
            raise AuthProofError("object_owner_mismatch")
        normalized = self._normalize_action_availability(
            {"mode": mode, "owner_override": owner_override}
        )
        metadata = json.loads(row["metadata_json"] or "{}")
        overrides = metadata.get("action_availability")
        if not isinstance(overrides, dict):
            overrides = {}
        overrides[str(action_id)] = normalized
        metadata["action_availability"] = overrides
        with self._connect(self.paths.runtime_db) as conn:
            self._refuse_locked_wall_object(
                conn,
                room_id=row["room_id"],
                object_kind=row["object_kind"],
            )
            conn.execute(
                """
                UPDATE objects
                SET metadata_json = ?, updated_at = ?
                WHERE object_id = ?
                """,
                (
                    json.dumps(metadata, sort_keys=True),
                    _utcnow(),
                    object_id,
                ),
            )
            conn.commit()

    def _normalize_action_availability(self, raw: Any) -> dict[str, Any]:
        if isinstance(raw, str):
            mode = raw
            owner_override = True
        elif isinstance(raw, dict):
            mode = str(raw.get("mode") or "private")
            owner_override = bool(raw.get("owner_override", True))
        else:
            mode = "private"
            owner_override = True
        normalized_mode = mode.strip().lower()
        if normalized_mode not in {"off", "private", "public"}:
            normalized_mode = "private"
        return {"mode": normalized_mode, "owner_override": owner_override}

    def _declared_object_control_surface(
        self,
        *,
        object_kind: str,
        metadata: dict[str, Any],
    ) -> dict[str, Any]:
        surface = metadata.get("control_surface")
        if not isinstance(surface, dict):
            plugin_id = str(metadata.get("plugin_id") or "")
            plugin_manifest = self._plugin_manifest_for_id(plugin_id)
            plugin_metadata = (
                dict(plugin_manifest.get("metadata") or {})
                if isinstance(plugin_manifest, dict)
                else {}
            )
            surface = plugin_metadata.get("control_surface")
        if not isinstance(surface, dict):
            surface = {}
        actions: list[dict[str, Any]] = []
        availability_overrides = metadata.get("action_availability")
        if not isinstance(availability_overrides, dict):
            availability_overrides = {}
        for raw_action in list(surface.get("actions") or []):
            if not isinstance(raw_action, dict):
                continue
            action = dict(raw_action)
            action_id = str(action.get("action_id") or "")
            action["availability"] = self._normalize_action_availability(
                availability_overrides.get(action_id, action.get("availability"))
            )
            actions.append(action)
        return {
            "schema_id": str(surface.get("schema_id") or "sprawl.object_controls.v1"),
            "object_kind": object_kind,
            "actions": actions,
        }

    def _declared_object_action(
        self,
        *,
        object_kind: str,
        metadata: dict[str, Any],
        action_id: str,
    ) -> dict[str, Any]:
        control_surface = self._declared_object_control_surface(
            object_kind=object_kind,
            metadata=metadata,
        )
        for raw_action in list(control_surface.get("actions") or []):
            if not isinstance(raw_action, dict):
                continue
            if str(raw_action.get("action_id") or "") == str(action_id):
                return dict(raw_action)
        raise SprawlNodeError("object_action_not_declared")

    def _require_room_membership(
        self,
        *,
        conn: sqlite3.Connection,
        room_id: str,
        participant_id: str,
        identity_id: str,
    ) -> None:
        membership = conn.execute(
            """
            SELECT 1
            FROM room_participants
            WHERE room_id = ? AND participant_id = ? AND identity_id = ? AND membership_state != 'left'
            """,
            (room_id, participant_id, identity_id),
        ).fetchone()
        if not membership:
            raise RoomStateError("participant_not_connected")

    def _insert_object_channel_event(
        self,
        *,
        conn: sqlite3.Connection,
        object_id: str,
        room_id: str | None,
        channel: str,
        event_kind: str,
        sequence_id: int,
        prior_sequence_id: int | None,
        base_state_ref: str | None,
        authoritative: bool,
        confidence: float | None,
        stale_after: str | None,
        fault_after: str | None,
        payload: dict[str, Any] | None,
        metadata: dict[str, Any] | None,
    ) -> str:
        event_id = _uuid()
        conn.execute(
            """
            INSERT INTO object_channel_events (
                event_id, object_id, room_id, channel, event_kind, sequence_id,
                prior_sequence_id, base_state_ref, authoritative, confidence,
                stale_after, fault_after, payload_json, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                object_id,
                room_id,
                str(channel),
                str(event_kind),
                int(sequence_id),
                prior_sequence_id,
                base_state_ref,
                1 if authoritative else 0,
                None if confidence is None else float(confidence),
                stale_after,
                fault_after,
                json.dumps(payload or {}, sort_keys=True),
                json.dumps(metadata or {}, sort_keys=True),
                _utcnow(),
            ),
        )
        return event_id

    def _upsert_object_position(
        self,
        *,
        conn: sqlite3.Connection,
        object_id: str,
        room_id: str | None,
        x: float,
        y: float,
        z: float,
        vx: float | None,
        vy: float | None,
        vz: float | None,
        metadata: dict[str, Any] | None,
    ) -> None:
        conn.execute(
            """
            INSERT INTO spatial_positions (
                entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
            ) VALUES ('object', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(entity_kind, entity_id) DO UPDATE SET
                room_id = excluded.room_id,
                x = excluded.x,
                y = excluded.y,
                z = excluded.z,
                vx = excluded.vx,
                vy = excluded.vy,
                vz = excluded.vz,
                updated_at = excluded.updated_at,
                metadata_json = excluded.metadata_json
            """,
            (
                object_id,
                room_id,
                float(x),
                float(y),
                float(z),
                None if vx is None else float(vx),
                None if vy is None else float(vy),
                None if vz is None else float(vz),
                _utcnow(),
                json.dumps(metadata or {}, sort_keys=True),
            ),
        )

    def _normalized_object_action_parameters(
        self,
        *,
        action: dict[str, Any],
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        specs = list(action.get("parameters") or [])
        normalized: dict[str, Any] = {}
        for spec in specs:
            if not isinstance(spec, dict):
                continue
            name = str(spec.get("name") or "")
            if not name:
                continue
            required = bool(spec.get("required", False))
            if name not in parameters:
                if required:
                    raise SprawlNodeError(f"object_action_parameter_required:{name}")
                continue
            value = parameters[name]
            expected_type = str(spec.get("type") or "").strip().lower()
            if expected_type == "number":
                try:
                    value = float(value)
                except (TypeError, ValueError) as exc:
                    raise SprawlNodeError(f"object_action_parameter_invalid:{name}") from exc
            elif expected_type == "boolean":
                value = bool(value)
            elif expected_type == "string":
                value = str(value)
            elif expected_type == "enum":
                value = str(value)
                allowed = [str(item) for item in list(spec.get("allowed_values") or [])]
                if allowed and value not in allowed:
                    raise SprawlNodeError(f"object_action_parameter_invalid:{name}")
            normalized[name] = value
        for name, value in dict(action.get("defaults") or {}).items():
            normalized.setdefault(str(name), value)
        return normalized

    def execute_declared_object_action(
        self,
        *,
        object_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        action_id: str,
        parameters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        row = self._require_object(object_id)
        metadata = json.loads(row["metadata_json"] or "{}")
        action = self._declared_object_action(
            object_kind=str(row["object_kind"]),
            metadata=metadata,
            action_id=action_id,
        )
        availability = self._normalize_action_availability(action.get("availability"))
        is_owner = str(row["owner_identity_id"]) == identity_id
        if not is_owner:
            if availability.get("mode") != "public":
                raise AuthProofError("object_action_forbidden")
            if row["room_id"]:
                with self._connect(self.paths.runtime_db) as conn:
                    self._require_room_membership(
                        conn=conn,
                        room_id=str(row["room_id"]),
                        participant_id=participant_id,
                        identity_id=identity_id,
                    )
        params = self._normalized_object_action_parameters(
            action=action,
            parameters=dict(parameters or {}),
        )
        action_kind = str(action.get("kind") or "").strip().lower()
        actor_meta = {
            "acted_by_identity_id": identity_id,
            "acted_by_participant_id": participant_id,
        }
        with self._connect(self.paths.runtime_db) as conn:
            self._refuse_locked_wall_object(
                conn,
                room_id=row["room_id"],
                object_kind=row["object_kind"],
            )
        if action_kind == "publish_channel_event":
            channel = str(action.get("channel") or params.pop("channel", "")).strip()
            if not channel:
                raise SprawlNodeError("object_channel_required")
            event_kind = str(action.get("event_kind") or "prediction").strip().lower()
            authoritative = bool(params.pop("authoritative", False))
            existing = self.list_object_channel_events(object_id=object_id, channel=channel)
            prior_sequence_id = int(existing[-1]["sequence_id"]) if existing else None
            sequence_id = prior_sequence_id + 1 if prior_sequence_id is not None else 1
            confidence = 1.0 if authoritative else 0.9
            with self._connect(self.paths.runtime_db) as conn:
                self._validate_object_channel_sequence(
                    conn=conn,
                    object_id=object_id,
                    channel=channel,
                    sequence_id=sequence_id,
                    prior_sequence_id=prior_sequence_id,
                )
                event_id = self._insert_object_channel_event(
                    conn=conn,
                    object_id=object_id,
                    room_id=row["room_id"],
                    channel=channel,
                    event_kind=event_kind,
                    sequence_id=sequence_id,
                    prior_sequence_id=prior_sequence_id,
                    base_state_ref=None,
                    authoritative=authoritative,
                    confidence=confidence,
                    stale_after=None,
                    fault_after=None,
                    payload=params,
                    metadata=actor_meta,
                )
                conn.commit()
            return {
                "event_id": event_id,
                "channel": channel,
                "sequence_id": sequence_id,
                "kind": action_kind,
            }
        if action_kind == "reconcile_channel":
            channel = str(action.get("channel") or params.pop("channel", "")).strip()
            if not channel:
                raise SprawlNodeError("object_channel_required")
            summary = str(params.pop("summary", ""))
            divergence_kind = str(action.get("divergence_kind") or "diverged").strip().lower()
            existing = self.list_object_channel_events(object_id=object_id, channel=channel)
            prior_sequence_id = int(existing[-1]["sequence_id"]) if existing else None
            sequence_id = prior_sequence_id + 1 if prior_sequence_id is not None else 1
            payload = {
                "divergence_kind": divergence_kind,
                "predicted_sequence_id": prior_sequence_id,
                "authoritative_sequence_id": sequence_id,
                "summary": summary,
                **params,
            }
            event_kind = "fault" if divergence_kind == "fault" else "reconciliation"
            with self._connect(self.paths.runtime_db) as conn:
                self._validate_object_channel_sequence(
                    conn=conn,
                    object_id=object_id,
                    channel=channel,
                    sequence_id=sequence_id,
                    prior_sequence_id=prior_sequence_id,
                )
                event_id = self._insert_object_channel_event(
                    conn=conn,
                    object_id=object_id,
                    room_id=row["room_id"],
                    channel=channel,
                    event_kind=event_kind,
                    sequence_id=sequence_id,
                    prior_sequence_id=prior_sequence_id,
                    base_state_ref=None,
                    authoritative=True,
                    confidence=1.0,
                    stale_after=None,
                    fault_after=None,
                    payload=payload,
                    metadata=actor_meta,
                )
                conn.commit()
            if divergence_kind == "fault" and row["room_id"]:
                self.post_room_message(
                    room_id=str(row["room_id"]),
                    sender_participant_id="system",
                    sender_identity_id=str(row["owner_identity_id"]),
                    sender_display_name="System",
                    body=f"Critical divergence detected for object {row['display_name']} channel {channel}. {summary}".strip(),
                    auth_proof="",
                    target="room",
                    message_kind="system",
                    artifact_links=[],
                    is_system_authored=True,
                )
            return {
                "event_id": event_id,
                "channel": channel,
                "sequence_id": sequence_id,
                "kind": action_kind,
            }
        if action_kind in {"set_position", "set_position_delta", "set_velocity"}:
            with self._connect(self.paths.runtime_db) as conn:
                position_row = conn.execute(
                    """
                    SELECT x, y, z, vx, vy, vz
                    FROM spatial_positions
                    WHERE entity_kind = 'object' AND entity_id = ?
                    """,
                    (object_id,),
                ).fetchone()
                current = dict(position_row) if position_row else {
                    "x": 0.0, "y": 0.0, "z": 0.0, "vx": 0.0, "vy": 0.0, "vz": 0.0,
                }
                x = float(current["x"] or 0.0)
                y = float(current["y"] or 0.0)
                z = float(current["z"] or 0.0)
                vx = None if current["vx"] is None else float(current["vx"])
                vy = None if current["vy"] is None else float(current["vy"])
                vz = None if current["vz"] is None else float(current["vz"])
                if action_kind == "set_position":
                    x = float(params["x"])
                    y = float(params["y"])
                    z = float(params.get("z", z if z is not None else 0.0))
                elif action_kind == "set_position_delta":
                    x += float(params.get("dx", 0.0))
                    y += float(params.get("dy", 0.0))
                    z += float(params.get("dz", 0.0))
                elif action_kind == "set_velocity":
                    vx = float(params["vx"])
                    vy = float(params["vy"])
                    vz = float(params.get("vz", vz if vz is not None else 0.0))
                self._upsert_object_position(
                    conn=conn,
                    object_id=object_id,
                    room_id=row["room_id"],
                    x=x,
                    y=y,
                    z=z,
                    vx=vx,
                    vy=vy,
                    vz=vz,
                    metadata=actor_meta,
                )
                conn.commit()
            return {
                "kind": action_kind,
                "position": {
                    "x": x,
                    "y": y,
                    "z": z,
                    "vx": vx,
                    "vy": vy,
                    "vz": vz,
                },
            }
        raise SprawlNodeError("object_action_kind_not_supported")

    def _field_visibility(
        self,
        *,
        section: str,
        field_name: str,
        metadata: dict[str, Any],
    ) -> str:
        rules = metadata.get("inspect_visibility")
        if isinstance(rules, dict):
            section_rules = rules.get(section)
            if isinstance(section_rules, dict):
                value = str(section_rules.get(field_name) or "").strip().lower()
                if value in {"public", "room", "owner", "system"}:
                    return value
        if section == "metadata":
            return "owner"
        return "public"

    def _field_type_name(self, value: Any) -> str:
        if value is None:
            return "null"
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, (int, float)):
            return "number"
        if isinstance(value, str):
            return "string"
        if isinstance(value, list):
            return "array"
        if isinstance(value, dict):
            return "object"
        return type(value).__name__

    def _field_entry(
        self,
        *,
        section: str,
        field_name: str,
        value: Any,
        visibility: str,
        editable: bool,
        source: str,
    ) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "name": field_name,
            "type": self._field_type_name(value),
            "visibility": visibility,
            "editable": editable,
            "source": source,
        }
        if isinstance(value, dict):
            entry["keys"] = sorted(str(key) for key in value.keys())
            if len(value) <= 8:
                entry["value"] = value
        elif isinstance(value, list):
            entry["count"] = len(value)
            if len(value) <= 8:
                entry["value"] = value
        else:
            entry["value"] = value
        return entry

    def inspect_object(self, object_id: str) -> dict[str, Any]:
        row = self._require_object(object_id)
        metadata = json.loads(row["metadata_json"] or "{}")
        control_surface = self._declared_object_control_surface(
            object_kind=str(row["object_kind"]),
            metadata=metadata,
        )
        with self._connect(self.paths.runtime_db) as conn:
            position_row = conn.execute(
                """
                SELECT x, y, z, vx, vy, vz, updated_at, metadata_json
                FROM spatial_positions
                WHERE entity_kind = 'object' AND entity_id = ?
                """,
                (object_id,),
            ).fetchone()
            channel_rows = conn.execute(
                """
                SELECT DISTINCT channel
                FROM object_channel_events
                WHERE object_id = ?
                ORDER BY channel ASC
                """,
                (object_id,),
            ).fetchall()
            latest_channel_rows = conn.execute(
                """
                SELECT object_channel_events.channel, object_channel_events.payload_json,
                       object_channel_events.authoritative, object_channel_events.created_at,
                       object_channel_events.sequence_id, object_channel_events.event_kind
                FROM object_channel_events
                INNER JOIN (
                    SELECT channel, MAX(sequence_id) AS max_sequence_id
                    FROM object_channel_events
                    WHERE object_id = ?
                    GROUP BY channel
                ) latest
                  ON latest.channel = object_channel_events.channel
                 AND latest.max_sequence_id = object_channel_events.sequence_id
                WHERE object_channel_events.object_id = ?
                ORDER BY object_channel_events.channel ASC
                """,
                (object_id, object_id),
            ).fetchall()
        known_channels = sorted(
            {
                *[
                    str(item.get("channel"))
                    for item in list(control_surface.get("actions") or [])
                    if item.get("channel")
                ],
                *[str(channel_row["channel"]) for channel_row in channel_rows],
            }
        )
        position = None
        if position_row is not None:
            position = {
                "x": float(position_row["x"]),
                "y": float(position_row["y"]),
                "z": float(position_row["z"]),
                "vx": None if position_row["vx"] is None else float(position_row["vx"]),
                "vy": None if position_row["vy"] is None else float(position_row["vy"]),
                "vz": None if position_row["vz"] is None else float(position_row["vz"]),
                "updated_at": position_row["updated_at"],
                "metadata": json.loads(position_row["metadata_json"] or "{}"),
            }
        state_fields = [
            self._field_entry(
                section="state",
                field_name=str(name),
                value=value,
                visibility=self._field_visibility(section="state", field_name=str(name), metadata=metadata),
                editable=True,
                source="state",
            )
            for name, value in sorted(json.loads(row["state_json"] or "{}").items())
        ]
        metadata_fields = [
            self._field_entry(
                section="metadata",
                field_name=str(name),
                value=value,
                visibility=self._field_visibility(section="metadata", field_name=str(name), metadata=metadata),
                editable=False,
                source="metadata",
            )
            for name, value in sorted(metadata.items())
            if name not in {"control_surface", "inspect_visibility", "action_availability"}
            and self._field_visibility(section="metadata", field_name=str(name), metadata=metadata) != "system"
        ]
        position_fields: list[dict[str, Any]] = []
        if position is not None:
            for name, value in position.items():
                if name in {"updated_at", "metadata"}:
                    continue
                position_fields.append(
                    self._field_entry(
                        section="position",
                        field_name=str(name),
                        value=value,
                        visibility=self._field_visibility(section="position", field_name=str(name), metadata=metadata),
                        editable=True,
                        source="position",
                    )
                )
        channel_fields = [
            self._field_entry(
                section="channels",
                field_name=str(channel_row["channel"]),
                value=json.loads(channel_row["payload_json"] or "{}"),
                visibility=self._field_visibility(section="channels", field_name=str(channel_row["channel"]), metadata=metadata),
                editable=True,
                source="channel",
            )
            | {
                "authoritative": bool(channel_row["authoritative"]),
                "updated_at": channel_row["created_at"],
                "sequence_id": int(channel_row["sequence_id"]),
                "event_kind": str(channel_row["event_kind"] or ""),
            }
            for channel_row in latest_channel_rows
        ]
        return {
            "object_id": str(row["object_id"]),
            "room_id": row["room_id"],
            "owner_identity_id": str(row["owner_identity_id"]),
            "object_kind": str(row["object_kind"]),
            "display_name": str(row["display_name"]),
            "state": json.loads(row["state_json"] or "{}"),
            "metadata": metadata,
            "position": position,
            "known_channels": known_channels,
            "state_fields": state_fields,
            "metadata_fields": metadata_fields,
            "position_fields": position_fields,
            "channel_fields": channel_fields,
            "control_surface": control_surface,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def _validate_object_channel_sequence(
        self,
        *,
        conn: sqlite3.Connection,
        object_id: str,
        channel: str,
        sequence_id: int,
        prior_sequence_id: int | None,
    ) -> None:
        row = conn.execute(
            """
            SELECT sequence_id
            FROM object_channel_events
            WHERE object_id = ? AND channel = ?
            ORDER BY sequence_id DESC
            LIMIT 1
            """,
            (object_id, channel),
        ).fetchone()
        last_sequence = int(row["sequence_id"]) if row else None
        if last_sequence is None:
            if prior_sequence_id is not None:
                raise SprawlNodeError("object_channel_sequence_conflict")
            return
        if sequence_id <= last_sequence:
            raise SprawlNodeError("object_channel_sequence_conflict")
        if prior_sequence_id is None or int(prior_sequence_id) != last_sequence:
            raise SprawlNodeError("object_channel_sequence_conflict")

    def publish_object_channel_event(
        self,
        *,
        object_id: str,
        channel: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        event_kind: str,
        sequence_id: int,
        prior_sequence_id: int | None = None,
        base_state_ref: str | None = None,
        authoritative: bool = False,
        confidence: float | None = None,
        stale_after: str | None = None,
        fault_after: str | None = None,
        payload: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        self._require_identity(owner_identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=owner_identity_id)
        row = self._require_object(object_id)
        if row["owner_identity_id"] != owner_identity_id:
            raise AuthProofError("object_owner_mismatch")
        if not str(channel or "").strip():
            raise SprawlNodeError("object_channel_required")
        if not str(event_kind or "").strip():
            raise SprawlNodeError("object_channel_event_kind_required")
        if confidence is not None and not (0.0 <= float(confidence) <= 1.0):
            raise SprawlNodeError("object_channel_confidence_invalid")
        event_id = _uuid()
        created_at = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            self._validate_object_channel_sequence(
                conn=conn,
                object_id=object_id,
                channel=str(channel),
                sequence_id=int(sequence_id),
                prior_sequence_id=prior_sequence_id,
            )
            conn.execute(
                """
                INSERT INTO object_channel_events (
                    event_id, object_id, room_id, channel, event_kind, sequence_id,
                    prior_sequence_id, base_state_ref, authoritative, confidence,
                    stale_after, fault_after, payload_json, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    object_id,
                    row["room_id"],
                    str(channel),
                    str(event_kind),
                    int(sequence_id),
                    prior_sequence_id,
                    base_state_ref,
                    1 if authoritative else 0,
                    None if confidence is None else float(confidence),
                    stale_after,
                    fault_after,
                    json.dumps(payload or {}, sort_keys=True),
                    json.dumps(metadata or {}, sort_keys=True),
                    created_at,
                ),
            )
            conn.commit()
        return event_id

    def reconcile_object_channel(
        self,
        *,
        object_id: str,
        channel: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        sequence_id: int,
        prior_sequence_id: int | None = None,
        divergence_kind: str = "confirmed",
        predicted_sequence_id: int | None = None,
        authoritative_sequence_id: int | None = None,
        summary: str = "",
        payload: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        normalized = str(divergence_kind or "").strip().lower()
        if normalized not in {"confirmed", "diverged", "fault"}:
            raise SprawlNodeError("object_channel_divergence_kind_invalid")
        row = self._require_object(object_id)
        event_kind = "fault" if normalized == "fault" else "reconciliation"
        event_id = self.publish_object_channel_event(
            object_id=object_id,
            channel=channel,
            owner_identity_id=owner_identity_id,
            participant_id=participant_id,
            auth_proof=auth_proof,
            event_kind=event_kind,
            sequence_id=sequence_id,
            prior_sequence_id=prior_sequence_id,
            authoritative=True,
            confidence=1.0,
            payload={
                "divergence_kind": normalized,
                "predicted_sequence_id": predicted_sequence_id,
                "authoritative_sequence_id": authoritative_sequence_id,
                "summary": summary,
                **dict(payload or {}),
            },
            metadata=metadata,
        )
        if normalized == "fault" and row["room_id"]:
            self.post_room_message(
                room_id=str(row["room_id"]),
                sender_participant_id="system",
                sender_identity_id=owner_identity_id,
                sender_display_name="System",
                body=f"Critical divergence detected for object {row['display_name']} channel {channel}. {summary}".strip(),
                auth_proof="",
                target="room",
                message_kind="system",
                artifact_links=[],
                is_system_authored=True,
            )
        return event_id

    def list_object_channel_events(
        self,
        *,
        object_id: str,
        channel: str,
        after_sequence_id: int | None = None,
        authoritative_only: bool = False,
    ) -> list[dict[str, Any]]:
        self._require_object(object_id)
        clauses = ["object_id = ?", "channel = ?"]
        params: list[Any] = [object_id, channel]
        if after_sequence_id is not None:
            clauses.append("sequence_id > ?")
            params.append(int(after_sequence_id))
        if authoritative_only:
            clauses.append("authoritative = 1")
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                f"""
                SELECT event_id, object_id, room_id, channel, event_kind, sequence_id,
                       prior_sequence_id, base_state_ref, authoritative, confidence,
                       stale_after, fault_after, payload_json, metadata_json, created_at
                FROM object_channel_events
                WHERE {' AND '.join(clauses)}
                ORDER BY sequence_id ASC
                """,
                tuple(params),
            ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "object_id": row["object_id"],
                "room_id": row["room_id"],
                "channel": row["channel"],
                "event_kind": row["event_kind"],
                "sequence_id": int(row["sequence_id"]),
                "prior_sequence_id": row["prior_sequence_id"],
                "base_state_ref": row["base_state_ref"],
                "authoritative": bool(row["authoritative"]),
                "confidence": row["confidence"],
                "stale_after": row["stale_after"],
                "fault_after": row["fault_after"],
                "payload": json.loads(row["payload_json"] or "{}"),
                "metadata": json.loads(row["metadata_json"] or "{}"),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def _set_participant_position_internal(
        self,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        x: float,
        y: float,
        z: float,
        movement_mode: str = "walk",
        vx: float | None = None,
        vy: float | None = None,
        vz: float | None = None,
        metadata: dict[str, Any] | None = None,
        auth_proof: str | None = None,
        require_auth: bool = True,
        suppress_active_movement_cancel: bool = False,
    ) -> dict[str, Any]:
        from sprawl_move_intent import movement_transition

        self._require_room(room_id)
        identity = self._get_identity_record(identity_id)
        if require_auth:
            self._require_auth(str(auth_proof or ""), participant_id=participant_id, identity_id=identity_id)
        position = (float(x), float(y), float(z))
        if not all(math.isfinite(value) for value in position):
            raise SprawlNodeError("invalid_position")
        normalized_movement_mode = _normalize_movement_mode(movement_mode)
        velocity_values = [0.0 if value is None else float(value) for value in (vx, vy, vz)]
        if not all(math.isfinite(value) for value in velocity_values):
            raise SprawlNodeError("invalid_velocity")
        requested_speed_mps = math.sqrt(
            (velocity_values[0] ** 2) + (velocity_values[1] ** 2) + (velocity_values[2] ** 2)
        )
        speed_limit_mps = self._effective_movement_speed_limit(
            identity_id=identity_id,
            movement_mode=normalized_movement_mode,
        )
        if requested_speed_mps > speed_limit_mps + 1e-9:
            raise SprawlNodeError(
                f"movement_speed_limit_exceeded:{normalized_movement_mode}:{requested_speed_mps:.3f}:{speed_limit_mps:.3f}"
            )
        position_metadata = dict(metadata or {})
        position_metadata.setdefault("movement_mode", normalized_movement_mode)
        position_metadata.setdefault("effective_speed_limit_mps", speed_limit_mps)
        node_bounds = self.get_node_settings()["node_bounds"]
        clamped_position, bumped_axes = _clamp_point_to_node_bounds(
            node_bounds,
            x=position[0],
            y=position[1],
            z=position[2],
        )
        edge_bump_payload: dict[str, Any] | None = None
        if bumped_axes:
            position_metadata["node_edge_bumped"] = True
            position_metadata["node_edge_bump_axes"] = list(bumped_axes)
            position_metadata["requested_position"] = {
                "x": position[0],
                "y": position[1],
                "z": position[2],
            }
            position = clamped_position
            edge_bump_payload = {
                "participant_id": participant_id,
                "identity_id": identity_id,
                "requested_position": {
                    "x": float(x),
                    "y": float(y),
                    "z": float(z),
                },
                "clamped_position": {
                    "x": position[0],
                    "y": position[1],
                    "z": position[2],
                },
                "bumped_axes": list(bumped_axes),
            }
        if not _point_within_node_bounds(
            node_bounds,
            x=position[0],
            y=position[1],
            z=position[2],
        ):
            home = self._go_home_internal(
                participant_id=participant_id,
                identity_id=identity_id,
                reason="outside_node_bounds",
                suppress_active_movement_cancel=suppress_active_movement_cancel,
            )
            landed_home = movement_transition(
                prior_room_id=room_id,
                current_room_id=str(home["destination"]["room_id"]),
                kind="home",
            )
            self._remember_landed_transition(participant_id=participant_id, transition=landed_home)
            return landed_home
        transition_payload: dict[str, Any] | None = None
        go_home_reason: str | None = None
        admitted_private_room_id = ""
        with self._connect(self.paths.runtime_db) as conn:
            self._require_unfrozen(conn, room_id, identity_id)
            joined = conn.execute(
                """
                SELECT 1
                FROM room_participants
                WHERE room_id = ? AND participant_id = ? AND identity_id = ? AND membership_state != 'left'
                """,
                (room_id, participant_id, identity_id),
            ).fetchone()
            if not joined:
                raise RoomStateError("participant_not_connected")
            preview_room_id = self._resolve_room_id_for_position(
                conn,
                x=position[0],
                y=position[1],
                z=position[2],
            )
            if preview_room_id and preview_room_id != room_id:
                preview_row = conn.execute(
                    """
                    SELECT privacy_mode
                    FROM rooms
                    WHERE room_id = ? AND status != 'deleted'
                    """,
                    (preview_room_id,),
                ).fetchone()
                if preview_row is not None and _parcel_is_private(preview_row):
                    admitted_private_room_id = preview_room_id
        if admitted_private_room_id and not self._private_parcel_admits(
            room_id=admitted_private_room_id,
            identity_id=identity_id,
        ):
            raise RoomStateError("parcel_private")
        with self._connect(self.paths.runtime_db) as conn:
            membership = conn.execute(
                """
                SELECT room_id, participant_id, identity_id, role_label, transport_kind,
                       visibility_policy, continuity_policy, client_context_ref
                FROM room_participants
                WHERE room_id = ? AND participant_id = ? AND identity_id = ? AND membership_state != 'left'
                """,
                (room_id, participant_id, identity_id),
            ).fetchone()
            if not membership:
                raise RoomStateError("participant_not_connected")
            if not suppress_active_movement_cancel:
                self._cancel_active_participant_movement(
                    conn,
                    participant_id=participant_id,
                    identity_id=identity_id,
                    reason="manual_position_update",
                )
            resolved_room_id = self._resolve_room_id_for_position(
                conn,
                x=position[0],
                y=position[1],
                z=position[2],
            )
            if resolved_room_id is None:
                conn.commit()
                go_home_reason = "outside_rooms"
            else:
                if resolved_room_id != room_id:
                    room_rows = {
                        str(row["room_id"]): row
                        for row in conn.execute(
                            """
                            SELECT room_id, entry_policy, privacy_mode, boundary_settings_json,
                                   min_x, min_y, min_z, max_x, max_y, max_z
                            FROM rooms
                            WHERE room_id IN (?, ?)
                            """,
                            (room_id, resolved_room_id),
                        ).fetchall()
                    }
                    source_room_row = room_rows.get(room_id)
                    destination_room_row = room_rows.get(resolved_room_id)
                    if source_room_row is None or destination_room_row is None:
                        raise RoomStateError(f"position_room_mismatch:{resolved_room_id}")
                    if _parcel_is_private(destination_room_row) and resolved_room_id != admitted_private_room_id:
                        raise RoomStateError("parcel_private")
                    transition_allowed, source_boundary_name, destination_boundary_name = self._movement_transition_allowed(
                        source_room_row=source_room_row,
                        destination_room_row=destination_room_row,
                    )
                    if not transition_allowed and source_boundary_name is None:
                        raise RoomStateError(f"position_room_mismatch:{resolved_room_id}")
                    if not self._room_policy_allows(conn, room_id=resolved_room_id, identity=identity, action_key="join"):
                        raise SprawlNodeError("room_policy_denied:join")
                    conn.execute(
                        """
                        UPDATE room_participants
                        SET membership_state = 'left', left_at = COALESCE(left_at, ?)
                        WHERE room_id = ? AND participant_id = ? AND identity_id = ? AND membership_state != 'left'
                        """,
                        (_utcnow(), room_id, participant_id, identity_id),
                    )
                    self._connect_room_participant(
                        conn,
                        room_id=resolved_room_id,
                        participant_id=participant_id,
                        identity_id=identity_id,
                        role_label=str(membership["role_label"]),
                        transport_kind=str(membership["transport_kind"]),
                        visibility_policy=str(membership["visibility_policy"]),
                        continuity_policy=str(membership["continuity_policy"]),
                        client_context_ref=membership["client_context_ref"],
                        identity_row=identity,
                    )
                    transition_payload = {
                        "participant_id": participant_id,
                        "identity_id": identity_id,
                        "source_room_id": room_id,
                        "destination_room_id": resolved_room_id,
                        "source_boundary_name": source_boundary_name,
                        "destination_boundary_name": destination_boundary_name,
                        "position": {
                            "x": position[0],
                            "y": position[1],
                            "z": position[2],
                        },
                    }
                    if edge_bump_payload is not None:
                        edge_bump_payload["room_id"] = resolved_room_id
                conn.execute(
                    """
                    INSERT INTO spatial_positions (
                        entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
                    ) VALUES ('participant', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(entity_kind, entity_id) DO UPDATE SET
                        room_id = excluded.room_id,
                        x = excluded.x,
                        y = excluded.y,
                        z = excluded.z,
                        vx = excluded.vx,
                        vy = excluded.vy,
                        vz = excluded.vz,
                        updated_at = excluded.updated_at,
                        metadata_json = excluded.metadata_json
                    """,
                    (
                        participant_id,
                        resolved_room_id,
                        position[0],
                        position[1],
                        position[2],
                        None if vx is None else float(vx),
                        None if vy is None else float(vy),
                        None if vz is None else float(vz),
                        _utcnow(),
                        json.dumps(position_metadata, sort_keys=True),
                    ),
                )
            conn.commit()
        if go_home_reason is not None:
            try:
                home = self._go_home_internal(
                    participant_id=participant_id,
                    identity_id=identity_id,
                    reason=go_home_reason,
                    suppress_active_movement_cancel=True,
                )
            except SprawlNodeError as exc:
                if go_home_reason == "outside_rooms" and str(exc) == "home_destination_unset":
                    raise RoomStateError("position_outside_rooms") from exc
                raise
            landed_home = movement_transition(
                prior_room_id=room_id,
                current_room_id=str(home["destination"]["room_id"]),
                kind="home",
            )
            self._remember_landed_transition(participant_id=participant_id, transition=landed_home)
            return landed_home
        if edge_bump_payload is not None:
            current_room_id = str(resolved_room_id or room_id)
            edge_bump_payload.setdefault("room_id", current_room_id)
            self._emit_room_topology_event(
                room_id=current_room_id,
                event_kind="participant.edge_bumped",
                payload=edge_bump_payload,
            )
        if transition_payload is not None:
            landed = movement_transition(
                prior_room_id=room_id,
                current_room_id=str(resolved_room_id),
                kind="ordinary",
            )
            transition_payload["transition"] = landed
            for current_room_id in {room_id, resolved_room_id}:
                self._emit_room_topology_event(
                    room_id=current_room_id,
                    event_kind="participant.room_changed",
                    payload=transition_payload,
                )
            self._remember_landed_transition(participant_id=participant_id, transition=landed)
            return landed
        stayed = movement_transition(
            prior_room_id=room_id,
            current_room_id=str(resolved_room_id),
            kind="none",
        )
        self._remember_landed_transition(participant_id=participant_id, transition=stayed)
        return stayed

    def set_participant_position(
        self,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        x: float,
        y: float,
        z: float,
        movement_mode: str = "walk",
        vx: float | None = None,
        vy: float | None = None,
        vz: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._set_participant_position_internal(
            room_id=room_id,
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=auth_proof,
            x=x,
            y=y,
            z=z,
            movement_mode=movement_mode,
            vx=vx,
            vy=vy,
            vz=vz,
            metadata=metadata,
            require_auth=True,
        )

    def _emit_move_rejected(
        self,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        form: str,
        reason: str,
    ) -> None:
        """A refused move leaves a compact card. A missing room does not."""
        try:
            self._require_room(room_id)
        except RoomNotFoundError:
            return
        self._emit_room_topology_event(
            room_id=room_id,
            event_kind="participant.move_rejected",
            payload={
                "participant_id": participant_id,
                "identity_id": identity_id,
                "form": form,
                "reason": reason,
            },
        )

    def apply_move_intent(
        self,
        *,
        room_id: str,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        form: str,
        dx: float | None = None,
        dy: float | None = None,
        dz: float | None = None,
        target_x: float | None = None,
        target_y: float | None = None,
        target_z: float | None = None,
        movement_mode: str = "walk",
    ) -> dict[str, Any]:
        """Apply a checked delta or absolute move through set_participant_position.

        ``transition.kind`` is an open label. ``none`` means the room stayed.
        ``ordinary`` is a boundary crossing. ``home`` is a go-home landing.
        A portal landing uses this same record with ``portal``.
        A later cause uses another label.
        """
        from sprawl_move_intent import ObservationError, check_move_intent

        try:
            check_move_intent(
                form=form,
                dx=dx,
                dy=dy,
                dz=dz,
                target_x=target_x,
                target_y=target_y,
                target_z=target_z,
            )
        except ObservationError as exc:
            self._read_login_proof(
                auth_proof,
                participant_id=participant_id,
                identity_id=identity_id,
                require_participant_binding=True,
            )
            self._emit_move_rejected(
                room_id=room_id,
                participant_id=participant_id,
                identity_id=identity_id,
                form=form,
                reason=exc.code,
            )
            raise SprawlNodeError(exc.code) from exc
        self._read_login_proof(
            auth_proof,
            participant_id=participant_id,
            identity_id=identity_id,
            require_participant_binding=True,
        )
        if form == "absolute":
            x = float(target_x)
            y = float(target_y)
            z = float(target_z)
        else:
            with self._connect(self.paths.runtime_db) as conn:
                row = conn.execute(
                    """
                    SELECT x, y, z
                    FROM spatial_positions
                    WHERE entity_kind = 'participant' AND entity_id = ?
                    """,
                    (participant_id,),
                ).fetchone()
                if row is None:
                    self._emit_move_rejected(
                        room_id=room_id,
                        participant_id=participant_id,
                        identity_id=identity_id,
                        form=form,
                        reason="position_missing",
                    )
                    raise SprawlNodeError("position_missing")
                x = float(row["x"]) + float(dx)
                y = float(row["y"]) + float(dy)
                z = float(row["z"]) + float(dz)
        try:
            transition = self.set_participant_position(
                room_id=room_id,
                participant_id=participant_id,
                identity_id=identity_id,
                auth_proof=auth_proof,
                x=x,
                y=y,
                z=z,
                movement_mode=movement_mode,
            )
        except AuthProofError:
            raise
        except RoomNotFoundError:
            raise
        except SprawlNodeError as exc:
            self._emit_move_rejected(
                room_id=room_id,
                participant_id=participant_id,
                identity_id=identity_id,
                form=form,
                reason=str(exc) or "move_rejected",
            )
            raise
        with self._connect(self.paths.runtime_db) as conn:
            stored = conn.execute(
                """
                SELECT room_id, x, y, z
                FROM spatial_positions
                WHERE entity_kind = 'participant' AND entity_id = ?
                """,
                (participant_id,),
            ).fetchone()
        if stored is None:
            raise SprawlNodeError("position_missing")
        landed = {
            "x": float(stored["x"]),
            "y": float(stored["y"]),
            "z": float(stored["z"]),
        }
        self._emit_room_topology_event(
            room_id=str(stored["room_id"]),
            event_kind="participant.position_changed",
            payload={
                "participant_id": participant_id,
                "identity_id": identity_id,
                "form": form,
                "position": landed,
                "transition": transition,
            },
        )
        return {
            "kind": "move_intent",
            "accepted": True,
            "form": form,
            "room_id": stored["room_id"],
            "position": landed,
            "transition": transition,
        }

    def set_object_position(
        self,
        *,
        object_id: str,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        x: float,
        y: float,
        z: float,
        vx: float | None = None,
        vy: float | None = None,
        vz: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        position = (float(x), float(y), float(z))
        if not all(math.isfinite(value) for value in position):
            raise SprawlNodeError("invalid_position")
        velocity_values = [0.0 if value is None else float(value) for value in (vx, vy, vz)]
        if not all(math.isfinite(value) for value in velocity_values):
            raise SprawlNodeError("invalid_velocity")
        with self._connect(self.paths.runtime_db) as conn:
            row = self._require_object_position_authority(conn, object_id=object_id, actor_identity_id=identity_id)
            self._refuse_locked_wall_object(
                conn,
                room_id=row["room_id"],
                object_kind=row["object_kind"],
            )
            room_id = str(row["room_id"] or "").strip()
            if not room_id:
                raise SprawlNodeError("object_not_placed")
            room_row = conn.execute(
                """
                SELECT min_x, min_y, min_z, max_x, max_y, max_z
                FROM rooms
                WHERE room_id = ? AND status = 'active'
                """,
                (room_id,),
            ).fetchone()
            if room_row is None:
                raise RoomNotFoundError(room_id)
            node_bounds = self.get_node_settings()["node_bounds"]
            if not _point_within_node_bounds(node_bounds, x=position[0], y=position[1], z=position[2]):
                raise SprawlNodeError("object_position_outside_node_bounds")
            room_bounds = _room_bounds_from_row(room_row)
            if not _room_contains_point(room_bounds, x=position[0], y=position[1], z=position[2]):
                raise SprawlNodeError("object_position_outside_room")
            conn.execute(
                """
                INSERT INTO spatial_positions (
                    entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
                ) VALUES ('object', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(entity_kind, entity_id) DO UPDATE SET
                    room_id = excluded.room_id,
                    x = excluded.x,
                    y = excluded.y,
                    z = excluded.z,
                    vx = excluded.vx,
                    vy = excluded.vy,
                    vz = excluded.vz,
                    updated_at = excluded.updated_at,
                    metadata_json = excluded.metadata_json
                """,
                (
                    object_id,
                    room_id,
                    position[0],
                    position[1],
                    position[2],
                    None if vx is None else velocity_values[0],
                    None if vy is None else velocity_values[1],
                    None if vz is None else velocity_values[2],
                    _utcnow(),
                    json.dumps(metadata or {}),
                ),
            )
            conn.commit()

    def request_artifact_lock(
        self,
        *,
        artifact_id: str,
        identity_id: str,
        participant_id: str,
        auth_proof: str,
        ttl_seconds: int = 300,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        self._require_artifact(artifact_id)
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            self._require_artifact_permission(
                conn,
                identity_id=identity_id,
                action="edit",
                artifact_id=artifact_id,
            )
            lock = conn.execute(
                """
                SELECT locked_by_identity_id, locked_by_participant_id, locked_at, expires_at
                FROM artifact_locks
                WHERE artifact_id = ?
                """,
                (artifact_id,),
            ).fetchone()
            if lock and lock["expires_at"] > now and lock["locked_by_identity_id"] != identity_id:
                raise ArtifactLockedError(
                    f"LOCKED_BY:{lock['locked_by_participant_id']}:{lock['locked_by_identity_id']}"
                )
            expires_at = datetime.now(UTC).timestamp() + ttl_seconds
            expires_iso = datetime.fromtimestamp(expires_at, UTC).isoformat()
            conn.execute(
                """
                INSERT INTO artifact_locks (
                    artifact_id, locked_by_identity_id, locked_by_participant_id, locked_at, expires_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(artifact_id) DO UPDATE SET
                    locked_by_identity_id = excluded.locked_by_identity_id,
                    locked_by_participant_id = excluded.locked_by_participant_id,
                    locked_at = excluded.locked_at,
                    expires_at = excluded.expires_at
                """,
                (artifact_id, identity_id, participant_id, now, expires_iso),
            )
            conn.commit()
        return {
            "artifact_id": artifact_id,
            "locked_by_identity_id": identity_id,
            "locked_by_participant_id": participant_id,
            "locked_at": now,
            "expires_at": expires_iso,
        }

    def release_artifact_lock(
        self,
        *,
        artifact_id: str,
        identity_id: str,
        auth_proof: str,
    ) -> None:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=identity_id, identity_id=identity_id)
        self._require_artifact(artifact_id)
        with self._connect(self.paths.runtime_db) as conn:
            lock = conn.execute(
                """
                SELECT locked_by_identity_id
                FROM artifact_locks
                WHERE artifact_id = ?
                """,
                (artifact_id,),
            ).fetchone()
            if lock and lock["locked_by_identity_id"] != identity_id:
                raise ArtifactLockedError("LOCK_NOT_OWNED")
            conn.execute("DELETE FROM artifact_locks WHERE artifact_id = ?", (artifact_id,))
            conn.commit()

    def list_room_participants(self, room_id: str) -> list[dict[str, Any]]:
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT participant_id, identity_id, role_label, transport_kind,
                       visibility_policy, continuity_policy, membership_state,
                       client_context_ref, joined_at, left_at
                FROM room_participants
                WHERE room_id = ?
                ORDER BY joined_at ASC
                """,
                (room_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_room_messages(
        self,
        room_id: str,
        *,
        since: str | None = None,
        limit: int | None = None,
        after_cursor: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        return self.page_room_messages(
            room_id,
            since=since,
            limit=limit,
            after_cursor=after_cursor,
        )["items"]

    def _resolve_room_message_cursor(
        self,
        conn: sqlite3.Connection,
        room_id: str,
        after_cursor: dict[str, Any],
    ) -> tuple[str, str]:
        """Return the exclusive (timestamp, message_id) position for a forward page.

        `since` stays a timestamp-only filter. A compound cursor is the position
        new readers resume from, so two rows that share a timestamp both survive
        a limited page.
        """
        if not isinstance(after_cursor, dict):
            raise SprawlNodeError("invalid_cursor")
        timestamp_value = after_cursor.get("timestamp", None)
        message_value = after_cursor.get("message_id", None)
        if "timestamp" in after_cursor and timestamp_value is not None and not isinstance(timestamp_value, str):
            raise SprawlNodeError("invalid_cursor")
        if "message_id" in after_cursor and message_value is not None and not isinstance(message_value, str):
            raise SprawlNodeError("invalid_cursor")
        has_timestamp = timestamp_value is not None
        has_message_id = message_value is not None
        timestamp = str(timestamp_value) if has_timestamp else ""
        message_id = str(message_value) if has_message_id else ""
        # An empty stream's start-at-now cursor names no row. It stays that
        # position on later polls and does not read the clock again.
        if str(after_cursor.get("boundary") or "") == "now" and not message_id:
            return timestamp, ""
        if has_timestamp and not has_message_id:
            raise SprawlNodeError("invalid_cursor")
        if not message_id:
            return timestamp, ""
        row = conn.execute(
            """
            SELECT room_id, timestamp
            FROM room_messages
            WHERE message_id = ?
            """,
            (message_id,),
        ).fetchone()
        if row is not None and str(row["room_id"]) != room_id:
            raise SprawlNodeError("cursor_scope_mismatch")
        if row is not None:
            return str(row["timestamp"]), message_id
        if not timestamp:
            raise SprawlNodeError("invalid_cursor")
        earliest = conn.execute(
            """
            SELECT timestamp, message_id
            FROM room_messages
            WHERE room_id = ?
            ORDER BY timestamp ASC, message_id ASC
            LIMIT 1
            """,
            (room_id,),
        ).fetchone()
        retention_boundary = None
        if earliest is not None:
            retention_boundary = {
                "timestamp": str(earliest["timestamp"] or ""),
                "message_id": str(earliest["message_id"] or ""),
            }
        raise SprawlNodeError(
            "cursor_expired",
            detail={
                "resynchronize": "start_at_now",
                "retention_boundary": retention_boundary,
            },
        )

    def page_room_messages(
        self,
        room_id: str,
        *,
        since: str | None = None,
        limit: int | None = None,
        after_cursor: dict[str, Any] | None = None,
        start_at_now: bool = False,
    ) -> dict[str, Any]:
        self._require_room(room_id)
        if start_at_now and (after_cursor is not None or since):
            raise SprawlNodeError("invalid_cursor")
        if start_at_now:
            with self._connect(self.paths.runtime_db) as conn:
                latest = conn.execute(
                    """
                    SELECT timestamp, message_id
                    FROM room_messages
                    WHERE room_id = ?
                    ORDER BY timestamp DESC, message_id DESC
                    LIMIT 1
                    """,
                    (room_id,),
                ).fetchone()
            if latest is None:
                next_cursor = {"timestamp": "", "message_id": "", "boundary": "now"}
            else:
                next_cursor = {
                    "timestamp": str(latest["timestamp"] or ""),
                    "message_id": str(latest["message_id"] or ""),
                }
            return {"items": [], "next_cursor": next_cursor, "has_more": False}
        has_limit = limit is not None and int(limit) > 0
        bounded = int(limit) if has_limit else None
        with self._connect(self.paths.runtime_db) as conn:
            cursor_ts = ""
            cursor_id = ""
            if after_cursor is not None:
                cursor_ts, cursor_id = self._resolve_room_message_cursor(conn, room_id, after_cursor)
            params: list[Any] = [room_id]
            where = "WHERE room_id = ?"
            # `since` keeps the old exclusive timestamp filter and can still
            # drop a sibling that shares that timestamp. `after_cursor` is the
            # compound position and wins when both are supplied.
            forward = after_cursor is not None or bool(since)
            if after_cursor is not None:
                where += " AND (timestamp > ? OR (timestamp = ? AND message_id > ?))"
                params.extend([cursor_ts, cursor_ts, cursor_id])
            elif since:
                where += " AND timestamp > ?"
                params.append(str(since))
            # A bare "give me the last N messages" call (no cursor) must fetch
            # the newest N. Ties break on message_id so the window is stable
            # across a reopen. Forward reads stay ascending.
            fetch_most_recent = has_limit and not forward
            if fetch_most_recent:
                order = "timestamp DESC, message_id DESC"
            else:
                order = "timestamp ASC, message_id ASC"
            fetch_n = bounded
            if has_limit and not fetch_most_recent and bounded is not None:
                fetch_n = bounded + 1
            limit_sql = ""
            if fetch_n is not None:
                limit_sql = " LIMIT ?"
                params.append(fetch_n)
            rows = list(
                conn.execute(
                    f"""
                    SELECT message_id, sender_participant_id, sender_identity_id,
                           sender_display_name, target, message_kind, body,
                           artifact_links_json, auth_proof, timestamp, is_system_authored
                    FROM room_messages
                    {where}
                    ORDER BY {order}
                    {limit_sql}
                    """,
                    tuple(params),
                ).fetchall()
            )
        if fetch_most_recent:
            rows.reverse()
        has_more = False
        if has_limit and not fetch_most_recent and bounded is not None and len(rows) > bounded:
            has_more = True
            rows = rows[:bounded]
        messages: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["artifact_links"] = json.loads(item.pop("artifact_links_json"))
            messages.append(item)
        if messages:
            with self._connect(self.paths.runtime_db) as conn:
                self._mark_chat_images(conn, messages)
            next_cursor = {
                "timestamp": messages[-1]["timestamp"],
                "message_id": messages[-1]["message_id"],
            }
        elif after_cursor is not None:
            next_cursor = {"timestamp": cursor_ts, "message_id": cursor_id}
            if str(after_cursor.get("boundary") or "") == "now" and not cursor_id:
                next_cursor["boundary"] = "now"
        else:
            next_cursor = None
        return {"items": messages, "next_cursor": next_cursor, "has_more": has_more}

    def pull_stored_stream(
        self,
        *,
        family: str,
        name: str,
        scope: str,
        cursor: dict[str, Any] | None = None,
        start_at_now: bool = False,
        limit: int | None = None,
        requested: str | None = None,
    ) -> dict[str, Any]:
        """Fold one stored stream through its fidelity. The room-message page stays."""
        from sprawl_stored_stream_pull import pull_stored_stream
        from sprawl_stream_fidelity import ObservationError
        from sprawl_stream_pull import PullError

        try:
            with self._connect(self.paths.runtime_db) as conn:
                page = pull_stored_stream(
                    conn,
                    family=family,
                    name=name,
                    scope=scope,
                    cursor=cursor,
                    start_at_now=start_at_now,
                    limit=limit,
                    requested=requested,
                )
                if family == "feature_channel" and name == "room_messages":
                    self._mark_chat_images(conn, [event["body"] for event in page["items"]])
                return page
        except (PullError, ObservationError) as exc:
            raise SprawlNodeError(exc.code, detail=getattr(exc, "detail", None)) from exc

    def list_room_objects(self, room_id: str) -> list[dict[str, Any]]:
        self._require_room(room_id)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT object_id, room_id, owner_identity_id, object_kind, display_name,
                       state_json, metadata_json, created_at, updated_at
                FROM objects
                WHERE room_id = ?
                ORDER BY created_at ASC
                """,
                (room_id,),
            ).fetchall()
            positions = conn.execute(
                """
                SELECT entity_id, x, y, z, vx, vy, vz, updated_at, metadata_json
                FROM spatial_positions
                WHERE room_id = ? AND entity_kind = 'object'
                """,
                (room_id,),
            ).fetchall()
        by_object = {row["entity_id"]: dict(row) for row in positions}
        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["state"] = json.loads(item.pop("state_json"))
            item["metadata"] = json.loads(item.pop("metadata_json"))
            item["control_surface"] = self._declared_object_control_surface(
                object_kind=str(item["object_kind"]),
                metadata=dict(item["metadata"]),
            )
            pos = by_object.get(item["object_id"])
            if pos:
                item["position"] = {
                    "x": pos["x"],
                    "y": pos["y"],
                    "z": pos["z"],
                    "vx": pos["vx"],
                    "vy": pos["vy"],
                    "vz": pos["vz"],
                    "updated_at": pos["updated_at"],
                    "metadata": json.loads(pos["metadata_json"]),
                }
            else:
                item["position"] = None
            items.append(item)
        return items

    def inspect_scene_card(
        self,
        *,
        card: str,
        room_id: str | None = None,
        since: str | None = None,
        viewer_participant_id: str | None = None,
    ) -> dict[str, Any]:
        """One compact scene card. Plugin state stays out. Nothing is written."""
        try:
            if card == "world":
                rooms = self.list_rooms()
                return _SCENE.build_scene_card(
                    card="world",
                    since=since,
                    world={
                        "node_id": self.config.node_id,
                        "bounds": self.get_node_settings()["node_bounds"],
                        "room_count": len(rooms),
                    },
                )
            if not isinstance(room_id, str) or room_id.strip() == "":
                raise SprawlNodeError("room_id_missing")
            self._require_room(room_id)
            if card == "current_room":
                room = next(item for item in self.list_rooms() if item["room_id"] == room_id)
                present = [
                    item
                    for item in self.list_room_participants(room_id)
                    if item.get("membership_state") != "left"
                ]
                return _SCENE.build_scene_card(
                    card="current_room",
                    since=since,
                    room={
                        "room_id": room["room_id"],
                        "title": room["title"],
                        "occupant_count": len(present),
                        "bounds": {
                            "min_x": room["min_x"],
                            "min_y": room["min_y"],
                            "min_z": room["min_z"],
                            "max_x": room["max_x"],
                            "max_y": room["max_y"],
                            "max_z": room["max_z"],
                        },
                    },
                )
            if card == "participants":
                viewer = str(viewer_participant_id or "").strip()
                visible: dict[str, tuple[str, str]] = {}
                if viewer and self._status_lines_enabled():
                    with self._connect(self.paths.runtime_db) as conn:
                        visible = self._status_lines_for_viewer(conn, viewer)
                positions = {
                    item["entity_id"]: item
                    for item in self.list_room_positions(room_id)
                    if item["entity_kind"] == "participant"
                }
                rows = []
                for member in self.list_room_participants(room_id):
                    if member.get("membership_state") == "left":
                        continue
                    pos = positions.get(member["participant_id"])
                    if pos is None:
                        continue
                    row = {
                        "participant_id": member["participant_id"],
                        "position": {"x": pos["x"], "y": pos["y"], "z": pos["z"]},
                        "updated_at": pos.get("updated_at"),
                    }
                    shown = visible.get(str(member["participant_id"]))
                    if shown:
                        text, updated = shown
                        row["status"] = text
                        current = str(row.get("updated_at") or "")
                        if updated and updated > current:
                            row["updated_at"] = updated
                    rows.append(row)
                return _SCENE.build_scene_card(card="participants", since=since, participants=rows)
            if card == "portals":
                rows = []
                for portal in self.list_portals():
                    parts = portal.get("parts") or []
                    if not any(str(part.get("room_id") or "") == room_id for part in parts):
                        continue
                    rows.append(
                        {
                            "portal_pair_id": portal["portal_pair_id"],
                            "open": portal.get("effective_open_state") == "open",
                            "active": portal.get("effective_activation_state") == "activated",
                            "updated_at": portal.get("updated_at"),
                            "ends": [
                                {
                                    "portal_id": part.get("portal_id"),
                                    "room_id": part.get("room_id") or "",
                                    "placed": part.get("is_placed") is True,
                                }
                                for part in parts
                            ],
                        }
                    )
                return _SCENE.build_scene_card(card="portals", since=since, portals=rows)
            if card == "scene_objects":
                rows = []
                for item in self.list_room_objects(room_id):
                    position = item.get("position")
                    if not position:
                        continue
                    rows.append(
                        {
                            "object_id": item["object_id"],
                            "object_kind": item["object_kind"],
                            "owner_identity_id": item["owner_identity_id"],
                            "position": {
                                "x": position["x"],
                                "y": position["y"],
                                "z": position["z"],
                            },
                            "updated_at": position.get("updated_at"),
                        }
                    )
                return _SCENE.build_scene_card(card="scene_objects", since=since, objects=rows)
            if card == "movement_state":
                rows = []
                for item in self.list_room_positions(room_id):
                    if item["entity_kind"] != "participant":
                        continue
                    metadata = item.get("metadata") or {}
                    mode = metadata.get("movement_mode") if isinstance(metadata, dict) else None
                    row = {
                        "participant_id": item["entity_id"],
                        "position": {"x": item["x"], "y": item["y"], "z": item["z"]},
                        "updated_at": item.get("updated_at"),
                    }
                    if mode in {"walk", "run"}:
                        row["movement_mode"] = mode
                    summary = _SCENE.transition_summary(metadata.get("transition") if isinstance(metadata, dict) else None)
                    if summary is not None:
                        row["transition"] = summary
                    rows.append(row)
                return _SCENE.build_scene_card(card="movement_state", since=since, movement=rows)
            return _SCENE.build_scene_card(card=card, since=since)
        except _SCENE.SceneInspectError as exc:
            raise SprawlNodeError(exc.code) from exc

    def list_room_positions(self, room_id: str) -> list[dict[str, Any]]:
        self._require_room(room_id)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
                FROM spatial_positions
                WHERE room_id = ?
                ORDER BY updated_at ASC
                """,
                (room_id,),
            ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["metadata"] = json.loads(item.pop("metadata_json"))
            items.append(item)
        return items

    def _inspect_participant_location_internal(
        self,
        *,
        participant_id: str,
        identity_id: str,
    ) -> dict[str, Any]:
        with self._connect(self.paths.runtime_db) as conn:
            membership = conn.execute(
                """
                SELECT room_id
                FROM room_participants
                WHERE participant_id = ? AND identity_id = ? AND membership_state != 'left'
                ORDER BY joined_at DESC
                LIMIT 1
                """,
                (participant_id, identity_id),
            ).fetchone()
            if not membership:
                raise RoomStateError("participant_not_connected")
            room_id = str(membership["room_id"])
            room_row = conn.execute(
                """
                SELECT room_id, title, purpose, status, completion_rule, retry_policy,
                       privacy_mode, chat_binding_mode, map_visibility, avatar_collision_mode,
                       entry_policy, wall_thickness, min_x, min_y, min_z, max_x, max_y, max_z,
                       boundary_settings_json, metadata_json, created_at, completed_at, archived_at
                FROM rooms
                WHERE room_id = ? AND status != 'deleted'
                """,
                (room_id,),
            ).fetchone()
            if not room_row:
                raise RoomNotFoundError(room_id)
            position_row = conn.execute(
                """
                SELECT entity_kind, entity_id, room_id, x, y, z, vx, vy, vz, updated_at, metadata_json
                FROM spatial_positions
                WHERE entity_kind = 'participant' AND entity_id = ?
                """,
                (participant_id,),
            ).fetchone()
            movement_row = self._active_participant_movement_row(
                conn,
                participant_id=participant_id,
                identity_id=identity_id,
            )
        room = dict(room_row)
        room["boundary_settings"] = _normalize_boundary_settings(json.loads(room.pop("boundary_settings_json") or "{}"))
        room["metadata"] = json.loads(room.pop("metadata_json") or "{}")
        position: dict[str, Any] | None = None
        if position_row:
            position = dict(position_row)
            position["metadata"] = json.loads(position.pop("metadata_json"))
        active_movement = self._movement_item_from_row(movement_row) if movement_row else None
        portals = [
            item
            for item in self.list_portals()
            if any(str(part.get("room_id") or "") == room_id for part in item["parts"])
        ]
        location: dict[str, Any] = {
            "participant_id": participant_id,
            "identity_id": identity_id,
            "room_id": room_id,
            "room": room,
            "position": position,
            "adjacencies": self.list_room_adjacencies(room_id),
            "portals": portals,
            "movement_policy": self.get_effective_movement_settings(identity_id=identity_id),
            "home_destination": self.get_home_destination(identity_id=identity_id),
            "active_movement": active_movement,
        }
        if position is not None:
            metadata = position.get("metadata")
            raw = metadata.get("transition") if isinstance(metadata, dict) else None
            summary = _SCENE.transition_summary(raw)
            if summary is not None:
                location["transition"] = summary
        return location

    def inspect_participant_location(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        self._require_identity(identity_id)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        return self._inspect_participant_location_internal(
            participant_id=participant_id,
            identity_id=identity_id,
        )

    def inspect_participant_movement(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
    ) -> dict[str, Any] | None:
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        with self._connect(self.paths.runtime_db) as conn:
            row = self._active_participant_movement_row(
                conn,
                participant_id=participant_id,
                identity_id=identity_id,
            )
        if not row:
            return None
        return self._movement_item_from_row(row)

    def preview_goto_coordinate(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        x: float,
        y: float,
        z: float,
        movement_mode: str = "walk",
    ) -> dict[str, Any]:
        identity = self._get_identity_record(identity_id)
        normalized_movement_mode = _normalize_movement_mode(movement_mode)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        current_room_id, current_position = self._active_participant_state(
            participant_id=participant_id,
            identity_id=identity_id,
        )
        target_position = (float(x), float(y), float(z))
        with self._connect(self.paths.runtime_db) as conn:
            target_room_id = self._resolve_room_id_for_position(
                conn,
                x=target_position[0],
                y=target_position[1],
                z=target_position[2],
            )
        if target_room_id is None:
            raise RoomStateError("position_outside_rooms")
        route = self._plan_room_route(
            source_room_id=current_room_id,
            destination_room_id=str(target_room_id),
            identity=identity,
        )
        if route is None:
            raise RoomStateError(f"route_unavailable:{target_room_id}")
        return {
            "target_kind": "coordinate",
            "target": {"x": target_position[0], "y": target_position[1], "z": target_position[2]},
            "route_preview": self._plan_route_preview(
                source_room_id=current_room_id,
                source_position=current_position,
                destination_room_id=str(target_room_id),
                destination_position=target_position,
                route=route,
                identity_id=identity_id,
                movement_mode=normalized_movement_mode,
            ),
        }

    def preview_goto_object(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        object_id: str,
        movement_mode: str = "walk",
    ) -> dict[str, Any]:
        identity = self._get_identity_record(identity_id)
        normalized_movement_mode = _normalize_movement_mode(movement_mode)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        self._require_object(object_id)
        current_room_id, current_position = self._active_participant_state(
            participant_id=participant_id,
            identity_id=identity_id,
        )
        with self._connect(self.paths.runtime_db) as conn:
            target_position = conn.execute(
                """
                SELECT room_id, x, y, z
                FROM spatial_positions
                WHERE entity_kind = 'object' AND entity_id = ?
                """,
                (object_id,),
            ).fetchone()
        if not target_position:
            raise RoomStateError("object_position_unavailable")
        target_room_id = str(target_position["room_id"] or "")
        if not target_room_id:
            raise RoomStateError("object_position_unavailable")
        destination_position = (
            float(target_position["x"]),
            float(target_position["y"]),
            float(target_position["z"]),
        )
        route = self._plan_room_route(
            source_room_id=current_room_id,
            destination_room_id=target_room_id,
            identity=identity,
        )
        if route is None:
            raise RoomStateError(f"route_unavailable:{target_room_id}")
        return {
            "target_kind": "object",
            "target": {
                "object_id": object_id,
                "room_id": target_room_id,
                "x": destination_position[0],
                "y": destination_position[1],
                "z": destination_position[2],
            },
            "route_preview": self._plan_route_preview(
                source_room_id=current_room_id,
                source_position=current_position,
                destination_room_id=target_room_id,
                destination_position=destination_position,
                route=route,
                identity_id=identity_id,
                movement_mode=normalized_movement_mode,
            ),
        }

    def preview_goto_participant(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        target_participant_id: str,
        movement_mode: str = "walk",
    ) -> dict[str, Any]:
        identity = self._get_identity_record(identity_id)
        normalized_movement_mode = _normalize_movement_mode(movement_mode)
        self._require_auth(auth_proof, participant_id=participant_id, identity_id=identity_id)
        current_room_id, current_position = self._active_participant_state(
            participant_id=participant_id,
            identity_id=identity_id,
        )
        with self._connect(self.paths.runtime_db) as conn:
            target_membership = conn.execute(
                """
                SELECT room_id, identity_id
                FROM room_participants
                WHERE participant_id = ? AND membership_state != 'left'
                ORDER BY joined_at DESC
                LIMIT 1
                """,
                (target_participant_id,),
            ).fetchone()
            target_position = conn.execute(
                """
                SELECT room_id, x, y, z
                FROM spatial_positions
                WHERE entity_kind = 'participant' AND entity_id = ?
                """,
                (target_participant_id,),
            ).fetchone()
        if not target_membership or not target_position:
            raise RoomStateError("target_participant_position_unavailable")
        target_room_id = str(target_position["room_id"] or "")
        if not target_room_id:
            raise RoomStateError("target_participant_position_unavailable")
        destination_position = (
            float(target_position["x"]),
            float(target_position["y"]),
            float(target_position["z"]),
        )
        route = self._plan_room_route(
            source_room_id=current_room_id,
            destination_room_id=target_room_id,
            identity=identity,
        )
        if route is None:
            raise RoomStateError(f"route_unavailable:{target_room_id}")
        return {
            "target_kind": "participant",
            "target": {
                "participant_id": target_participant_id,
                "identity_id": str(target_membership["identity_id"]),
                "room_id": target_room_id,
                "x": destination_position[0],
                "y": destination_position[1],
                "z": destination_position[2],
            },
            "route_preview": self._plan_route_preview(
                source_room_id=current_room_id,
                source_position=current_position,
                destination_room_id=target_room_id,
                destination_position=destination_position,
                route=route,
                identity_id=identity_id,
                movement_mode=normalized_movement_mode,
            ),
        }

    def goto_coordinate(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        x: float,
        y: float,
        z: float,
        movement_mode: str = "walk",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        preview = self.preview_goto_coordinate(
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=auth_proof,
            x=x,
            y=y,
            z=z,
            movement_mode=movement_mode,
        )
        normalized_movement_mode = _normalize_movement_mode(movement_mode)
        route = list(preview["route_preview"]["steps"])
        execution_route = []
        for step in route:
            execution_step = dict(step)
            execution_step.pop("step_index", None)
            execution_step.pop("step_distance_m", None)
            execution_step.pop("entry_position", None)
            execution_step.pop("source_entry_position", None)
            execution_step.pop("destination_entry_position", None)
            execution_route.append(execution_step)
        movement_metadata = dict(metadata or {})
        movement_metadata.setdefault("goto_target_kind", "coordinate")
        movement_metadata.setdefault("movement_mode", normalized_movement_mode)
        movement_metadata["goto_route_length"] = len(execution_route)
        movement = self._start_participant_movement(
            participant_id=participant_id,
            identity_id=identity_id,
            target_kind="coordinate",
            route=execution_route,
            route_preview=dict(preview["route_preview"]),
            target={"x": float(x), "y": float(y), "z": float(z)},
            metadata=movement_metadata,
        )
        return {
            "target_kind": "coordinate",
            "target": {
                "x": float(x),
                "y": float(y),
                "z": float(z),
            },
            "route_preview": preview["route_preview"],
            "movement": movement,
            "location": self._inspect_participant_location_internal(
                participant_id=participant_id,
                identity_id=identity_id,
            ),
        }

    def goto_object(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        object_id: str,
        movement_mode: str = "walk",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        preview = self.preview_goto_object(
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=auth_proof,
            object_id=object_id,
            movement_mode=movement_mode,
        )
        normalized_movement_mode = _normalize_movement_mode(movement_mode)
        target = dict(preview["target"])
        execution_route = []
        for step in preview["route_preview"]["steps"]:
            execution_step = dict(step)
            execution_step.pop("step_index", None)
            execution_step.pop("step_distance_m", None)
            execution_step.pop("entry_position", None)
            execution_step.pop("source_entry_position", None)
            execution_step.pop("destination_entry_position", None)
            execution_route.append(execution_step)
        movement_metadata = dict(metadata or {})
        movement_metadata.setdefault("goto_target_kind", "object")
        movement_metadata.setdefault("goto_target_id", object_id)
        movement_metadata.setdefault("movement_mode", normalized_movement_mode)
        movement_metadata["goto_route_length"] = len(execution_route)
        movement = self._start_participant_movement(
            participant_id=participant_id,
            identity_id=identity_id,
            target_kind="object",
            route=execution_route,
            route_preview=dict(preview["route_preview"]),
            target=target,
            metadata=movement_metadata,
        )
        return {
            "target_kind": "object",
            "target": target,
            "route_preview": preview["route_preview"],
            "movement": movement,
            "location": self._inspect_participant_location_internal(
                participant_id=participant_id,
                identity_id=identity_id,
            ),
        }

    def goto_participant(
        self,
        *,
        participant_id: str,
        identity_id: str,
        auth_proof: str,
        target_participant_id: str,
        movement_mode: str = "walk",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        preview = self.preview_goto_participant(
            participant_id=participant_id,
            identity_id=identity_id,
            auth_proof=auth_proof,
            target_participant_id=target_participant_id,
            movement_mode=movement_mode,
        )
        normalized_movement_mode = _normalize_movement_mode(movement_mode)
        target = dict(preview["target"])
        execution_route = []
        for step in preview["route_preview"]["steps"]:
            execution_step = dict(step)
            execution_step.pop("step_index", None)
            execution_step.pop("step_distance_m", None)
            execution_step.pop("entry_position", None)
            execution_step.pop("source_entry_position", None)
            execution_step.pop("destination_entry_position", None)
            execution_route.append(execution_step)
        movement_metadata = dict(metadata or {})
        movement_metadata.setdefault("goto_target_kind", "participant")
        movement_metadata.setdefault("goto_target_id", target_participant_id)
        movement_metadata.setdefault("movement_mode", normalized_movement_mode)
        movement_metadata["goto_route_length"] = len(execution_route)
        movement = self._start_participant_movement(
            participant_id=participant_id,
            identity_id=identity_id,
            target_kind="participant",
            route=execution_route,
            route_preview=dict(preview["route_preview"]),
            target=target,
            metadata=movement_metadata,
        )
        return {
            "target_kind": "participant",
            "target": target,
            "route_preview": preview["route_preview"],
            "movement": movement,
            "location": self._inspect_participant_location_internal(
                participant_id=participant_id,
                identity_id=identity_id,
            ),
        }

    def _bridge_solana_enabled(self) -> bool:
        return bool(getattr(self.config, "bridge_solana_enabled", False))

    def _checked_commerce_amount(self, amount: Any, asset_code: str) -> Decimal:
        if not isinstance(amount, str) or _COMMERCE_AMOUNT_RE.fullmatch(amount) is None:
            raise CommerceAccountError("invalid_amount")
        value = Decimal(amount)
        if value <= 0:
            raise CommerceAccountError("invalid_amount")
        configured = str(getattr(self.config, "bridge_asset_code", "") or "")
        decimals = getattr(self.config, "bridge_mint_decimals", None)
        if configured and asset_code == configured and decimals is not None:
            units = value * (Decimal(10) ** int(decimals))
            if units != units.to_integral_value():
                raise CommerceAccountError("invalid_amount")
            return value
        exponent = value.as_tuple().exponent
        if not isinstance(exponent, int) or exponent < -18:
            raise CommerceAccountError("invalid_amount")
        return value

    def _begin_immediate(self, conn: sqlite3.Connection) -> None:
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            conn.rollback()
            conn.execute("BEGIN IMMEDIATE")

    def _commerce_account_for_update(self, conn: sqlite3.Connection, account_id: str) -> sqlite3.Row:
        row = conn.execute(
            """
            SELECT account_id, owner_identity_id, asset_code, balance, status,
                   created_at, updated_at, metadata_json
            FROM commerce_accounts
            WHERE account_id = ?
            """,
            (account_id,),
        ).fetchone()
        if not row:
            raise CommerceAccountError("unknown_account")
        if row["status"] != "active":
            raise CommerceAccountError("inactive_account")
        return row

    def _set_commerce_balance(
        self,
        conn: sqlite3.Connection,
        account_id: str,
        balance: Decimal,
        now: str,
    ) -> None:
        conn.execute(
            """
            UPDATE commerce_accounts
            SET balance = ?, updated_at = ?
            WHERE account_id = ?
            """,
            (_decimal_str(balance), now, account_id),
        )

    def _insert_commerce_ledger(
        self,
        conn: sqlite3.Connection,
        *,
        account_id: str,
        entry_type: str,
        amount: Decimal,
        related_record_ref: str | None,
        occurred_at: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        if entry_type == "reversal":
            raise CommerceAccountError("reversal_not_supported")
        conn.execute(
            """
            INSERT INTO commerce_ledger_entries (
                ledger_entry_id, account_id, entry_type, amount,
                related_record_ref, occurred_at, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                _uuid(),
                account_id,
                entry_type,
                _decimal_str(amount),
                related_record_ref,
                occurred_at,
                json.dumps(metadata or {}),
            ),
        )

    def _insert_bridge_event(
        self,
        conn: sqlite3.Connection,
        *,
        subject_id: str,
        event_kind: str,
        record_id: str,
        payload: dict[str, Any],
        created_at: str,
    ) -> None:
        if event_kind not in _BRIDGE_EVENT_KINDS or not subject_id or not record_id:
            raise CommerceAccountError("invalid_bridge_event")
        conn.execute(
            """
            INSERT INTO bridge_events (
                event_id, subject_id, event_kind, record_id, payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                _uuid(),
                subject_id,
                event_kind,
                record_id,
                json.dumps(payload),
                created_at,
            ),
        )

    def _commerce_write(
        self,
        *,
        auth_proof: str,
        participant_id: str,
        identity_id: str,
        action_id: str,
        apply,
        before_begin=None,
    ):
        self._require_identity(identity_id)
        login_id, client_message_id, seen_at = self._read_login_proof(
            auth_proof,
            participant_id=participant_id,
            identity_id=identity_id,
        )
        if before_begin is not None:
            before_begin()
        conn = self._connect(self.paths.runtime_db)
        started = False
        try:
            self._begin_immediate(conn)
            started = True
            replay_scope = f"login:{login_id}"
            seen = conn.execute(
                """
                SELECT 1 FROM replay_cache
                WHERE participant_id = ? AND message_id = ?
                """,
                (replay_scope, client_message_id),
            ).fetchone()
            if seen:
                raise AuthProofError("replay_detected")
            try:
                conn.execute(
                    """
                    INSERT INTO replay_cache (participant_id, message_id, seen_at)
                    VALUES (?, ?, ?)
                    """,
                    (replay_scope, client_message_id, seen_at),
                )
            except sqlite3.IntegrityError as exc:
                raise AuthProofError("replay_detected") from exc
            self._enforce_rate_limit(
                identity_id=identity_id,
                action_id=action_id,
                conn=conn,
                prune=False,
            )
            result = apply(conn)
            conn.commit()
            started = False
            return result
        except Exception:
            if started:
                try:
                    conn.rollback()
                except sqlite3.Error:
                    pass
            raise

    def ensure_commerce_account(
        self,
        *,
        owner_identity_id: str,
        asset_code: str,
        participant_id: str,
        auth_proof: str,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Retired server ledger. This does not write a balance."""
        raise CommerceAccountError("retired_ledger")

    def credit_account(
        self,
        *,
        account_id: str,
        owner_identity_id: str,
        participant_id: str,
        auth_proof: str,
        amount: str | int | float | Decimal,
    ) -> None:
        """Retired server ledger. This does not write a balance."""
        raise CommerceAccountError("retired_ledger")

    def _reject_credit_when_bridge_enabled(self) -> None:
        if self._bridge_solana_enabled():
            raise CommerceAccountError("credit_not_permitted")

    def transfer_between_accounts(
        self,
        *,
        from_account_id: str,
        to_account_id: str,
        initiated_by_identity_id: str,
        participant_id: str,
        auth_proof: str,
        amount: str | int | float | Decimal,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Retired server ledger. This does not write a balance."""
        raise CommerceAccountError("retired_ledger")

    def spend_restricted_balance(
        self,
        *,
        participant_id: str,
        auth_proof: str,
        balance_id: str,
        destination: str,
        amount: str,
        kind: str,
        client_request_id: str,
    ) -> dict[str, Any]:
        """Spend one published restricted balance. Does not move a commerce account or call Solana."""
        identity_id = self._identity_id_for_auth_proof(auth_proof, participant_id)

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            del conn
            registry = self._connect(self.paths.registry_db)
            self._begin_immediate(registry)
            try:
                if not self._restricted_spend_recorded(registry, identity_id, client_request_id):
                    self._refuse_canonical_transfer(identity_id, destination, registry)
                result = _ALLOWLISTS.spend_restricted_balance(
                    registry,
                    balance_id=balance_id,
                    owner_identity_id=identity_id,
                    destination=destination,
                    amount=amount,
                    kind=kind,
                    client_request_id=client_request_id,
                )
                registry.commit()
            except _ALLOWLISTS.AllowlistError as exc:
                registry.rollback()
                raise CommerceAccountError(exc.code) from None
            except Exception:
                registry.rollback()
                raise
            return result

        return self._commerce_write(
            auth_proof=auth_proof,
            participant_id=participant_id,
            identity_id=identity_id,
            action_id="commerce_restricted_spend",
            apply=apply,
        )

    def receive_restricted_balance(
        self,
        *,
        participant_id: str,
        auth_proof: str,
        balance_id: str,
        source: str,
        amount: str,
        client_request_id: str,
    ) -> dict[str, Any]:
        """Credit one published restricted balance from an incoming wallet.

        A transfer freeze blocks a spend. It does not block this receipt.
        This does not debit another balance, credit a commerce account, or call Solana.
        """
        identity_id = self._identity_id_for_auth_proof(auth_proof, participant_id)

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            del conn
            registry = self._connect(self.paths.registry_db)
            self._begin_immediate(registry)
            try:
                result = _ALLOWLISTS.receive_restricted_balance(
                    registry,
                    balance_id=balance_id,
                    owner_identity_id=identity_id,
                    source=source,
                    amount=amount,
                    client_request_id=client_request_id,
                )
                registry.commit()
            except _ALLOWLISTS.AllowlistError as exc:
                registry.rollback()
                raise CommerceAccountError(exc.code) from None
            except Exception:
                registry.rollback()
                raise
            return result

        return self._commerce_write(
            auth_proof=auth_proof,
            participant_id=participant_id,
            identity_id=identity_id,
            action_id="commerce_restricted_receipt",
            apply=apply,
        )

    def issue_restricted_balance(
        self,
        *,
        participant_id: str,
        auth_proof: str,
        balance_id: str,
        owner_identity_id: str,
        allowlist_id: str,
        amount: str,
        payout_wallet: dict[str, str | None],
        incoming: list[dict[str, str | None]] | None = None,
        expires_at: str | None = None,
        lifetime_seconds: int | None = None,
    ) -> dict[str, Any]:
        """Issue one restricted balance. Does not move a commerce account or call Solana.

        This is not a coupon or a gift card. Those are SPRAWL_COUPON_PROGRAM_SPEC_V1.md.

        ``expires_at`` or ``lifetime_seconds`` is optional. Omitting both leaves
        the balance open.
        """
        identity_id = self._identity_id_for_auth_proof(auth_proof, participant_id)

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            del conn
            registry = self._connect(self.paths.registry_db)
            self._begin_immediate(registry)
            try:
                result = _ALLOWLISTS.issue_restricted_balance(
                    registry,
                    balance_id=balance_id,
                    issuer_identity_id=identity_id,
                    owner_identity_id=owner_identity_id,
                    allowlist_id=allowlist_id,
                    amount=amount,
                    payout_wallet=payout_wallet,
                    incoming=incoming,
                    expires_at=expires_at,
                    lifetime_seconds=lifetime_seconds,
                )
                registry.commit()
            except _ALLOWLISTS.AllowlistError as exc:
                registry.rollback()
                raise CommerceAccountError(exc.code) from None
            except Exception:
                registry.rollback()
                raise
            return result

        return self._commerce_write(
            auth_proof=auth_proof,
            participant_id=participant_id,
            identity_id=identity_id,
            action_id="commerce_restricted_issue",
            apply=apply,
        )

    def create_escrow(
        self,
        *,
        from_account_id: str,
        to_account_id: str,
        created_by_identity_id: str,
        participant_id: str,
        auth_proof: str,
        amount: str | int | float | Decimal,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Retired server ledger. This does not write a balance."""
        raise CommerceAccountError("retired_ledger")

    def release_escrow(
        self,
        *,
        escrow_id: str,
        created_by_identity_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> None:
        """Retired server ledger. This does not write a balance."""
        raise CommerceAccountError("retired_ledger")

    def _bound_commerce_page_limit(self, limit: Any) -> int:
        if limit is None:
            return DEFAULT_COMMERCE_PAGE_LIMIT
        if isinstance(limit, bool):
            raise SprawlNodeError("invalid_limit")
        if isinstance(limit, str):
            body = limit.strip()
            if not body or body[0] == "-" or not body.isdigit():
                raise SprawlNodeError("invalid_limit")
            value = int(body)
        elif isinstance(limit, int):
            value = limit
        else:
            raise SprawlNodeError("invalid_limit")
        if value < 1:
            raise SprawlNodeError("invalid_limit")
        return min(value, MAX_COMMERCE_PAGE_LIMIT)

    def _commerce_keyset(self, created_at: Any, row_id: Any) -> tuple[str, str] | None:
        """Both cursor fields, or neither. A foreign id is a seek key, not a lookup."""
        absent_created = created_at is None or created_at == ""
        absent_id = row_id is None or row_id == ""
        if absent_created and absent_id:
            return None
        if absent_created or absent_id or not isinstance(created_at, str) or not isinstance(row_id, str):
            raise SprawlNodeError("invalid_cursor")
        return created_at, row_id

    def _commerce_page_result(
        self,
        rows: list[sqlite3.Row],
        bounded: int,
        cursor: tuple[str, str] | None,
        id_key: str,
    ) -> dict[str, Any]:
        has_more = len(rows) > bounded
        if has_more:
            rows = rows[:bounded]
        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            metadata = json.loads(item.pop("metadata_json") or "{}")
            if isinstance(metadata, dict):
                metadata.pop("landing_mismatch_count", None)
            item["metadata"] = metadata
            items.append(item)
        if items:
            next_cursor = {"created_at": items[-1]["created_at"], id_key: items[-1][id_key]}
        elif cursor is not None:
            next_cursor = {"created_at": cursor[0], id_key: cursor[1]}
        else:
            next_cursor = None
        return {"items": items, "next_cursor": next_cursor, "has_more": has_more}

    def page_accounts(
        self,
        viewer_identity_id: str,
        *,
        limit: Any = None,
        after_created_at: Any = None,
        after_account_id: Any = None,
        asset_code: str | None = None,
    ) -> dict[str, Any]:
        """Retired server ledger. This does not write a balance."""
        raise CommerceAccountError("retired_ledger")

    def page_transfers(
        self,
        viewer_identity_id: str,
        *,
        limit: Any = None,
        after_created_at: Any = None,
        after_transfer_id: Any = None,
    ) -> dict[str, Any]:
        """Retired server ledger. This does not write a balance."""
        raise CommerceAccountError("retired_ledger")

    def page_escrows(
        self,
        viewer_identity_id: str,
        *,
        limit: Any = None,
        after_created_at: Any = None,
        after_escrow_id: Any = None,
    ) -> dict[str, Any]:
        """Retired server ledger. This does not write a balance."""
        raise CommerceAccountError("retired_ledger")

    def _bridge_config_error(self) -> str | None:
        if not self._bridge_solana_enabled():
            return "bridge_not_configured"
        asset = str(self.config.bridge_asset_code or "").strip()
        mint = str(self.config.bridge_mint or "").strip()
        deposit = str(self.config.bridge_deposit_address or "").strip()
        custodian = str(self.config.bridge_custodian_subject_id or "").strip()
        commitment = str(self.config.bridge_commitment or "").strip()
        decimals = self.config.bridge_mint_decimals

        def missing(value: str) -> bool:
            return (not value) or value.startswith("<")

        if (
            missing(asset)
            or asset in _BRIDGE_FORBIDDEN_ASSETS
            or missing(mint)
            or missing(deposit)
            or missing(custodian)
            or commitment not in {"finalized", "confirmed"}
            or isinstance(decimals, bool)
            or not isinstance(decimals, int)
            or decimals < 0
            or decimals > 18
        ):
            return "bridge_not_configured"
        return None

    def _require_bridge_configured(self) -> None:
        detail = self._bridge_config_error()
        if detail:
            raise SprawlNodeError(detail)

    def _bridge_base_units(self, amount: Decimal) -> int:
        decimals = self.config.bridge_mint_decimals
        if isinstance(decimals, bool) or not isinstance(decimals, int):
            raise CommerceAccountError("invalid_amount")
        units = amount * (Decimal(10) ** int(decimals))
        if units != units.to_integral_value() or units < 0:
            raise CommerceAccountError("invalid_amount")
        return int(units)

    def _runtime_immediate(self, apply):
        conn = self._connect(self.paths.runtime_db)
        started = False
        try:
            self._begin_immediate(conn)
            started = True
            result = apply(conn)
            conn.commit()
            started = False
            return result
        except _BridgeUnchanged:
            if started:
                try:
                    conn.rollback()
                except sqlite3.Error:
                    pass
            return None
        except Exception:
            if started:
                try:
                    conn.rollback()
                except sqlite3.Error:
                    pass
            raise

    def _identity_id_for_auth_proof(self, auth_proof: str, participant_id: str) -> str:
        if not str(participant_id or "").strip() or not str(auth_proof or "").strip():
            raise AuthProofError("missing_auth_proof")
        try:
            login_id, session_token, _client_message_id = auth_proof.split(":", 2)
        except ValueError as exc:
            raise AuthProofError("malformed_auth_proof") from exc
        now = _utcnow()
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                """
                SELECT identity_id, session_token, expires_at, status
                FROM session_logins
                WHERE login_id = ?
                """,
                (login_id,),
            ).fetchone()
        if not row:
            raise AuthProofError("unknown_login_id")
        if row["status"] != "active":
            raise AuthProofError("inactive_login")
        if row["expires_at"] <= now:
            raise AuthProofError("expired_login")
        if not _secret_matches(str(row["session_token"] or ""), session_token):
            raise AuthProofError("session_token_mismatch")
        return str(row["identity_id"])

    def _public_bridge_row(self, row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item.pop("signed_tx", None)
        metadata = json.loads(item.pop("metadata_json") or "{}")
        metadata.pop("landing_mismatch_count", None)
        item["metadata"] = metadata
        if "created_at" not in item:
            if item.get("observed_at"):
                item["created_at"] = item["observed_at"]
            elif item.get("requested_at"):
                item["created_at"] = item["requested_at"]
        return item

    def _fetch_bridge_deposit(self, deposit_id: str) -> sqlite3.Row | None:
        with self._connect(self.paths.runtime_db) as conn:
            return conn.execute(
                "SELECT * FROM bridge_deposits WHERE deposit_id = ?",
                (deposit_id,),
            ).fetchone()

    def _fetch_bridge_withdrawal(self, withdrawal_id: str) -> sqlite3.Row | None:
        with self._connect(self.paths.runtime_db) as conn:
            return conn.execute(
                "SELECT * FROM bridge_withdrawals WHERE withdrawal_id = ?",
                (withdrawal_id,),
            ).fetchone()

    def _require_bridge_deposit(self, deposit_id: str) -> sqlite3.Row:
        row = self._fetch_bridge_deposit(deposit_id)
        if row is None:
            raise CommerceAccountError("unknown_deposit")
        return row

    def _require_bridge_withdrawal(self, withdrawal_id: str) -> sqlite3.Row:
        row = self._fetch_bridge_withdrawal(withdrawal_id)
        if row is None:
            raise CommerceAccountError("unknown_withdrawal")
        return row

    def _sum_withdrawal_base_units(
        self,
        conn: sqlite3.Connection,
        *,
        status: str,
        asset_code: str,
        exclude_withdrawal_id: str | None = None,
    ) -> int:
        rows = conn.execute(
            """
            SELECT withdrawal_id, amount
            FROM bridge_withdrawals
            WHERE asset_code = ? AND status = ?
            """,
            (asset_code, status),
        ).fetchall()
        total = 0
        for row in rows:
            if exclude_withdrawal_id and row["withdrawal_id"] == exclude_withdrawal_id:
                continue
            total += self._bridge_base_units(Decimal(str(row["amount"])))
        return total

    def _sum_credited_deposit_base_units(self, conn: sqlite3.Connection, asset_code: str) -> int:
        rows = conn.execute(
            """
            SELECT amount
            FROM bridge_deposits
            WHERE asset_code = ? AND status = 'deposit_credited'
            """,
            (asset_code,),
        ).fetchall()
        return sum(self._bridge_base_units(Decimal(str(row["amount"]))) for row in rows)

    def _open_bridge_account(self, conn: sqlite3.Connection, owner_identity_id: str, asset_code: str) -> str:
        if str(asset_code) in _BRIDGE_FORBIDDEN_ASSETS:
            raise CommerceAccountError("play_credit_not_bridged")
        existing = conn.execute(
            """
            SELECT account_id
            FROM commerce_accounts
            WHERE owner_identity_id = ? AND asset_code = ? AND status = 'active'
            """,
            (owner_identity_id, asset_code),
        ).fetchone()
        if existing:
            return str(existing["account_id"])
        account_id = _uuid()
        now = _utcnow()
        try:
            conn.execute(
                """
                INSERT INTO commerce_accounts (
                    account_id, owner_identity_id, asset_code, balance, status,
                    created_at, updated_at, metadata_json
                ) VALUES (?, ?, ?, '0', 'active', ?, ?, '{}')
                """,
                (account_id, owner_identity_id, asset_code, now, now),
            )
        except sqlite3.IntegrityError:
            raced = conn.execute(
                """
                SELECT account_id
                FROM commerce_accounts
                WHERE owner_identity_id = ? AND asset_code = ? AND status = 'active'
                """,
                (owner_identity_id, asset_code),
            ).fetchone()
            if raced is None:
                raise
            return str(raced["account_id"])
        return account_id

    def bridge_deposit_instructions(self, identity_id: str) -> dict[str, Any]:
        self._require_bridge_configured()
        return {
            "cluster": self.config.bridge_cluster,
            "mint": self.config.bridge_mint,
            "deposit_address": self.config.bridge_deposit_address,
            "asset_code": self.config.bridge_asset_code,
            "memo": identity_id,
            "commitment": self.config.bridge_commitment,
        }

    def bridge_health_fields(self) -> dict[str, Any] | None:
        if not self._bridge_solana_enabled():
            return None
        with self._connect(self.paths.runtime_db) as conn:
            checkpoint = conn.execute(
                """
                SELECT last_ok_at
                FROM bridge_watcher_checkpoint
                WHERE checkpoint_id = 'solana'
                """
            ).fetchone()
            sent = conn.execute(
                "SELECT COUNT(*) FROM bridge_withdrawals WHERE status = 'withdrawal_sent'"
            ).fetchone()[0]
        return {
            "bridge_enabled": True,
            "bridge_preflight": "ok" if self.bridge_preflight() is None else "bridge_not_configured",
            "bridge_watcher_last_ok_at": None if checkpoint is None else checkpoint["last_ok_at"],
            "bridge_withdrawals_sent": int(sent),
        }

    def bridge_preflight(self) -> str | None:
        """None when the watcher may poll. This does not call Solana."""
        if not self._bridge_solana_enabled():
            return "bridge_disabled"
        if self._bridge_config_error() is not None:
            return "bridge_not_configured"
        if str(self.config.bridge_cluster or "") not in {"devnet", "testnet", "mainnet-beta"}:
            return "bridge_not_configured"
        if not pubkey_ok(str(self.config.bridge_mint or "")) or not pubkey_ok(
            str(self.config.bridge_deposit_address or "")
        ):
            return "bridge_not_configured"
        if not rpc_url_ok(os.environ.get("SPRAWL_SOLANA_RPC_URL", "")):
            return "bridge_not_configured"
        if not signer_secret_ok(os.environ.get("SPRAWL_BRIDGE_SIGNER_KEY", "")):
            return "bridge_not_configured"
        return None

    def observe_bridge_deposit(
        self,
        *,
        external_tx_ref: str,
        amount: str | None = None,
        subject_id: str | None = None,
        rejected_reason: str | None = None,
        source_address: str | None = None,
    ) -> str:
        """Record a classified signature. Does not credit and does not call Solana."""
        self._require_bridge_configured()
        if not isinstance(external_tx_ref, str) or not external_tx_ref.strip():
            raise CommerceAccountError("invalid_amount")
        external_tx_ref = external_tx_ref.strip()
        asset = str(self.config.bridge_asset_code).strip()
        if rejected_reason:
            amount_text = "0" if amount is None else str(amount)
            stored_subject = None
        else:
            if not subject_id:
                rejected_reason = "missing_subject"
                amount_text = "0" if amount is None else str(amount)
                stored_subject = None
            else:
                amount_dec = self._checked_commerce_amount(amount, asset)
                amount_text = _decimal_str(amount_dec)
                self._require_identity(str(subject_id))
                stored_subject = str(subject_id)

        def apply(conn: sqlite3.Connection) -> str:
            existing = conn.execute(
                """
                SELECT deposit_id, amount, status, metadata_json
                FROM bridge_deposits
                WHERE external_chain_ref = 'solana' AND external_tx_ref = ?
                """,
                (external_tx_ref,),
            ).fetchone()
            if existing:
                if (
                    not rejected_reason
                    and str(existing["amount"]) != amount_text
                    and existing["status"] in {"deposit_observed", "deposit_confirmed"}
                ):
                    meta = json.loads(existing["metadata_json"] or "{}")
                    meta["reason"] = "amount_conflict"
                    conn.execute(
                        """
                        UPDATE bridge_deposits
                        SET status = 'deposit_rejected', metadata_json = ?
                        WHERE deposit_id = ?
                          AND status IN ('deposit_observed', 'deposit_confirmed')
                        """,
                        (json.dumps(meta), existing["deposit_id"]),
                    )
                return str(existing["deposit_id"])
            deposit_id = _uuid()
            now = _utcnow()
            status = "deposit_rejected" if rejected_reason else "deposit_observed"
            metadata = {"reason": rejected_reason} if rejected_reason else {}
            if (
                not rejected_reason
                and isinstance(source_address, str)
                and _SOLANA_ADDRESS_RE.fullmatch(source_address)
            ):
                metadata["source_address"] = source_address
            conn.execute(
                """
                INSERT INTO bridge_deposits (
                    deposit_id, subject_id, custodian_subject_id, custodian_subject_type,
                    external_chain_ref, external_tx_ref, asset_code, amount, status,
                    observed_at, confirmed_at, credited_at, account_id, metadata_json
                ) VALUES (?, ?, ?, 'custodian', 'solana', ?, ?, ?, ?, ?, NULL, NULL, NULL, ?)
                """,
                (
                    deposit_id,
                    stored_subject,
                    str(self.config.bridge_custodian_subject_id).strip(),
                    external_tx_ref,
                    asset,
                    amount_text,
                    status,
                    now,
                    json.dumps(metadata),
                ),
            )
            return deposit_id

        try:
            return self._runtime_immediate(apply)
        except sqlite3.IntegrityError:
            with self._connect(self.paths.runtime_db) as conn:
                row = conn.execute(
                    """
                    SELECT deposit_id
                    FROM bridge_deposits
                    WHERE external_chain_ref = 'solana' AND external_tx_ref = ?
                    """,
                    (external_tx_ref,),
                ).fetchone()
            if row is None:
                raise
            return str(row["deposit_id"])

    def confirm_bridge_deposit(self, deposit_id: str) -> dict[str, Any]:
        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            now = _utcnow()
            updated = conn.execute(
                """
                UPDATE bridge_deposits
                SET status = 'deposit_confirmed', confirmed_at = ?
                WHERE deposit_id = ? AND status = 'deposit_observed'
                """,
                (now, deposit_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            row = conn.execute(
                "SELECT * FROM bridge_deposits WHERE deposit_id = ?",
                (deposit_id,),
            ).fetchone()
            return self._public_bridge_row(row)

        result = self._runtime_immediate(apply)
        if result is None:
            return self._public_bridge_row(self._require_bridge_deposit(deposit_id))
        return result

    def _sanction_reason(
        self,
        identity_id: str | None,
        *,
        outbound: bool,
        destination: str | None,
        addresses: list[str],
    ) -> str | None:
        """Read a published sanction. A missing table is no sanction. This does not write one."""
        identity = str(identity_id or "").strip()
        checked = [str(item).strip() for item in addresses if str(item or "").strip()]
        if not identity and not checked:
            return None
        now = _utcnow()
        with self._connect(self.paths.registry_db) as conn:
            if _SANCTIONS.bridge_frozen(conn, identity, now=now):
                return "bridge_frozen"
            if outbound and _SANCTIONS.transfer_frozen(conn, identity, now=now):
                return "transfer_frozen"
            for address in checked:
                if _SANCTIONS.wallet_banned(conn, address, now=now):
                    return "wallet_banned"
            if outbound and not _SANCTIONS.destination_allowed(
                conn,
                identity,
                str(destination or ""),
                now=now,
            ):
                return "destination_not_allowed"
        return None

    def _canonical_transfer_reason(
        self,
        identity_id: str,
        destination: str | None,
        conn: sqlite3.Connection | None = None,
    ) -> str | None:
        """Section 8.3 and 8.4. A bridge freeze alone does not block a canonical send."""
        now = _utcnow()

        def read(db: sqlite3.Connection) -> str | None:
            if _SANCTIONS.transfer_frozen(db, identity_id, now=now):
                return "transfer_frozen"
            if not _SANCTIONS.destination_allowed(
                db,
                identity_id,
                str(destination or ""),
                now=now,
            ):
                return "destination_not_allowed"
            return None

        if conn is not None:
            return read(conn)
        with self._connect(self.paths.registry_db) as db:
            return read(db)

    def _refuse_canonical_transfer(
        self,
        identity_id: str,
        destination: str | None,
        conn: sqlite3.Connection | None = None,
    ) -> None:
        reason = self._canonical_transfer_reason(identity_id, destination, conn)
        if reason:
            raise CommerceAccountError(reason)

    def _restricted_spend_recorded(
        self,
        conn: sqlite3.Connection,
        owner_identity_id: str,
        client_request_id: str,
    ) -> bool:
        present = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'restricted_spends'"
        ).fetchone()
        if present is None:
            return False
        row = conn.execute(
            """
            SELECT 1 FROM restricted_spends
            WHERE owner_identity_id = ? AND client_request_id = ?
            """,
            (owner_identity_id, client_request_id),
        ).fetchone()
        return row is not None

    def _release_approved_withdrawal(
        self,
        conn: sqlite3.Connection,
        row: sqlite3.Row,
        reason: str,
    ) -> dict[str, Any]:
        if str(row["status"]) != "withdrawal_approved" or row["external_tx_ref"]:
            raise _BridgeUnchanged()
        now = _utcnow()
        metadata = json.loads(row["metadata_json"] or "{}")
        metadata["reason"] = reason
        updated = conn.execute(
            """
            UPDATE bridge_withdrawals
            SET status = 'withdrawal_failed', completed_at = ?, metadata_json = ?
            WHERE withdrawal_id = ? AND status = 'withdrawal_approved' AND external_tx_ref IS NULL
            """,
            (now, json.dumps(metadata), row["withdrawal_id"]),
        )
        if updated.rowcount != 1:
            raise _BridgeUnchanged()
        amount_dec = Decimal(str(row["amount"]))
        account = self._commerce_account_for_update(conn, str(row["account_id"]))
        self._set_commerce_balance(
            conn,
            str(row["account_id"]),
            Decimal(str(account["balance"])) + amount_dec,
            now,
        )
        self._insert_commerce_ledger(
            conn,
            account_id=str(row["account_id"]),
            entry_type="hold_released",
            amount=amount_dec,
            related_record_ref=str(row["withdrawal_id"]),
            occurred_at=now,
        )
        self._insert_bridge_event(
            conn,
            subject_id=str(row["subject_id"]),
            event_kind="bridge.withdrawal_failed",
            record_id=str(row["withdrawal_id"]),
            payload={
                "status": "withdrawal_failed",
                "asset_code": str(row["asset_code"]),
                "amount": _decimal_str(amount_dec),
                "destination_ref": str(row["destination_ref"]),
                "reason": reason,
            },
            created_at=now,
        )
        current = conn.execute(
            "SELECT * FROM bridge_withdrawals WHERE withdrawal_id = ?",
            (row["withdrawal_id"],),
        ).fetchone()
        return self._public_bridge_row(current)

    def _fail_open_wrap(self, conn: sqlite3.Connection, row: sqlite3.Row, reason: str) -> dict[str, Any]:
        if str(row["status"]) != "wrap_custody_opened" or row["released_at"] is not None or row["external_tx_ref"]:
            raise _BridgeUnchanged()
        now = _utcnow()
        updated = conn.execute(
            """
            UPDATE bridge_wraps
            SET status = 'wrap_failed', completed_at = ?, released_at = ?
            WHERE wrap_id = ?
              AND status = 'wrap_custody_opened'
              AND released_at IS NULL
              AND external_tx_ref IS NULL
            """,
            (now, now, row["wrap_id"]),
        )
        if updated.rowcount != 1:
            raise _BridgeUnchanged()
        self._restore_wrapped_item(conn, row, actor_id=str(row["owner_subject_id"]), reason=reason)
        self._insert_bridge_event(
            conn,
            subject_id=str(row["owner_subject_id"]),
            event_kind="bridge.wrap_failed",
            record_id=str(row["wrap_id"]),
            payload={
                "status": "wrap_failed",
                "item_id": str(row["item_id"]),
                "wrap_class": str(row["wrap_class"]),
                "reason": reason,
            },
            created_at=now,
        )
        current = conn.execute(
            "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
            (row["wrap_id"],),
        ).fetchone()
        return self._public_bridge_row(current)

    def _fail_open_unwrap(self, conn: sqlite3.Connection, row: sqlite3.Row, reason: str) -> dict[str, Any]:
        if str(row["status"]) != "unwrap_requested" or row["external_tx_ref"]:
            raise _BridgeUnchanged()
        now = _utcnow()
        metadata = json.loads(row["metadata_json"] or "{}")
        metadata["reason"] = reason
        updated = conn.execute(
            """
            UPDATE bridge_unwraps
            SET status = 'unwrap_failed', completed_at = ?, metadata_json = ?
            WHERE unwrap_id = ? AND status = 'unwrap_requested' AND external_tx_ref IS NULL
            """,
            (now, json.dumps(metadata), row["unwrap_id"]),
        )
        if updated.rowcount != 1:
            raise _BridgeUnchanged()
        self._insert_bridge_event(
            conn,
            subject_id=str(row["owner_subject_id"]),
            event_kind="bridge.unwrap_failed",
            record_id=str(row["unwrap_id"]),
            payload={
                "status": "unwrap_failed",
                "wrap_id": str(row["wrap_id"]),
                "item_id": str(row["item_id"]),
                "wrap_class": str(row["wrap_class"]),
                "reason": reason,
            },
            created_at=now,
        )
        current = conn.execute(
            "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
            (row["unwrap_id"],),
        ).fetchone()
        return self._public_bridge_row(current)

    def credit_bridge_deposit(self, deposit_id: str) -> dict[str, Any]:
        """Credit once. Does not call credit_account and does not call Solana."""
        preview = self._fetch_bridge_deposit(deposit_id)
        if preview is None:
            raise CommerceAccountError("unknown_deposit")
        if preview["subject_id"] and preview["status"] in {"deposit_observed", "deposit_confirmed"}:
            self._require_identity(str(preview["subject_id"]))

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_deposits WHERE deposit_id = ?",
                (deposit_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_deposit")
            if row["status"] not in {"deposit_observed", "deposit_confirmed"} or not row["subject_id"]:
                raise _BridgeUnchanged()
            metadata = json.loads(row["metadata_json"] or "{}")
            if str(row["asset_code"]) in _BRIDGE_FORBIDDEN_ASSETS:
                metadata["reason"] = "play_credit_not_bridged"
                now = _utcnow()
                updated = conn.execute(
                    """
                    UPDATE bridge_deposits
                    SET status = 'deposit_rejected', metadata_json = ?
                    WHERE deposit_id = ?
                      AND status IN ('deposit_observed', 'deposit_confirmed')
                    """,
                    (json.dumps(metadata), deposit_id),
                )
                if updated.rowcount != 1:
                    raise _BridgeUnchanged()
                current = conn.execute(
                    "SELECT * FROM bridge_deposits WHERE deposit_id = ?",
                    (deposit_id,),
                ).fetchone()
                return self._public_bridge_row(current)
            source = metadata.get("source_address")
            reason = self._sanction_reason(
                str(row["subject_id"]),
                outbound=False,
                destination=None,
                addresses=[source] if isinstance(source, str) else [],
            )
            if reason:
                metadata["reason"] = reason
                now = _utcnow()
                updated = conn.execute(
                    """
                    UPDATE bridge_deposits
                    SET status = 'deposit_rejected', metadata_json = ?
                    WHERE deposit_id = ?
                      AND status IN ('deposit_observed', 'deposit_confirmed')
                    """,
                    (json.dumps(metadata), deposit_id),
                )
                if updated.rowcount != 1:
                    raise _BridgeUnchanged()
                current = conn.execute(
                    "SELECT * FROM bridge_deposits WHERE deposit_id = ?",
                    (deposit_id,),
                ).fetchone()
                return self._public_bridge_row(current)
            account_id = self._open_bridge_account(conn, str(row["subject_id"]), str(row["asset_code"]))
            now = _utcnow()
            updated = conn.execute(
                """
                UPDATE bridge_deposits
                SET status = 'deposit_credited', credited_at = ?, account_id = ?
                WHERE deposit_id = ?
                  AND status IN ('deposit_observed', 'deposit_confirmed')
                """,
                (now, account_id, deposit_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            amount_dec = Decimal(str(row["amount"]))
            locked = self._commerce_account_for_update(conn, account_id)
            self._set_commerce_balance(
                conn,
                account_id,
                Decimal(str(locked["balance"])) + amount_dec,
                now,
            )
            self._insert_commerce_ledger(
                conn,
                account_id=account_id,
                entry_type="credit",
                amount=amount_dec,
                related_record_ref=deposit_id,
                occurred_at=now,
            )
            self._insert_bridge_event(
                conn,
                subject_id=str(row["subject_id"]),
                event_kind="bridge.deposit_credited",
                record_id=deposit_id,
                payload={
                    "status": "deposit_credited",
                    "asset_code": str(row["asset_code"]),
                    "amount": _decimal_str(amount_dec),
                    "external_chain_ref": str(row["external_chain_ref"]),
                    "external_tx_ref": str(row["external_tx_ref"]),
                    "account_id": account_id,
                },
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_deposits WHERE deposit_id = ?",
                (deposit_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._runtime_immediate(apply)
        except sqlite3.IntegrityError:
            result = None
        if result is None:
            return self._public_bridge_row(self._require_bridge_deposit(deposit_id))
        return result

    def request_bridge_withdrawal(
        self,
        *,
        participant_id: str,
        auth_proof: str,
        amount: str,
        destination_ref: str,
        client_request_id: str,
    ) -> str:
        self._require_bridge_configured()
        identity_id = self._identity_id_for_auth_proof(auth_proof, participant_id)
        if not isinstance(client_request_id, str) or not client_request_id.strip() or len(client_request_id) > 200:
            raise CommerceAccountError("invalid_client_request_id")
        if not isinstance(destination_ref, str) or _SOLANA_ADDRESS_RE.fullmatch(destination_ref) is None:
            raise CommerceAccountError("invalid_destination")
        asset = str(self.config.bridge_asset_code).strip()
        amount_dec = self._checked_commerce_amount(amount, asset)

        def apply(conn: sqlite3.Connection) -> str:
            existing = conn.execute(
                """
                SELECT withdrawal_id
                FROM bridge_withdrawals
                WHERE subject_id = ? AND client_request_id = ?
                """,
                (identity_id, client_request_id),
            ).fetchone()
            if existing:
                return str(existing["withdrawal_id"])
            reason = self._sanction_reason(
                identity_id,
                outbound=True,
                destination=destination_ref,
                addresses=[destination_ref],
            )
            if reason:
                raise CommerceAccountError(reason)
            account = conn.execute(
                """
                SELECT account_id
                FROM commerce_accounts
                WHERE owner_identity_id = ? AND asset_code = ? AND status = 'active'
                """,
                (identity_id, asset),
            ).fetchone()
            if account is None:
                raise CommerceAccountError("unknown_account")
            locked = self._commerce_account_for_update(conn, str(account["account_id"]))
            if str(locked["asset_code"]) in _BRIDGE_FORBIDDEN_ASSETS:
                raise CommerceAccountError("play_credit_not_bridged")
            balance = Decimal(str(locked["balance"]))
            if balance < amount_dec:
                raise CommerceAccountError("insufficient_balance")
            withdrawal_id = _uuid()
            now = _utcnow()
            self._set_commerce_balance(conn, str(locked["account_id"]), balance - amount_dec, now)
            conn.execute(
                """
                INSERT INTO bridge_withdrawals (
                    withdrawal_id, subject_id, account_id, custodian_subject_id,
                    custodian_subject_type, external_chain_ref, external_tx_ref,
                    destination_ref, asset_code, amount, status, client_request_id,
                    signed_tx, recent_blockhash, requested_at, completed_at, metadata_json
                ) VALUES (
                    ?, ?, ?, ?, 'custodian', 'solana', NULL,
                    ?, ?, ?, 'withdrawal_approved', ?,
                    NULL, NULL, ?, NULL, '{}'
                )
                """,
                (
                    withdrawal_id,
                    identity_id,
                    locked["account_id"],
                    str(self.config.bridge_custodian_subject_id).strip(),
                    destination_ref,
                    asset,
                    _decimal_str(amount_dec),
                    client_request_id,
                    now,
                ),
            )
            self._insert_commerce_ledger(
                conn,
                account_id=str(locked["account_id"]),
                entry_type="hold_opened",
                amount=amount_dec,
                related_record_ref=withdrawal_id,
                occurred_at=now,
            )
            self._insert_bridge_event(
                conn,
                subject_id=identity_id,
                event_kind="bridge.withdrawal_requested",
                record_id=withdrawal_id,
                payload={
                    "status": "withdrawal_approved",
                    "asset_code": asset,
                    "amount": _decimal_str(amount_dec),
                    "destination_ref": destination_ref,
                    "external_chain_ref": "solana",
                },
                created_at=now,
            )
            return withdrawal_id

        try:
            return self._commerce_write(
                auth_proof=auth_proof,
                participant_id=participant_id,
                identity_id=identity_id,
                action_id="commerce_bridge_withdrawal",
                apply=apply,
            )
        except sqlite3.IntegrityError:
            with self._connect(self.paths.runtime_db) as conn:
                row = conn.execute(
                    """
                    SELECT withdrawal_id
                    FROM bridge_withdrawals
                    WHERE subject_id = ? AND client_request_id = ?
                    """,
                    (identity_id, client_request_id),
                ).fetchone()
            if row is None:
                raise
            return str(row["withdrawal_id"])

    def cancel_bridge_withdrawal(
        self,
        *,
        withdrawal_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        identity_id = self._identity_id_for_auth_proof(auth_proof, participant_id)

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_withdrawals WHERE withdrawal_id = ?",
                (withdrawal_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_withdrawal")
            if str(row["subject_id"]) != identity_id:
                raise CommerceAccountError("account_owner_mismatch")
            if str(row["status"]) == "withdrawal_sent":
                raise CommerceAccountError("withdrawal_not_cancellable")
            if str(row["status"]) != "withdrawal_approved":
                raise _BridgeUnchanged()
            now = _utcnow()
            metadata = json.loads(row["metadata_json"] or "{}")
            metadata["reason"] = "owner_cancelled"
            updated = conn.execute(
                """
                UPDATE bridge_withdrawals
                SET status = 'withdrawal_failed', completed_at = ?, metadata_json = ?
                WHERE withdrawal_id = ? AND status = 'withdrawal_approved'
                """,
                (now, json.dumps(metadata), withdrawal_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            amount_dec = Decimal(str(row["amount"]))
            account = self._commerce_account_for_update(conn, str(row["account_id"]))
            self._set_commerce_balance(
                conn,
                str(row["account_id"]),
                Decimal(str(account["balance"])) + amount_dec,
                now,
            )
            self._insert_commerce_ledger(
                conn,
                account_id=str(row["account_id"]),
                entry_type="hold_released",
                amount=amount_dec,
                related_record_ref=withdrawal_id,
                occurred_at=now,
            )
            self._insert_bridge_event(
                conn,
                subject_id=str(row["subject_id"]),
                event_kind="bridge.withdrawal_failed",
                record_id=withdrawal_id,
                payload={
                    "status": "withdrawal_failed",
                    "asset_code": str(row["asset_code"]),
                    "amount": _decimal_str(amount_dec),
                    "destination_ref": str(row["destination_ref"]),
                    "reason": "owner_cancelled",
                },
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_withdrawals WHERE withdrawal_id = ?",
                (withdrawal_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._commerce_write(
                auth_proof=auth_proof,
                participant_id=participant_id,
                identity_id=identity_id,
                action_id="commerce_bridge_withdrawal_cancel",
                apply=apply,
            )
        except _BridgeUnchanged:
            result = None
        except sqlite3.IntegrityError:
            result = None
        if result is None:
            current = self._require_bridge_withdrawal(withdrawal_id)
            if str(current["status"]) == "withdrawal_sent":
                raise CommerceAccountError("withdrawal_not_cancellable")
            return self._public_bridge_row(current)
        return result

    def store_bridge_withdrawal_signature(
        self,
        *,
        withdrawal_id: str,
        external_tx_ref: str,
        signed_tx: str,
        recent_blockhash: str,
        custody_base_units: int,
    ) -> dict[str, Any]:
        """Store one signature only if this row is still unsigned. Does not broadcast."""
        if isinstance(custody_base_units, bool) or not isinstance(custody_base_units, int) or custody_base_units < 0:
            raise SprawlNodeError("invalid_custody_balance")
        for value in (external_tx_ref, signed_tx, recent_blockhash):
            if not isinstance(value, str) or not value.strip():
                raise SprawlNodeError("invalid_bridge_signature")

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_withdrawals WHERE withdrawal_id = ?",
                (withdrawal_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_withdrawal")
            if row["status"] != "withdrawal_approved" or row["external_tx_ref"]:
                raise _BridgeUnchanged()
            reason = self._sanction_reason(
                str(row["subject_id"]),
                outbound=True,
                destination=str(row["destination_ref"]),
                addresses=[str(row["destination_ref"])],
            )
            if reason:
                return self._release_approved_withdrawal(conn, row, reason)
            asset = str(row["asset_code"])
            this_amount = self._bridge_base_units(Decimal(str(row["amount"])))
            in_flight = self._sum_withdrawal_base_units(
                conn,
                status="withdrawal_sent",
                asset_code=asset,
                exclude_withdrawal_id=withdrawal_id,
            )
            completed = self._sum_withdrawal_base_units(
                conn,
                status="withdrawal_completed",
                asset_code=asset,
            )
            credited = self._sum_credited_deposit_base_units(conn, asset)
            if this_amount > custody_base_units - in_flight or completed + in_flight + this_amount > credited:
                raise _BridgeInsolvent()
            updated = conn.execute(
                """
                UPDATE bridge_withdrawals
                SET status = 'withdrawal_sent',
                    external_tx_ref = ?,
                    signed_tx = ?,
                    recent_blockhash = ?
                WHERE withdrawal_id = ?
                  AND status = 'withdrawal_approved'
                  AND external_tx_ref IS NULL
                """,
                (external_tx_ref, signed_tx, recent_blockhash, withdrawal_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            current = conn.execute(
                "SELECT * FROM bridge_withdrawals WHERE withdrawal_id = ?",
                (withdrawal_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._runtime_immediate(apply)
        except _BridgeInsolvent:
            _LOGGER.warning("bridge_insolvent")
            result = None
        except sqlite3.IntegrityError:
            result = None
        if result is None:
            return self._public_bridge_row(self._require_bridge_withdrawal(withdrawal_id))
        return result

    def _settle_bridge_withdrawal(self, withdrawal_id: str, *, status: str, entry_type: str) -> dict[str, Any]:
        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            now = _utcnow()
            updated = conn.execute(
                """
                UPDATE bridge_withdrawals
                SET status = ?, completed_at = ?
                WHERE withdrawal_id = ? AND status = 'withdrawal_sent'
                """,
                (status, now, withdrawal_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            row = conn.execute(
                "SELECT * FROM bridge_withdrawals WHERE withdrawal_id = ?",
                (withdrawal_id,),
            ).fetchone()
            amount_dec = Decimal(str(row["amount"]))
            if entry_type == "hold_released":
                account = self._commerce_account_for_update(conn, str(row["account_id"]))
                self._set_commerce_balance(
                    conn,
                    str(row["account_id"]),
                    Decimal(str(account["balance"])) + amount_dec,
                    now,
                )
            self._insert_commerce_ledger(
                conn,
                account_id=str(row["account_id"]),
                entry_type=entry_type,
                amount=amount_dec,
                related_record_ref=withdrawal_id,
                occurred_at=now,
            )
            event_kind = (
                "bridge.withdrawal_completed"
                if status == "withdrawal_completed"
                else "bridge.withdrawal_failed"
            )
            payload = {
                "status": status,
                "asset_code": str(row["asset_code"]),
                "amount": _decimal_str(amount_dec),
                "destination_ref": str(row["destination_ref"]),
                "external_chain_ref": str(row["external_chain_ref"]),
            }
            if row["external_tx_ref"]:
                payload["external_tx_ref"] = str(row["external_tx_ref"])
            reason = json.loads(row["metadata_json"] or "{}").get("reason")
            if reason:
                payload["reason"] = str(reason)
            self._insert_bridge_event(
                conn,
                subject_id=str(row["subject_id"]),
                event_kind=event_kind,
                record_id=withdrawal_id,
                payload=payload,
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_withdrawals WHERE withdrawal_id = ?",
                (withdrawal_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._runtime_immediate(apply)
        except sqlite3.IntegrityError:
            result = None
        if result is None:
            return self._public_bridge_row(self._require_bridge_withdrawal(withdrawal_id))
        return result

    def complete_bridge_withdrawal(self, withdrawal_id: str) -> dict[str, Any]:
        return self._settle_bridge_withdrawal(
            withdrawal_id,
            status="withdrawal_completed",
            entry_type="hold_consumed",
        )

    def fail_bridge_withdrawal(self, withdrawal_id: str) -> dict[str, Any]:
        return self._settle_bridge_withdrawal(
            withdrawal_id,
            status="withdrawal_failed",
            entry_type="hold_released",
        )

    def page_bridge_deposits(
        self,
        viewer_identity_id: str,
        *,
        limit: Any = None,
        after_created_at: Any = None,
        after_deposit_id: Any = None,
    ) -> dict[str, Any]:
        bounded = self._bound_commerce_page_limit(limit)
        cursor = self._commerce_keyset(after_created_at, after_deposit_id)
        params: list[Any] = [viewer_identity_id]
        where = "WHERE subject_id = ?"
        if cursor is not None:
            where += " AND (observed_at > ? OR (observed_at = ? AND deposit_id > ?))"
            params.extend([cursor[0], cursor[0], cursor[1]])
        params.append(bounded + 1)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                f"""
                SELECT deposit_id, subject_id, custodian_subject_id, custodian_subject_type,
                       external_chain_ref, external_tx_ref, asset_code, amount, status,
                       observed_at, observed_at AS created_at, confirmed_at, credited_at,
                       account_id, metadata_json
                FROM bridge_deposits
                {where}
                ORDER BY observed_at ASC, deposit_id ASC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        return self._commerce_page_result(list(rows), bounded, cursor, "deposit_id")

    def page_bridge_withdrawals(
        self,
        viewer_identity_id: str,
        *,
        limit: Any = None,
        after_created_at: Any = None,
        after_withdrawal_id: Any = None,
    ) -> dict[str, Any]:
        bounded = self._bound_commerce_page_limit(limit)
        cursor = self._commerce_keyset(after_created_at, after_withdrawal_id)
        params: list[Any] = [viewer_identity_id]
        where = "WHERE subject_id = ?"
        if cursor is not None:
            where += " AND (requested_at > ? OR (requested_at = ? AND withdrawal_id > ?))"
            params.extend([cursor[0], cursor[0], cursor[1]])
        params.append(bounded + 1)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                f"""
                SELECT withdrawal_id, subject_id, account_id, custodian_subject_id,
                       custodian_subject_type, external_chain_ref, external_tx_ref,
                       destination_ref, asset_code, amount, status, client_request_id,
                       recent_blockhash, requested_at, requested_at AS created_at,
                       completed_at, metadata_json
                FROM bridge_withdrawals
                {where}
                ORDER BY requested_at ASC, withdrawal_id ASC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        return self._commerce_page_result(list(rows), bounded, cursor, "withdrawal_id")

    def page_bridge_events(
        self,
        viewer_identity_id: str,
        *,
        limit: Any = None,
        after_created_at: Any = None,
        after_event_id: Any = None,
    ) -> dict[str, Any]:
        bounded = self._bound_commerce_page_limit(limit)
        cursor = self._commerce_keyset(after_created_at, after_event_id)
        params: list[Any] = [viewer_identity_id]
        where = "WHERE subject_id = ?"
        if cursor is not None:
            where += " AND (created_at > ? OR (created_at = ? AND event_id > ?))"
            params.extend([cursor[0], cursor[0], cursor[1]])
        params.append(bounded + 1)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                f"""
                SELECT event_id, subject_id, event_kind, record_id, payload_json, created_at
                FROM bridge_events
                {where}
                ORDER BY created_at ASC, event_id ASC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        has_more = len(rows) > bounded
        if has_more:
            rows = rows[:bounded]
        items: list[dict[str, Any]] = []
        for row in rows:
            payload = json.loads(row["payload_json"] or "{}")
            if isinstance(payload, dict):
                payload.pop("signed_tx", None)
            items.append(
                {
                    "event_id": row["event_id"],
                    "event_kind": row["event_kind"],
                    "record_id": row["record_id"],
                    "payload": payload,
                    "created_at": row["created_at"],
                }
            )
        if items:
            next_cursor = {"created_at": items[-1]["created_at"], "event_id": items[-1]["event_id"]}
        elif cursor is not None:
            next_cursor = {"created_at": cursor[0], "event_id": cursor[1]}
        else:
            next_cursor = None
        return {"items": items, "next_cursor": next_cursor, "has_more": has_more}

    def _active_item_wrap(self, conn: sqlite3.Connection, item_id: str) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT wrap_id, status
            FROM bridge_wraps
            WHERE item_id = ? AND released_at IS NULL
            """,
            (item_id,),
        ).fetchone()

    def _refuse_wrapped_item_transfer(
        self,
        conn: sqlite3.Connection,
        *,
        asset_class: str,
        asset_id: str,
        owner_identity_id: str,
    ) -> None:
        if asset_class != _ITEM_ASSET_CLASS:
            return
        ownership = conn.execute(
            """
            SELECT owner_subject_id, owner_subject_type
            FROM asset_ownership_records
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND ended_at IS NULL
            """,
            (_ITEM_ASSET_CLASS, asset_id),
        ).fetchone()
        if ownership is None:
            return
        if (
            ownership["owner_subject_type"] != "canonical_identity"
            or ownership["owner_subject_id"] != owner_identity_id
        ):
            raise AuthProofError("asset_owner_mismatch")
        if self._active_item_wrap(conn, asset_id) is not None:
            raise AssetAuthorityError("item_wrapped_external")

    def _optional_bridge_ref(self, value: Any, detail: str) -> str | None:
        if value is None or value == "":
            return None
        if not isinstance(value, str) or _BRIDGE_REF_RE.fullmatch(value) is None:
            raise CommerceAccountError(detail)
        return value

    def _require_bridge_client_request(self, client_request_id: str) -> str:
        if not isinstance(client_request_id, str) or _BRIDGE_REF_RE.fullmatch(client_request_id) is None:
            raise CommerceAccountError("invalid_client_request_id")
        return client_request_id

    def _require_wrap_class(self, wrap_class: str) -> str:
        if not isinstance(wrap_class, str) or _WRAP_CLASS_RE.fullmatch(wrap_class) is None:
            raise CommerceAccountError("invalid_wrap_class")
        return wrap_class

    def _require_item_possession(
        self,
        conn: sqlite3.Connection,
        item_id: str,
        identity_id: str,
    ) -> sqlite3.Row:
        if not isinstance(item_id, str) or _BRIDGE_REF_RE.fullmatch(item_id) is None:
            raise CommerceAccountError("invalid_item")
        ownership = conn.execute(
            """
            SELECT owner_subject_id, owner_subject_type
            FROM asset_ownership_records
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND ended_at IS NULL
            """,
            (_ITEM_ASSET_CLASS, item_id),
        ).fetchone()
        if ownership is None:
            raise CommerceAccountError("unknown_item")
        if (
            ownership["owner_subject_type"] != "canonical_identity"
            or ownership["owner_subject_id"] != identity_id
        ):
            raise CommerceAccountError("item_owner_mismatch")
        possession = conn.execute(
            """
            SELECT possessor_subject_id, possessor_subject_type, location_type, location_ref, status
            FROM asset_possession_records
            WHERE asset_class = ? AND asset_id = ? AND effective_until IS NULL
            """,
            (_ITEM_ASSET_CLASS, item_id),
        ).fetchone()
        if possession is None:
            raise CommerceAccountError("unknown_item")
        return possession

    def _bridge_custodian_id(self) -> str:
        custodian = str(self.config.bridge_custodian_subject_id or "").strip()
        if not custodian:
            raise SprawlNodeError("bridge_not_configured")
        return custodian

    def _open_item_custody(
        self,
        conn: sqlite3.Connection,
        *,
        item_id: str,
        wrap_id: str,
        owner_id: str,
        custodian: str,
        now: str,
    ) -> str:
        active = conn.execute(
            """
            SELECT custody_id
            FROM asset_custody_records
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND released_at IS NULL
            """,
            (_ITEM_ASSET_CLASS, item_id),
        ).fetchone()
        if active is not None:
            raise CommerceAccountError("item_custody_active")
        custody_id = _uuid()
        conn.execute(
            """
            INSERT INTO asset_custody_records (
                custody_id, asset_class, asset_id, custodian_subject_id, custodian_subject_type,
                beneficiary_subject_id, beneficiary_subject_type, release_condition_type,
                release_condition_ref, status, accepted_at, expires_at, released_at,
                release_reason, dispute_ref, metadata_json
            ) VALUES (?, ?, ?, ?, 'custodian', ?, 'canonical_identity', 'bridge_unwrap', ?, 'active', ?, NULL, NULL, '', '', '{}')
            """,
            (custody_id, _ITEM_ASSET_CLASS, item_id, custodian, owner_id, wrap_id, now),
        )
        self._record_asset_role_event(
            conn,
            asset_class=_ITEM_ASSET_CLASS,
            asset_id=item_id,
            event_kind="custody_accepted",
            role_kind="custody",
            record_id=custody_id,
            actor_subject_id=owner_id,
            actor_subject_type="canonical_identity",
            payload={
                "custodian_subject_id": custodian,
                "release_condition_type": "bridge_unwrap",
                "release_condition_ref": wrap_id,
            },
        )
        return custody_id

    def _hold_wrapped_item(
        self,
        conn: sqlite3.Connection,
        *,
        item_id: str,
        wrap_id: str,
        identity_id: str,
        custodian: str,
    ) -> None:
        self._record_asset_role_event(
            conn,
            asset_class=_ITEM_ASSET_CLASS,
            asset_id=item_id,
            event_kind="item_status_changed",
            role_kind="asset",
            record_id=wrap_id,
            actor_subject_id=identity_id,
            actor_subject_type="canonical_identity",
            payload={"status": "wrapped_external", "wrap_id": wrap_id},
        )
        self._replace_asset_possession(
            conn,
            asset_class=_ITEM_ASSET_CLASS,
            asset_id=item_id,
            possessor_subject_id=custodian,
            possessor_subject_type="custodian",
            location_type="bridge_custody",
            location_ref=wrap_id,
            status="present",
            metadata={"wrap_id": wrap_id},
            actor_subject_id=identity_id,
            actor_subject_type="canonical_identity",
            event_kind="possession_changed",
            bridge_transition=True,
        )

    def _restore_wrapped_item(
        self,
        conn: sqlite3.Connection,
        row: sqlite3.Row,
        *,
        actor_id: str,
        reason: str,
    ) -> None:
        metadata = json.loads(row["metadata_json"] or "{}")
        required = (
            "prior_possessor_subject_id",
            "prior_possessor_subject_type",
            "prior_location_type",
            "prior_location_ref",
            "prior_status",
        )
        if any(not isinstance(metadata.get(key), str) or not str(metadata.get(key)) for key in required):
            raise CommerceAccountError("bridge_possession_unrecorded")
        now = _utcnow()
        updated = conn.execute(
            """
            UPDATE asset_custody_records
            SET status = 'released', released_at = ?, release_reason = ?
            WHERE custody_id = ? AND status = 'active' AND released_at IS NULL
            """,
            (now, reason, row["custody_id"]),
        )
        if updated.rowcount != 1:
            raise CommerceAccountError("bridge_custody_not_releasable")
        item_id = str(row["item_id"])
        self._record_asset_role_event(
            conn,
            asset_class=_ITEM_ASSET_CLASS,
            asset_id=item_id,
            event_kind="custody_released",
            role_kind="custody",
            record_id=str(row["custody_id"]),
            actor_subject_id=actor_id,
            actor_subject_type="canonical_identity",
            payload={"release_reason": reason},
        )
        self._record_asset_role_event(
            conn,
            asset_class=_ITEM_ASSET_CLASS,
            asset_id=item_id,
            event_kind="item_status_changed",
            role_kind="asset",
            record_id=str(row["wrap_id"]),
            actor_subject_id=actor_id,
            actor_subject_type="canonical_identity",
            payload={"status": "active", "wrap_id": str(row["wrap_id"]), "reason": reason},
        )
        self._replace_asset_possession(
            conn,
            asset_class=_ITEM_ASSET_CLASS,
            asset_id=item_id,
            possessor_subject_id=str(metadata["prior_possessor_subject_id"]),
            possessor_subject_type=str(metadata["prior_possessor_subject_type"]),
            location_type=str(metadata["prior_location_type"]),
            location_ref=str(metadata["prior_location_ref"]),
            status=str(metadata["prior_status"]),
            metadata={"wrap_id": str(row["wrap_id"]), "reason": reason},
            actor_subject_id=actor_id,
            actor_subject_type="canonical_identity",
            event_kind="possession_changed",
            bridge_transition=True,
        )

    def _require_bridge_wrap(self, wrap_id: str) -> sqlite3.Row:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
        if row is None:
            raise CommerceAccountError("unknown_wrap")
        return row

    def _require_bridge_unwrap(self, unwrap_id: str) -> sqlite3.Row:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
                (unwrap_id,),
            ).fetchone()
        if row is None:
            raise CommerceAccountError("unknown_unwrap")
        return row

    def request_bridge_wrap(
        self,
        *,
        participant_id: str,
        auth_proof: str,
        item_id: str,
        wrap_class: str,
        client_request_id: str,
        sale_id: str | None = None,
        escrow_id: str | None = None,
    ) -> str:
        """Open bridge custody for one item. Does not call Solana."""
        self._require_bridge_configured()
        identity_id = self._identity_id_for_auth_proof(auth_proof, participant_id)
        if not isinstance(item_id, str) or _BRIDGE_REF_RE.fullmatch(item_id) is None:
            raise CommerceAccountError("invalid_item")
        wrap_class = self._require_wrap_class(wrap_class)
        client_request_id = self._require_bridge_client_request(client_request_id)
        sale_ref = self._optional_bridge_ref(sale_id, "invalid_sale")
        escrow_ref = self._optional_bridge_ref(escrow_id, "invalid_escrow")
        custodian = self._bridge_custodian_id()

        def apply(conn: sqlite3.Connection) -> str:
            existing = conn.execute(
                """
                SELECT wrap_id
                FROM bridge_wraps
                WHERE owner_subject_id = ? AND client_request_id = ?
                """,
                (identity_id, client_request_id),
            ).fetchone()
            if existing:
                return str(existing["wrap_id"])
            reason = self._sanction_reason(
                identity_id,
                outbound=True,
                destination="",
                addresses=[],
            )
            if reason:
                raise CommerceAccountError(reason)
            possession = self._require_item_possession(conn, item_id, identity_id)
            active = conn.execute(
                """
                SELECT wrap_id
                FROM bridge_wraps
                WHERE item_id = ? AND wrap_class = ? AND released_at IS NULL
                """,
                (item_id, wrap_class),
            ).fetchone()
            if active is not None:
                raise CommerceAccountError("item_wrap_active")
            wrap_id = _uuid()
            now = _utcnow()
            custody_id = self._open_item_custody(
                conn,
                item_id=item_id,
                wrap_id=wrap_id,
                owner_id=identity_id,
                custodian=custodian,
                now=now,
            )
            metadata = {
                "prior_possessor_subject_id": str(possession["possessor_subject_id"]),
                "prior_possessor_subject_type": str(possession["possessor_subject_type"]),
                "prior_location_type": str(possession["location_type"]),
                "prior_location_ref": str(possession["location_ref"]),
                "prior_status": str(possession["status"]),
            }
            conn.execute(
                """
                INSERT INTO bridge_wraps (
                    wrap_id, item_id, owner_subject_id, bridge_subject_id, wrap_class,
                    sale_id, escrow_id, external_chain_ref, external_asset_ref, status,
                    client_request_id, custody_id, requested_at, completed_at, released_at,
                    metadata_json
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, 'solana', NULL, 'wrap_custody_opened',
                    ?, ?, ?, NULL, NULL, ?
                )
                """,
                (
                    wrap_id,
                    item_id,
                    identity_id,
                    custodian,
                    wrap_class,
                    sale_ref,
                    escrow_ref,
                    client_request_id,
                    custody_id,
                    now,
                    json.dumps(metadata),
                ),
            )
            self._hold_wrapped_item(
                conn,
                item_id=item_id,
                wrap_id=wrap_id,
                identity_id=identity_id,
                custodian=custodian,
            )
            self._insert_bridge_event(
                conn,
                subject_id=identity_id,
                event_kind="bridge.wrap_requested",
                record_id=wrap_id,
                payload={
                    "status": "wrap_custody_opened",
                    "item_id": item_id,
                    "wrap_class": wrap_class,
                    "external_chain_ref": "solana",
                    "custody_id": custody_id,
                },
                created_at=now,
            )
            return wrap_id

        try:
            return self._commerce_write(
                auth_proof=auth_proof,
                participant_id=participant_id,
                identity_id=identity_id,
                action_id="commerce_bridge_wrap",
                apply=apply,
            )
        except sqlite3.IntegrityError:
            with self._connect(self.paths.runtime_db) as conn:
                row = conn.execute(
                    """
                    SELECT wrap_id
                    FROM bridge_wraps
                    WHERE owner_subject_id = ? AND client_request_id = ?
                    """,
                    (identity_id, client_request_id),
                ).fetchone()
            if row is None:
                raise CommerceAccountError("item_wrap_active")
            return str(row["wrap_id"])

    def cancel_bridge_wrap(
        self,
        *,
        wrap_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """Fail a wrap before an external representation exists. The item stays."""
        identity_id = self._identity_id_for_auth_proof(auth_proof, participant_id)

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_wrap")
            if str(row["owner_subject_id"]) != identity_id:
                raise CommerceAccountError("item_owner_mismatch")
            status = str(row["status"])
            if status in {"wrap_completed", "wrap_pending_chain"}:
                raise CommerceAccountError("wrap_not_cancellable")
            if status != "wrap_custody_opened":
                raise _BridgeUnchanged()
            now = _utcnow()
            updated = conn.execute(
                """
                UPDATE bridge_wraps
                SET status = 'wrap_failed', completed_at = ?, released_at = ?
                WHERE wrap_id = ? AND status = 'wrap_custody_opened' AND released_at IS NULL
                """,
                (now, now, wrap_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            self._restore_wrapped_item(conn, row, actor_id=identity_id, reason="owner_cancelled")
            self._insert_bridge_event(
                conn,
                subject_id=identity_id,
                event_kind="bridge.wrap_failed",
                record_id=wrap_id,
                payload={
                    "status": "wrap_failed",
                    "item_id": str(row["item_id"]),
                    "wrap_class": str(row["wrap_class"]),
                    "reason": "owner_cancelled",
                },
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._commerce_write(
                auth_proof=auth_proof,
                participant_id=participant_id,
                identity_id=identity_id,
                action_id="commerce_bridge_wrap_cancel",
                apply=apply,
            )
        except _BridgeUnchanged:
            result = None
        if result is None:
            current = self._require_bridge_wrap(wrap_id)
            if str(current["owner_subject_id"]) != identity_id:
                raise CommerceAccountError("item_owner_mismatch")
            if str(current["status"]) in {"wrap_completed", "wrap_pending_chain"}:
                raise CommerceAccountError("wrap_not_cancellable")
            return self._public_bridge_row(current)
        return result

    def complete_bridge_wrap(self, wrap_id: str, *, external_asset_ref: str) -> dict[str, Any]:
        """Record the external representation. Does not call Solana."""
        if not isinstance(external_asset_ref, str) or _BRIDGE_REF_RE.fullmatch(external_asset_ref) is None:
            raise CommerceAccountError("invalid_external_asset")

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_wrap")
            if str(row["status"]) != "wrap_custody_opened" or row["released_at"] is not None:
                raise _BridgeUnchanged()
            reason = self._sanction_reason(
                str(row["owner_subject_id"]),
                outbound=True,
                destination=external_asset_ref,
                addresses=[external_asset_ref],
            )
            if reason:
                return self._fail_open_wrap(conn, row, reason)
            now = _utcnow()
            updated = conn.execute(
                """
                UPDATE bridge_wraps
                SET status = 'wrap_completed', external_asset_ref = ?, completed_at = ?
                WHERE wrap_id = ? AND status = 'wrap_custody_opened' AND released_at IS NULL
                """,
                (external_asset_ref, now, wrap_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            self._insert_bridge_event(
                conn,
                subject_id=str(row["owner_subject_id"]),
                event_kind="bridge.wrap_completed",
                record_id=wrap_id,
                payload={
                    "status": "wrap_completed",
                    "item_id": str(row["item_id"]),
                    "wrap_class": str(row["wrap_class"]),
                    "external_chain_ref": str(row["external_chain_ref"]),
                    "external_asset_ref": external_asset_ref,
                },
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        result = self._runtime_immediate(apply)
        if result is None:
            return self._public_bridge_row(self._require_bridge_wrap(wrap_id))
        return result

    def request_bridge_unwrap(
        self,
        *,
        participant_id: str,
        auth_proof: str,
        wrap_id: str,
        client_request_id: str,
        sale_id: str | None = None,
        escrow_id: str | None = None,
    ) -> str:
        """Ask to retire the external representation. Custody stays open."""
        self._require_bridge_configured()
        identity_id = self._identity_id_for_auth_proof(auth_proof, participant_id)
        if not isinstance(wrap_id, str) or _BRIDGE_REF_RE.fullmatch(wrap_id) is None:
            raise CommerceAccountError("invalid_wrap")
        client_request_id = self._require_bridge_client_request(client_request_id)
        sale_ref = self._optional_bridge_ref(sale_id, "invalid_sale")
        escrow_ref = self._optional_bridge_ref(escrow_id, "invalid_escrow")

        def apply(conn: sqlite3.Connection) -> str:
            existing = conn.execute(
                """
                SELECT unwrap_id
                FROM bridge_unwraps
                WHERE owner_subject_id = ? AND client_request_id = ?
                """,
                (identity_id, client_request_id),
            ).fetchone()
            if existing:
                return str(existing["unwrap_id"])
            row = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_wrap")
            if str(row["owner_subject_id"]) != identity_id:
                raise CommerceAccountError("item_owner_mismatch")
            if str(row["status"]) != "wrap_completed" or row["released_at"] is not None:
                raise CommerceAccountError("wrap_not_unwrappable")
            if not row["external_asset_ref"]:
                raise CommerceAccountError("wrap_not_unwrappable")
            open_row = conn.execute(
                """
                SELECT unwrap_id
                FROM bridge_unwraps
                WHERE wrap_id = ? AND status IN ('unwrap_requested', 'unwrap_pending_chain')
                """,
                (wrap_id,),
            ).fetchone()
            if open_row is not None:
                raise CommerceAccountError("unwrap_already_open")
            wrap_metadata = json.loads(row["metadata_json"] or "{}")
            token_account = wrap_metadata.get("chain_token_account")
            addresses = [str(row["external_asset_ref"] or "")]
            if isinstance(token_account, str):
                addresses.append(token_account)
            reason = self._sanction_reason(
                identity_id,
                outbound=True,
                destination=identity_id,
                addresses=addresses,
            )
            if reason:
                raise CommerceAccountError(reason)
            unwrap_id = _uuid()
            now = _utcnow()
            conn.execute(
                """
                INSERT INTO bridge_unwraps (
                    unwrap_id, wrap_id, item_id, owner_subject_id, bridge_subject_id, wrap_class,
                    sale_id, escrow_id, external_chain_ref, external_asset_ref, status,
                    client_request_id, requested_at, completed_at, metadata_json
                ) VALUES (
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, 'unwrap_requested',
                    ?, ?, NULL, '{}'
                )
                """,
                (
                    unwrap_id,
                    wrap_id,
                    row["item_id"],
                    identity_id,
                    row["bridge_subject_id"],
                    row["wrap_class"],
                    sale_ref,
                    escrow_ref,
                    row["external_chain_ref"],
                    row["external_asset_ref"],
                    client_request_id,
                    now,
                ),
            )
            self._insert_bridge_event(
                conn,
                subject_id=identity_id,
                event_kind="bridge.unwrap_requested",
                record_id=unwrap_id,
                payload={
                    "status": "unwrap_requested",
                    "wrap_id": wrap_id,
                    "item_id": str(row["item_id"]),
                    "wrap_class": str(row["wrap_class"]),
                    "external_chain_ref": str(row["external_chain_ref"]),
                    "external_asset_ref": str(row["external_asset_ref"]),
                },
                created_at=now,
            )
            return unwrap_id

        try:
            return self._commerce_write(
                auth_proof=auth_proof,
                participant_id=participant_id,
                identity_id=identity_id,
                action_id="commerce_bridge_unwrap",
                apply=apply,
            )
        except sqlite3.IntegrityError:
            with self._connect(self.paths.runtime_db) as conn:
                row = conn.execute(
                    """
                    SELECT unwrap_id
                    FROM bridge_unwraps
                    WHERE owner_subject_id = ? AND client_request_id = ?
                    """,
                    (identity_id, client_request_id),
                ).fetchone()
            if row is None:
                raise CommerceAccountError("unwrap_already_open")
            return str(row["unwrap_id"])

    def cancel_bridge_unwrap(
        self,
        *,
        unwrap_id: str,
        participant_id: str,
        auth_proof: str,
    ) -> dict[str, Any]:
        """Fail an unwrap request. The wrapped item stays in custody."""
        identity_id = self._identity_id_for_auth_proof(auth_proof, participant_id)

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
                (unwrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_unwrap")
            if str(row["owner_subject_id"]) != identity_id:
                raise CommerceAccountError("item_owner_mismatch")
            if str(row["status"]) == "unwrap_pending_chain":
                raise CommerceAccountError("unwrap_not_cancellable")
            if str(row["status"]) != "unwrap_requested":
                raise _BridgeUnchanged()
            now = _utcnow()
            metadata = json.loads(row["metadata_json"] or "{}")
            metadata["reason"] = "owner_cancelled"
            updated = conn.execute(
                """
                UPDATE bridge_unwraps
                SET status = 'unwrap_failed', completed_at = ?, metadata_json = ?
                WHERE unwrap_id = ? AND status = 'unwrap_requested'
                """,
                (now, json.dumps(metadata), unwrap_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            self._insert_bridge_event(
                conn,
                subject_id=identity_id,
                event_kind="bridge.unwrap_failed",
                record_id=unwrap_id,
                payload={
                    "status": "unwrap_failed",
                    "wrap_id": str(row["wrap_id"]),
                    "item_id": str(row["item_id"]),
                    "wrap_class": str(row["wrap_class"]),
                    "reason": "owner_cancelled",
                },
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
                (unwrap_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._commerce_write(
                auth_proof=auth_proof,
                participant_id=participant_id,
                identity_id=identity_id,
                action_id="commerce_bridge_unwrap_cancel",
                apply=apply,
            )
        except _BridgeUnchanged:
            result = None
        if result is None:
            current = self._require_bridge_unwrap(unwrap_id)
            if str(current["owner_subject_id"]) != identity_id:
                raise CommerceAccountError("item_owner_mismatch")
            if str(current["status"]) == "unwrap_pending_chain":
                raise CommerceAccountError("unwrap_not_cancellable")
            return self._public_bridge_row(current)
        return result

    def complete_bridge_unwrap(
        self,
        unwrap_id: str,
        *,
        expected_status: str = "unwrap_requested",
    ) -> dict[str, Any]:
        """Release bridge custody once. Does not call Solana."""
        if expected_status not in {"unwrap_requested", "unwrap_pending_chain"}:
            raise CommerceAccountError("unknown_unwrap")

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
                (unwrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_unwrap")
            if str(row["status"]) != expected_status:
                raise _BridgeUnchanged()
            if expected_status == "unwrap_requested":
                reason = self._sanction_reason(
                    str(row["owner_subject_id"]),
                    outbound=True,
                    destination=str(row["owner_subject_id"]),
                    addresses=[str(row["external_asset_ref"] or "")],
                )
                if reason:
                    return self._fail_open_unwrap(conn, row, reason)
            wrap = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (row["wrap_id"],),
            ).fetchone()
            if wrap is None or str(wrap["status"]) != "wrap_completed" or wrap["released_at"] is not None:
                raise CommerceAccountError("wrap_not_unwrappable")
            now = _utcnow()
            updated = conn.execute(
                """
                UPDATE bridge_unwraps
                SET status = 'unwrap_completed', completed_at = ?
                WHERE unwrap_id = ? AND status = ?
                """,
                (now, unwrap_id, expected_status),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            released = conn.execute(
                """
                UPDATE bridge_wraps
                SET released_at = ?
                WHERE wrap_id = ? AND status = 'wrap_completed' AND released_at IS NULL
                """,
                (now, row["wrap_id"]),
            )
            if released.rowcount != 1:
                raise CommerceAccountError("wrap_not_unwrappable")
            self._restore_wrapped_item(
                conn,
                wrap,
                actor_id=str(row["owner_subject_id"]),
                reason="unwrap_completed",
            )
            self._insert_bridge_event(
                conn,
                subject_id=str(row["owner_subject_id"]),
                event_kind="bridge.unwrap_completed",
                record_id=unwrap_id,
                payload={
                    "status": "unwrap_completed",
                    "wrap_id": str(row["wrap_id"]),
                    "item_id": str(row["item_id"]),
                    "wrap_class": str(row["wrap_class"]),
                    "external_chain_ref": str(row["external_chain_ref"]),
                    "external_asset_ref": str(row["external_asset_ref"]),
                },
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
                (unwrap_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._runtime_immediate(apply)
        except sqlite3.IntegrityError:
            result = None
        if result is None:
            return self._public_bridge_row(self._require_bridge_unwrap(unwrap_id))
        return result

    def page_bridge_wraps(
        self,
        viewer_identity_id: str,
        *,
        limit: Any = None,
        after_created_at: Any = None,
        after_wrap_id: Any = None,
    ) -> dict[str, Any]:
        bounded = self._bound_commerce_page_limit(limit)
        cursor = self._commerce_keyset(after_created_at, after_wrap_id)
        params: list[Any] = [viewer_identity_id]
        where = "WHERE owner_subject_id = ?"
        if cursor is not None:
            where += " AND (requested_at > ? OR (requested_at = ? AND wrap_id > ?))"
            params.extend([cursor[0], cursor[0], cursor[1]])
        params.append(bounded + 1)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                f"""
                SELECT wrap_id, item_id, owner_subject_id, bridge_subject_id, wrap_class,
                       sale_id, escrow_id, external_chain_ref, external_asset_ref, external_tx_ref,
                       status, client_request_id, custody_id, requested_at, requested_at AS created_at,
                       completed_at, released_at, recent_blockhash, metadata_json
                FROM bridge_wraps
                {where}
                ORDER BY requested_at ASC, wrap_id ASC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        return self._commerce_page_result(list(rows), bounded, cursor, "wrap_id")

    def page_bridge_unwraps(
        self,
        viewer_identity_id: str,
        *,
        limit: Any = None,
        after_created_at: Any = None,
        after_unwrap_id: Any = None,
    ) -> dict[str, Any]:
        bounded = self._bound_commerce_page_limit(limit)
        cursor = self._commerce_keyset(after_created_at, after_unwrap_id)
        params: list[Any] = [viewer_identity_id]
        where = "WHERE owner_subject_id = ?"
        if cursor is not None:
            where += " AND (requested_at > ? OR (requested_at = ? AND unwrap_id > ?))"
            params.extend([cursor[0], cursor[0], cursor[1]])
        params.append(bounded + 1)
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                f"""
                SELECT unwrap_id, wrap_id, item_id, owner_subject_id, bridge_subject_id,
                       wrap_class, sale_id, escrow_id, external_chain_ref, external_asset_ref,
                       external_tx_ref, status, client_request_id, requested_at,
                       requested_at AS created_at, completed_at, recent_blockhash, metadata_json
                FROM bridge_unwraps
                {where}
                ORDER BY requested_at ASC, unwrap_id ASC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        return self._commerce_page_result(list(rows), bounded, cursor, "unwrap_id")

    def store_bridge_wrap_mint(
        self,
        *,
        wrap_id: str,
        external_tx_ref: str,
        signed_tx: str,
        recent_blockhash: str,
        mint_address: str,
        token_account: str,
    ) -> dict[str, Any]:
        """Store one mint while custody is open and unsigned. Does not broadcast."""
        for value in (external_tx_ref, signed_tx, recent_blockhash, mint_address, token_account):
            if not isinstance(value, str) or not value.strip():
                raise SprawlNodeError("invalid_bridge_signature")
        if not pubkey_ok(mint_address) or not pubkey_ok(token_account) or mint_address == token_account:
            raise SprawlNodeError("invalid_bridge_signature")

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_wrap")
            if row["status"] != "wrap_custody_opened" or row["external_tx_ref"] or row["released_at"] is not None:
                raise _BridgeUnchanged()
            reason = self._sanction_reason(
                str(row["owner_subject_id"]),
                outbound=True,
                destination=token_account,
                addresses=[mint_address, token_account],
            )
            if reason:
                return self._fail_open_wrap(conn, row, reason)
            metadata = json.loads(row["metadata_json"] or "{}")
            metadata["chain_mint"] = mint_address
            metadata["chain_token_account"] = token_account
            updated = conn.execute(
                """
                UPDATE bridge_wraps
                SET status = 'wrap_pending_chain',
                    external_tx_ref = ?,
                    signed_tx = ?,
                    recent_blockhash = ?,
                    metadata_json = ?
                WHERE wrap_id = ?
                  AND status = 'wrap_custody_opened'
                  AND external_tx_ref IS NULL
                  AND released_at IS NULL
                """,
                (external_tx_ref, signed_tx, recent_blockhash, json.dumps(metadata), wrap_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            current = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._runtime_immediate(apply)
        except sqlite3.IntegrityError:
            result = None
        if result is None:
            return self._public_bridge_row(self._require_bridge_wrap(wrap_id))
        return result

    def complete_pending_bridge_wrap(self, wrap_id: str) -> dict[str, Any]:
        """Record the minted asset after the stored signature is final. Does not broadcast."""

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_wrap")
            if str(row["status"]) != "wrap_pending_chain" or row["released_at"] is not None:
                raise _BridgeUnchanged()
            metadata = json.loads(row["metadata_json"] or "{}")
            mint_address = metadata.get("chain_mint")
            if not isinstance(mint_address, str) or not pubkey_ok(mint_address):
                raise _BridgeUnchanged()
            now = _utcnow()
            updated = conn.execute(
                """
                UPDATE bridge_wraps
                SET status = 'wrap_completed', external_asset_ref = ?, completed_at = ?
                WHERE wrap_id = ?
                  AND status = 'wrap_pending_chain'
                  AND released_at IS NULL
                """,
                (mint_address, now, wrap_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            self._insert_bridge_event(
                conn,
                subject_id=str(row["owner_subject_id"]),
                event_kind="bridge.wrap_completed",
                record_id=wrap_id,
                payload={
                    "status": "wrap_completed",
                    "item_id": str(row["item_id"]),
                    "wrap_class": str(row["wrap_class"]),
                    "external_chain_ref": str(row["external_chain_ref"]),
                    "external_asset_ref": mint_address,
                    "external_tx_ref": str(row["external_tx_ref"]),
                },
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        result = self._runtime_immediate(apply)
        if result is None:
            return self._public_bridge_row(self._require_bridge_wrap(wrap_id))
        return result

    def fail_pending_bridge_wrap(self, wrap_id: str, *, reason: str) -> dict[str, Any]:
        """The mint did not land. Restore the item once. Does not broadcast."""
        if reason not in {"chain_rejected", "chain_expired"}:
            raise SprawlNodeError("invalid_bridge_signature")

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_wrap")
            if str(row["status"]) != "wrap_pending_chain" or row["released_at"] is not None:
                raise _BridgeUnchanged()
            metadata = json.loads(row["metadata_json"] or "{}")
            metadata["reason"] = reason
            now = _utcnow()
            updated = conn.execute(
                """
                UPDATE bridge_wraps
                SET status = 'wrap_failed', completed_at = ?, released_at = ?, metadata_json = ?
                WHERE wrap_id = ? AND status = 'wrap_pending_chain' AND released_at IS NULL
                """,
                (now, now, json.dumps(metadata), wrap_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            self._restore_wrapped_item(conn, row, actor_id=str(row["owner_subject_id"]), reason=reason)
            self._insert_bridge_event(
                conn,
                subject_id=str(row["owner_subject_id"]),
                event_kind="bridge.wrap_failed",
                record_id=wrap_id,
                payload={
                    "status": "wrap_failed",
                    "item_id": str(row["item_id"]),
                    "wrap_class": str(row["wrap_class"]),
                    "external_tx_ref": str(row["external_tx_ref"]),
                    "reason": reason,
                },
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._runtime_immediate(apply)
        except sqlite3.IntegrityError:
            result = None
        if result is None:
            return self._public_bridge_row(self._require_bridge_wrap(wrap_id))
        return result

    def store_bridge_unwrap_burn(
        self,
        *,
        unwrap_id: str,
        external_tx_ref: str,
        signed_tx: str,
        recent_blockhash: str,
    ) -> dict[str, Any]:
        """Store one burn while the unwrap is still unsigned. Does not broadcast."""
        for value in (external_tx_ref, signed_tx, recent_blockhash):
            if not isinstance(value, str) or not value.strip():
                raise SprawlNodeError("invalid_bridge_signature")

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
                (unwrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_unwrap")
            if row["status"] != "unwrap_requested" or row["external_tx_ref"]:
                raise _BridgeUnchanged()
            wrap = conn.execute(
                "SELECT metadata_json, external_asset_ref FROM bridge_wraps WHERE wrap_id = ?",
                (row["wrap_id"],),
            ).fetchone()
            wrap_metadata = json.loads(wrap["metadata_json"] or "{}") if wrap is not None else {}
            token_account = wrap_metadata.get("chain_token_account")
            addresses = [str(row["external_asset_ref"] or "")]
            if isinstance(token_account, str):
                addresses.append(token_account)
            reason = self._sanction_reason(
                str(row["owner_subject_id"]),
                outbound=True,
                destination=str(row["owner_subject_id"]),
                addresses=addresses,
            )
            if reason:
                return self._fail_open_unwrap(conn, row, reason)
            updated = conn.execute(
                """
                UPDATE bridge_unwraps
                SET status = 'unwrap_pending_chain',
                    external_tx_ref = ?,
                    signed_tx = ?,
                    recent_blockhash = ?
                WHERE unwrap_id = ?
                  AND status = 'unwrap_requested'
                  AND external_tx_ref IS NULL
                """,
                (external_tx_ref, signed_tx, recent_blockhash, unwrap_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            current = conn.execute(
                "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
                (unwrap_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._runtime_immediate(apply)
        except sqlite3.IntegrityError:
            result = None
        if result is None:
            return self._public_bridge_row(self._require_bridge_unwrap(unwrap_id))
        return result

    def fail_pending_bridge_unwrap(self, unwrap_id: str, *, reason: str) -> dict[str, Any]:
        """The burn did not land. Custody stays open. Does not broadcast."""
        if reason not in {"chain_rejected", "chain_expired"}:
            raise SprawlNodeError("invalid_bridge_signature")

        def apply(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
                (unwrap_id,),
            ).fetchone()
            if row is None:
                raise CommerceAccountError("unknown_unwrap")
            if str(row["status"]) != "unwrap_pending_chain":
                raise _BridgeUnchanged()
            metadata = json.loads(row["metadata_json"] or "{}")
            metadata["reason"] = reason
            now = _utcnow()
            updated = conn.execute(
                """
                UPDATE bridge_unwraps
                SET status = 'unwrap_failed', completed_at = ?, metadata_json = ?
                WHERE unwrap_id = ? AND status = 'unwrap_pending_chain'
                """,
                (now, json.dumps(metadata), unwrap_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            self._insert_bridge_event(
                conn,
                subject_id=str(row["owner_subject_id"]),
                event_kind="bridge.unwrap_failed",
                record_id=unwrap_id,
                payload={
                    "status": "unwrap_failed",
                    "wrap_id": str(row["wrap_id"]),
                    "item_id": str(row["item_id"]),
                    "wrap_class": str(row["wrap_class"]),
                    "external_tx_ref": str(row["external_tx_ref"]),
                    "reason": reason,
                },
                created_at=now,
            )
            current = conn.execute(
                "SELECT * FROM bridge_unwraps WHERE unwrap_id = ?",
                (unwrap_id,),
            ).fetchone()
            return self._public_bridge_row(current)

        try:
            result = self._runtime_immediate(apply)
        except sqlite3.IntegrityError:
            result = None
        if result is None:
            return self._public_bridge_row(self._require_bridge_unwrap(unwrap_id))
        return result

    def _wrap_mint_landed(self, rpc: Any, signer: Any, wrap_id: str) -> bool:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                "SELECT metadata_json FROM bridge_wraps WHERE wrap_id = ?",
                (wrap_id,),
            ).fetchone()
        if row is None:
            return False
        metadata = json.loads(row["metadata_json"] or "{}")
        mint = metadata.get("chain_mint")
        token_account = metadata.get("chain_token_account")
        if not isinstance(mint, str) or not isinstance(token_account, str):
            return False
        return self._item_token_ready(rpc.token_account(token_account), mint, signer)

    def _unwrap_burn_landed(self, rpc: Any, signer: Any, unwrap_id: str) -> bool:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT unwraps.external_asset_ref, wraps.metadata_json
                FROM bridge_unwraps AS unwraps
                JOIN bridge_wraps AS wraps ON wraps.wrap_id = unwraps.wrap_id
                WHERE unwraps.unwrap_id = ?
                """,
                (unwrap_id,),
            ).fetchone()
        if row is None:
            return False
        metadata = json.loads(row["metadata_json"] or "{}")
        token_account = metadata.get("chain_token_account")
        mint = row["external_asset_ref"]
        if not isinstance(token_account, str) or not isinstance(mint, str):
            return False
        account = rpc.token_account(token_account)
        return (
            isinstance(account, dict)
            and account.get("program_id") == TOKEN_PROGRAM
            and account.get("mint") == mint
            and account.get("authority") == signer.public_key
            and account.get("decimals") == 0
            and account.get("amount") == 0
        )

    def _item_token_ready(self, account: Any, mint: str, signer: Any) -> bool:
        return (
            isinstance(account, dict)
            and account.get("program_id") == TOKEN_PROGRAM
            and account.get("mint") == mint
            and account.get("authority") == signer.public_key
            and account.get("decimals") == 0
            and account.get("amount") == 1
        )

    def _send_open_wraps(self, rpc: Any, signer: Any) -> set[str]:
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT wrap_id
                FROM bridge_wraps
                WHERE status = 'wrap_custody_opened'
                  AND external_tx_ref IS NULL
                  AND released_at IS NULL
                ORDER BY requested_at ASC, wrap_id ASC
                """
            ).fetchall()
        if not rows:
            return set()
        blockhash = rpc.latest_blockhash()
        if not isinstance(blockhash, str):
            raise BridgeRpcError("bridge_rpc_unavailable")
        mint_rent = rpc.rent_exempt(MINT_ACCOUNT_SPACE)
        account_rent = rpc.rent_exempt(TOKEN_ACCOUNT_SPACE)
        if (
            isinstance(mint_rent, bool)
            or not isinstance(mint_rent, int)
            or mint_rent <= 0
            or isinstance(account_rent, bool)
            or not isinstance(account_rent, int)
            or account_rent <= 0
        ):
            raise BridgeRpcError("bridge_rpc_unavailable")
        just_sent: set[str] = set()
        for row in rows:
            try:
                signature, signed_tx, mint_address, token_account = signed_item_mint(
                    signer=signer,
                    blockhash=blockhash,
                    mint_rent=mint_rent,
                    account_rent=account_rent,
                )
            except (ValueError, SprawlNodeError):
                _LOGGER.warning("bridge_wrap_not_signable")
                continue
            stored = self.store_bridge_wrap_mint(
                wrap_id=str(row["wrap_id"]),
                external_tx_ref=signature,
                signed_tx=signed_tx,
                recent_blockhash=blockhash,
                mint_address=mint_address,
                token_account=token_account,
            )
            if stored.get("status") != "wrap_pending_chain" or stored.get("external_tx_ref") != signature:
                continue
            just_sent.add(signature)
            try:
                rpc.send(signed_tx)
            except BridgeSendError:
                _LOGGER.warning("bridge_send_failed")
        return just_sent

    def _settle_chain_rows(
        self,
        rpc: Any,
        *,
        table: str,
        id_column: str,
        pending_status: str,
        just_sent: set[str],
        complete,
        fail,
        landed=None,
    ) -> None:
        if table not in {"bridge_wraps", "bridge_unwraps"} or id_column not in {"wrap_id", "unwrap_id"}:
            raise SprawlNodeError("invalid_bridge_signature")
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                f"""
                SELECT {id_column}, external_tx_ref, signed_tx, recent_blockhash
                FROM {table}
                WHERE status = ?
                ORDER BY requested_at ASC, {id_column} ASC
                """,
                (pending_status,),
            ).fetchall()
        required = str(self.config.bridge_commitment or "")
        for row in rows:
            signature = row["external_tx_ref"]
            if not signature:
                continue
            status = rpc.signature_status(str(signature))
            record_id = str(row[id_column])
            if status is None:
                if str(signature) in just_sent:
                    continue
                blockhash = row["recent_blockhash"]
                valid = rpc.blockhash_valid(str(blockhash)) if blockhash else None
                if valid is False:
                    fail(record_id, reason="chain_expired")
                elif valid is True and row["signed_tx"]:
                    try:
                        rpc.send(str(row["signed_tx"]))
                    except BridgeSendError:
                        _LOGGER.warning("bridge_send_failed")
                continue
            if not isinstance(status, dict):
                raise BridgeRpcError("bridge_rpc_unavailable")
            outcome = self._chain_settlement(status, required)
            if outcome == "wait":
                continue
            if outcome == "fail":
                fail(record_id, reason="chain_rejected")
                continue
            if landed is not None and landed(record_id) is not True:
                _LOGGER.warning("bridge_chain_account_mismatch")
                continue
            complete(record_id)

    def _send_open_unwraps(self, rpc: Any, signer: Any) -> set[str]:
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT unwraps.unwrap_id, unwraps.external_asset_ref, wraps.metadata_json AS wrap_metadata
                FROM bridge_unwraps AS unwraps
                JOIN bridge_wraps AS wraps ON wraps.wrap_id = unwraps.wrap_id
                WHERE unwraps.status = 'unwrap_requested' AND unwraps.external_tx_ref IS NULL
                ORDER BY unwraps.requested_at ASC, unwraps.unwrap_id ASC
                """
            ).fetchall()
        ready: list[tuple[str, str, str]] = []
        for row in rows:
            metadata = json.loads(row["wrap_metadata"] or "{}")
            token_account = metadata.get("chain_token_account")
            mint = row["external_asset_ref"]
            if not isinstance(token_account, str) or not isinstance(mint, str):
                continue
            if not pubkey_ok(token_account) or not pubkey_ok(mint):
                continue
            ready.append((str(row["unwrap_id"]), mint, token_account))
        if not ready:
            return set()
        blockhash = rpc.latest_blockhash()
        if not isinstance(blockhash, str):
            raise BridgeRpcError("bridge_rpc_unavailable")
        just_sent: set[str] = set()
        for unwrap_id, mint, token_account in ready:
            if not self._item_token_ready(rpc.token_account(token_account), mint, signer):
                _LOGGER.warning("bridge_item_token_not_ready")
                continue
            try:
                signature, signed_tx = signed_item_burn(
                    signer=signer,
                    mint=mint,
                    token_account=token_account,
                    blockhash=blockhash,
                )
            except (ValueError, SprawlNodeError):
                _LOGGER.warning("bridge_unwrap_not_signable")
                continue
            stored = self.store_bridge_unwrap_burn(
                unwrap_id=unwrap_id,
                external_tx_ref=signature,
                signed_tx=signed_tx,
                recent_blockhash=blockhash,
            )
            if stored.get("status") != "unwrap_pending_chain" or stored.get("external_tx_ref") != signature:
                continue
            just_sent.add(signature)
            try:
                rpc.send(signed_tx)
            except BridgeSendError:
                _LOGGER.warning("bridge_send_failed")
        return just_sent


    def run_bridge_watcher_once(self, rpc: Any = None) -> dict[str, Any]:
        """Poll once. A signature is broadcast only after its row stores it."""
        preflight = self.bridge_preflight()
        if preflight is not None:
            return {"ok": False, "detail": preflight}
        if rpc is None:
            rpc = SolanaRpc(
                os.environ.get("SPRAWL_SOLANA_RPC_URL", ""),
                commitment=str(self.config.bridge_commitment or ""),
            )
        try:
            signer = load_signer(os.environ.get("SPRAWL_BRIDGE_SIGNER_KEY", ""))
        except ValueError:
            return {"ok": False, "detail": "bridge_not_configured"}
        try:
            self._bridge_watcher_pass(rpc, signer)
        except _BridgeCustodyMismatch:
            _LOGGER.warning("bridge_custody_mismatch")
            return {"ok": False, "detail": "bridge_custody_mismatch"}
        except BridgeRpcError:
            _LOGGER.warning("bridge_watcher_rpc_error")
            return {"ok": False, "detail": "bridge_rpc_unavailable"}
        except Exception:
            _LOGGER.warning("bridge_watcher_failed")
            return {"ok": False, "detail": "bridge_watcher_failed"}
        return {"ok": True}

    def _bridge_watcher_pass(self, rpc: Any, signer: Any) -> None:
        custody = self._bridge_custody_account(rpc, signer)
        checkpoint = self._bridge_checkpoint()
        if checkpoint is None:
            newest = rpc.newest_signature(str(self.config.bridge_deposit_address)) or ""
            self._save_bridge_checkpoint(str(newest), ok=False)
            until = str(newest)
        else:
            until = str(checkpoint["last_signature"] or "")
        advanced = self._scan_bridge_deposits(rpc, until)
        just_sent = self._send_approved_withdrawals(rpc, signer, int(custody["amount"]))
        self._settle_sent_withdrawals(rpc, just_sent)
        wrap_sent = self._send_open_wraps(rpc, signer)
        self._settle_chain_rows(
            rpc,
            table="bridge_wraps",
            id_column="wrap_id",
            pending_status="wrap_pending_chain",
            just_sent=wrap_sent,
            complete=self.complete_pending_bridge_wrap,
            fail=self.fail_pending_bridge_wrap,
            landed=lambda wrap_id: self._wrap_mint_landed(rpc, signer, wrap_id),
        )
        unwrap_sent = self._send_open_unwraps(rpc, signer)
        self._settle_chain_rows(
            rpc,
            table="bridge_unwraps",
            id_column="unwrap_id",
            pending_status="unwrap_pending_chain",
            just_sent=unwrap_sent,
            complete=lambda unwrap_id: self.complete_bridge_unwrap(
                unwrap_id,
                expected_status="unwrap_pending_chain",
            ),
            fail=self.fail_pending_bridge_unwrap,
            landed=lambda unwrap_id: self._unwrap_burn_landed(rpc, signer, unwrap_id),
        )
        self._save_bridge_checkpoint(advanced, ok=True)

    def _bridge_checkpoint(self) -> sqlite3.Row | None:
        with self._connect(self.paths.runtime_db) as conn:
            return conn.execute(
                """
                SELECT last_signature, last_ok_at
                FROM bridge_watcher_checkpoint
                WHERE checkpoint_id = 'solana'
                """
            ).fetchone()

    def _save_bridge_checkpoint(self, last_signature: str, *, ok: bool) -> None:
        now = _utcnow()
        with self._connect(self.paths.runtime_db) as conn:
            current = conn.execute(
                """
                SELECT last_ok_at
                FROM bridge_watcher_checkpoint
                WHERE checkpoint_id = 'solana'
                """
            ).fetchone()
            last_ok = now if ok else (None if current is None else current["last_ok_at"])
            conn.execute(
                """
                INSERT INTO bridge_watcher_checkpoint (
                    checkpoint_id, last_signature, last_ok_at, updated_at
                ) VALUES ('solana', ?, ?, ?)
                ON CONFLICT(checkpoint_id) DO UPDATE SET
                    last_signature = excluded.last_signature,
                    last_ok_at = excluded.last_ok_at,
                    updated_at = excluded.updated_at
                """,
                (last_signature, last_ok, now),
            )

    def _bridge_custody_account(self, rpc: Any, signer: Any) -> dict[str, Any]:
        account = rpc.token_account(str(self.config.bridge_deposit_address))
        if (
            not isinstance(account, dict)
            or account.get("program_id") != TOKEN_PROGRAM
            or account.get("mint") != self.config.bridge_mint
            or account.get("authority") != signer.public_key
            or account.get("decimals") != self.config.bridge_mint_decimals
            or isinstance(account.get("amount"), bool)
            or not isinstance(account.get("amount"), int)
        ):
            raise _BridgeCustodyMismatch()
        return account

    def _scan_bridge_deposits(self, rpc: Any, until: str) -> str:
        """Credit a deposit only after its signature meets the configured commitment.

        A signature that is missing or below that commitment keeps the checkpoint
        here. A failure that has reached the commitment is skipped and does not credit.
        """
        signatures = rpc.signatures_until(str(self.config.bridge_deposit_address), until or None)
        if not isinstance(signatures, list):
            raise BridgeRpcError("bridge_rpc_unavailable")
        advanced = until
        required = str(self.config.bridge_commitment or "")
        for signature in reversed(signatures):
            if not isinstance(signature, str) or not signature:
                raise BridgeRpcError("bridge_rpc_unavailable")
            gate = self._deposit_chain_gate(rpc, signature, required)
            if gate == "wait":
                break
            if gate == "skip":
                advanced = signature
                continue
            tx = rpc.transaction(signature)
            if tx is None:
                break
            if not self._record_watched_deposit(signature, tx):
                break
            advanced = signature
        return advanced

    def _deposit_chain_gate(self, rpc: Any, signature: str, required: str) -> str:
        """'wait' holds the checkpoint. 'skip' moves past a committed failure. 'read' may credit."""
        status = rpc.signature_status(signature)
        if status is None:
            return "wait"
        if not isinstance(status, dict):
            raise BridgeRpcError("bridge_rpc_unavailable")
        confirmation = status.get("confirmationStatus")
        if not commitment_met(None if confirmation is None else str(confirmation), required):
            return "wait"
        if status.get("err"):
            _LOGGER.warning("bridge_deposit_chain_rejected")
            return "skip"
        return "read"

    def _record_watched_deposit(self, signature: str, tx: dict[str, Any]) -> bool:
        classified = classify_deposit(
            tx,
            deposit_address=str(self.config.bridge_deposit_address),
            mint=str(self.config.bridge_mint),
            decimals=int(self.config.bridge_mint_decimals),
        )
        if classified.kind == "hold":
            return False
        if classified.kind == "ignore":
            return True
        if classified.kind == "reject":
            self.observe_bridge_deposit(
                external_tx_ref=signature,
                rejected_reason=classified.reason or "rejected",
            )
            return True
        try:
            deposit_id = self.observe_bridge_deposit(
                external_tx_ref=signature,
                amount=classified.amount,
                subject_id=classified.subject_id,
                source_address=classified.source,
            )
        except IdentityNotFoundError:
            self.observe_bridge_deposit(
                external_tx_ref=signature,
                rejected_reason="unknown_subject",
            )
            return True
        except CommerceAccountError:
            self.observe_bridge_deposit(
                external_tx_ref=signature,
                rejected_reason="invalid_amount",
            )
            return True
        row = self._require_bridge_deposit(deposit_id)
        if str(row["status"]) == "deposit_rejected":
            return True
        if str(row["status"]) == "deposit_observed":
            self.confirm_bridge_deposit(deposit_id)
            row = self._require_bridge_deposit(deposit_id)
        if str(row["status"]) in {"deposit_observed", "deposit_confirmed"}:
            try:
                credited = self.credit_bridge_deposit(deposit_id)
            except IdentityNotFoundError:
                return False
            if credited.get("status") not in {"deposit_credited", "deposit_rejected"}:
                return False
        return True

    def _destination_ready(self, account: Any) -> bool:
        return (
            isinstance(account, dict)
            and account.get("program_id") == TOKEN_PROGRAM
            and account.get("mint") == self.config.bridge_mint
            and account.get("decimals") == self.config.bridge_mint_decimals
        )

    def _send_approved_withdrawals(self, rpc: Any, signer: Any, custody_units: int) -> set[str]:
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT withdrawal_id, destination_ref, amount
                FROM bridge_withdrawals
                WHERE status = 'withdrawal_approved' AND external_tx_ref IS NULL
                ORDER BY requested_at ASC, withdrawal_id ASC
                """
            ).fetchall()
        if not rows:
            return set()
        blockhash = rpc.latest_blockhash()
        if not isinstance(blockhash, str):
            raise BridgeRpcError("bridge_rpc_unavailable")
        just_sent: set[str] = set()
        for row in rows:
            destination = str(row["destination_ref"])
            if destination == str(self.config.bridge_deposit_address):
                continue
            if not self._destination_ready(rpc.token_account(destination)):
                _LOGGER.warning("bridge_destination_not_ready")
                continue
            try:
                units = self._bridge_base_units(Decimal(str(row["amount"])))
                signature, signed_tx = signed_transfer_checked(
                    signer=signer,
                    source=str(self.config.bridge_deposit_address),
                    destination=destination,
                    mint=str(self.config.bridge_mint),
                    amount_units=units,
                    decimals=int(self.config.bridge_mint_decimals),
                    blockhash=blockhash,
                )
            except (ValueError, CommerceAccountError):
                _LOGGER.warning("bridge_withdrawal_not_signable")
                continue
            stored = self.store_bridge_withdrawal_signature(
                withdrawal_id=str(row["withdrawal_id"]),
                external_tx_ref=signature,
                signed_tx=signed_tx,
                recent_blockhash=blockhash,
                custody_base_units=custody_units,
            )
            if stored.get("status") != "withdrawal_sent" or stored.get("external_tx_ref") != signature:
                continue
            just_sent.add(signature)
            try:
                rpc.send(signed_tx)
            except BridgeSendError:
                _LOGGER.warning("bridge_send_failed")
        return just_sent

    def _chain_settlement(self, status: dict[str, Any], required: str) -> str:
        """'wait' below commitment. 'fail' when that commitment carries an error. 'match' when the body may be read."""
        confirmation = status.get("confirmationStatus")
        if not commitment_met(None if confirmation is None else str(confirmation), required):
            return "wait"
        if status.get("err"):
            return "fail"
        return "match"

    def _note_withdrawal_landing_mismatch(self, withdrawal_id: str) -> int:
        """Count one finalized body that does not match. None from the chain does not."""

        def apply(conn: sqlite3.Connection) -> int:
            row = conn.execute(
                "SELECT status, metadata_json FROM bridge_withdrawals WHERE withdrawal_id = ?",
                (withdrawal_id,),
            ).fetchone()
            if row is None or str(row["status"]) != "withdrawal_sent":
                raise _BridgeUnchanged()
            metadata = json.loads(row["metadata_json"] or "{}")
            count = int(metadata.get("landing_mismatch_count") or 0) + 1
            metadata["landing_mismatch_count"] = count
            updated = conn.execute(
                """
                UPDATE bridge_withdrawals
                SET metadata_json = ?
                WHERE withdrawal_id = ? AND status = 'withdrawal_sent'
                """,
                (json.dumps(metadata, sort_keys=True), withdrawal_id),
            )
            if updated.rowcount != 1:
                raise _BridgeUnchanged()
            return count

        result = self._runtime_immediate(apply)
        return 0 if result is None else int(result)

    def _settle_sent_withdrawals(self, rpc: Any, just_sent: set[str]) -> None:
        with self._connect(self.paths.runtime_db) as conn:
            rows = conn.execute(
                """
                SELECT withdrawal_id, destination_ref, amount, external_tx_ref, signed_tx, recent_blockhash
                FROM bridge_withdrawals
                WHERE status = 'withdrawal_sent'
                ORDER BY requested_at ASC, withdrawal_id ASC
                """
            ).fetchall()
        required = str(self.config.bridge_commitment or "")
        for row in rows:
            signature = row["external_tx_ref"]
            if not signature:
                continue
            status = rpc.signature_status(str(signature))
            if status is None:
                if str(signature) in just_sent:
                    continue
                blockhash = row["recent_blockhash"]
                valid = rpc.blockhash_valid(str(blockhash)) if blockhash else None
                if valid is False:
                    self.fail_bridge_withdrawal(str(row["withdrawal_id"]))
                elif valid is True and row["signed_tx"]:
                    try:
                        rpc.send(str(row["signed_tx"]))
                    except BridgeSendError:
                        _LOGGER.warning("bridge_send_failed")
                continue
            if not isinstance(status, dict):
                raise BridgeRpcError("bridge_rpc_unavailable")
            outcome = self._chain_settlement(status, required)
            if outcome == "wait":
                continue
            if outcome == "fail":
                self.fail_bridge_withdrawal(str(row["withdrawal_id"]))
                continue
            try:
                units = self._bridge_base_units(Decimal(str(row["amount"])))
            except CommerceAccountError:
                _LOGGER.warning("bridge_withdrawal_not_landed")
                continue
            landed = landed_withdrawal(
                rpc.transaction(str(signature)),
                source=str(self.config.bridge_deposit_address),
                destination=str(row["destination_ref"]),
                mint=str(self.config.bridge_mint),
                amount_units=units,
                decimals=int(self.config.bridge_mint_decimals),
            )
            if landed is None:
                _LOGGER.warning("bridge_withdrawal_not_landed")
                continue
            if landed is False:
                _LOGGER.warning("bridge_withdrawal_not_landed")
                mismatches = self._note_withdrawal_landing_mismatch(str(row["withdrawal_id"]))
                if mismatches >= WITHDRAWAL_LANDING_MISMATCH_LIMIT:
                    self.fail_bridge_withdrawal(str(row["withdrawal_id"]))
                continue
            self.complete_bridge_withdrawal(str(row["withdrawal_id"]))


    def _asset_row_to_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        item = dict(row)
        for key in list(item.keys()):
            if key.endswith("_json"):
                base_key = key.removesuffix("_json")
                item[base_key] = json.loads(item.pop(key) or "{}")
        return item

    def _asset_event_row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "event_id": row["event_id"],
            "event_kind": row["event_kind"],
            "role_kind": row["role_kind"],
            "record_id": row["record_id"],
            "actor_subject_id": row["actor_subject_id"],
            "actor_subject_type": row["actor_subject_type"],
            "payload": json.loads(row["payload_json"] or "{}"),
            "created_at": row["created_at"],
        }

    def _record_asset_role_event(
        self,
        conn: sqlite3.Connection,
        *,
        asset_class: str,
        asset_id: str,
        event_kind: str,
        role_kind: str,
        record_id: str,
        actor_subject_id: str,
        actor_subject_type: str,
        payload: dict[str, Any] | None = None,
    ) -> str:
        event_id = _uuid()
        conn.execute(
            """
            INSERT INTO asset_role_events (
                event_id, asset_class, asset_id, event_kind, role_kind, record_id,
                actor_subject_id, actor_subject_type, payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                asset_class,
                asset_id,
                event_kind,
                role_kind,
                record_id,
                actor_subject_id,
                actor_subject_type,
                json.dumps(payload or {}),
                _utcnow(),
            ),
        )
        return event_id

    def _initial_object_location(self, row: sqlite3.Row) -> tuple[str, str]:
        if row["room_id"]:
            return ("room", str(row["room_id"]))
        return ("owner_inventory", str(row["owner_identity_id"]))

    def _ensure_object_asset_records(self, conn: sqlite3.Connection, row: sqlite3.Row) -> None:
        ownership = conn.execute(
            """
            SELECT ownership_id
            FROM asset_ownership_records
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND ended_at IS NULL
            """,
            (ASSET_CLASS_OBJECT, row["object_id"]),
        ).fetchone()
        if ownership is None:
            ownership_id = _uuid()
            event_id = self._record_asset_role_event(
                conn,
                asset_class=ASSET_CLASS_OBJECT,
                asset_id=str(row["object_id"]),
                event_kind="ownership_seeded",
                role_kind="ownership",
                record_id=ownership_id,
                actor_subject_id=str(row["owner_identity_id"]),
                actor_subject_type="canonical_identity",
                payload={"object_kind": row["object_kind"]},
            )
            conn.execute(
                """
                INSERT INTO asset_ownership_records (
                    ownership_id, asset_class, asset_id, owner_subject_id, owner_subject_type,
                    status, acquired_via_event_id, acquired_at, ended_at, transfer_restrictions_json, metadata_json
                ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?, NULL, '{}', '{}')
                """,
                (
                    ownership_id,
                    ASSET_CLASS_OBJECT,
                    row["object_id"],
                    row["owner_identity_id"],
                    "canonical_identity",
                    event_id,
                    row["created_at"],
                ),
            )
        possession = conn.execute(
            """
            SELECT possession_id
            FROM asset_possession_records
            WHERE asset_class = ? AND asset_id = ? AND effective_until IS NULL
            """,
            (ASSET_CLASS_OBJECT, row["object_id"]),
        ).fetchone()
        if possession is None:
            location_type, location_ref = self._initial_object_location(row)
            possession_id = _uuid()
            conn.execute(
                """
                INSERT INTO asset_possession_records (
                    possession_id, asset_class, asset_id, possessor_subject_id, possessor_subject_type,
                    location_type, location_ref, status, effective_from, effective_until, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'present', ?, NULL, '{}')
                """,
                (
                    possession_id,
                    ASSET_CLASS_OBJECT,
                    row["object_id"],
                    row["owner_identity_id"],
                    "canonical_identity",
                    location_type,
                    location_ref,
                    row["created_at"],
                ),
            )
            self._record_asset_role_event(
                conn,
                asset_class=ASSET_CLASS_OBJECT,
                asset_id=str(row["object_id"]),
                event_kind="possession_seeded",
                role_kind="possession",
                record_id=possession_id,
                actor_subject_id=str(row["owner_identity_id"]),
                actor_subject_type="canonical_identity",
                payload={"location_type": location_type, "location_ref": location_ref},
            )

    def _ensure_asset_seeded(
        self,
        conn: sqlite3.Connection,
        *,
        asset_class: str,
        asset_id: str,
    ) -> sqlite3.Row:
        if asset_class != ASSET_CLASS_OBJECT:
            raise AssetAuthorityError("unsupported_asset_class")
        row = conn.execute(
            """
            SELECT object_id, room_id, owner_identity_id, object_kind, display_name,
                   state_json, metadata_json, created_at, updated_at
            FROM objects
            WHERE object_id = ?
            """,
            (asset_id,),
        ).fetchone()
        if row is None:
            raise ObjectNotFoundError(asset_id)
        self._ensure_object_asset_records(conn, row)
        return row

    def _require_asset_owner_authority(
        self,
        conn: sqlite3.Connection,
        *,
        asset_class: str,
        asset_id: str,
        owner_identity_id: str,
    ) -> sqlite3.Row:
        row = self._ensure_asset_seeded(conn, asset_class=asset_class, asset_id=asset_id)
        ownership = conn.execute(
            """
            SELECT owner_subject_id, owner_subject_type
            FROM asset_ownership_records
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND ended_at IS NULL
            ORDER BY acquired_at DESC
            LIMIT 1
            """,
            (asset_class, asset_id),
        ).fetchone()
        if ownership is None:
            raise AssetAuthorityError("missing_asset_ownership")
        if ownership["owner_subject_type"] != "canonical_identity" or ownership["owner_subject_id"] != owner_identity_id:
            raise AuthProofError("asset_owner_mismatch")
        return row

    def _require_object_owner_authority(
        self,
        conn: sqlite3.Connection,
        *,
        object_id: str,
        owner_identity_id: str,
    ) -> sqlite3.Row:
        return self._require_asset_owner_authority(
            conn,
            asset_class=ASSET_CLASS_OBJECT,
            asset_id=object_id,
            owner_identity_id=owner_identity_id,
        )

    def _require_object_management_authority(
        self,
        conn: sqlite3.Connection,
        *,
        object_id: str,
        actor_identity_id: str,
    ) -> sqlite3.Row:
        row = self._ensure_asset_seeded(conn, asset_class=ASSET_CLASS_OBJECT, asset_id=object_id)
        ownership = conn.execute(
            """
            SELECT owner_subject_id, owner_subject_type
            FROM asset_ownership_records
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND ended_at IS NULL
            ORDER BY acquired_at DESC
            LIMIT 1
            """,
            (ASSET_CLASS_OBJECT, object_id),
        ).fetchone()
        if ownership is None:
            raise AssetAuthorityError("missing_asset_ownership")
        if ownership["owner_subject_type"] == "canonical_identity" and ownership["owner_subject_id"] == actor_identity_id:
            return row
        room_id = str(row["room_id"] or "").strip()
        if room_id:
            if str(self.config.registry_owner_identity_id or "") == actor_identity_id:
                return row
            self._require_node_governing_group_permission(
                conn,
                identity_id=actor_identity_id,
                permission_keys=["room.edit"],
            )
            return row
        raise AuthProofError("asset_owner_mismatch")

    def _require_object_return_authority(
        self,
        conn: sqlite3.Connection,
        *,
        object_id: str,
        actor_identity_id: str,
    ) -> sqlite3.Row:
        row = self._ensure_asset_seeded(conn, asset_class=ASSET_CLASS_OBJECT, asset_id=object_id)
        ownership = conn.execute(
            """
            SELECT owner_subject_id, owner_subject_type
            FROM asset_ownership_records
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND ended_at IS NULL
            ORDER BY acquired_at DESC
            LIMIT 1
            """,
            (ASSET_CLASS_OBJECT, object_id),
        ).fetchone()
        if ownership is None:
            raise AssetAuthorityError("missing_asset_ownership")
        if ownership["owner_subject_type"] == "canonical_identity" and ownership["owner_subject_id"] == actor_identity_id:
            return row
        room_id = str(row["room_id"] or "").strip()
        if room_id and self._has_explicit_role_permission(
            conn,
            identity_id=actor_identity_id,
            permission_key="parcel.return_object_to_owner",
        ):
            return row
        if room_id:
            raise SprawlNodeError("parcel_return_permission_required")
        raise AuthProofError("asset_owner_mismatch")

    def _has_explicit_role_permission(
        self,
        conn: sqlite3.Connection,
        *,
        identity_id: str,
        permission_key: str,
    ) -> bool:
        """True only when an active role lists the key.

        Group ownership, group.admin, and the node owner do not count.
        Those shortcuts would merge this parcel power into landlord authority.
        """
        group_id, group_scope = self._governing_group_ref(conn)
        if not group_id:
            return False
        normalized_scope = self._normalize_group_scope(group_scope)
        if normalized_scope == "network":
            role_ids = self._identity_group_role_ids(
                conn,
                identity_id=identity_id,
                group_id=group_id,
                group_scope=normalized_scope,
            )
            if not role_ids:
                return False
            role_map = {
                str(role["role_id"]): {str(item) for item in (role.get("permissions") or [])}
                for role in self._registry_list_network_group_roles(group_id)
            }
            permissions: set[str] = set()
            for role_id in role_ids:
                permissions.update(role_map.get(role_id) or set())
            return permission_key in permissions
        row = conn.execute(
            """
            SELECT 1
            FROM group_member_roles gmr
            JOIN group_role_permissions grp ON grp.role_id = gmr.role_id
            JOIN group_memberships gm
              ON gm.group_id = gmr.group_id AND gm.identity_id = gmr.identity_id
            WHERE gmr.group_id = ?
              AND gmr.identity_id = ?
              AND gm.membership_state = 'active'
              AND grp.permission_key = ?
            LIMIT 1
            """,
            (group_id, identity_id, permission_key),
        ).fetchone()
        return row is not None

    def _require_object_position_authority(
        self,
        conn: sqlite3.Connection,
        *,
        object_id: str,
        actor_identity_id: str,
    ) -> sqlite3.Row:
        row = self._ensure_asset_seeded(conn, asset_class=ASSET_CLASS_OBJECT, asset_id=object_id)
        ownership = conn.execute(
            """
            SELECT owner_subject_id, owner_subject_type
            FROM asset_ownership_records
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND ended_at IS NULL
            ORDER BY acquired_at DESC
            LIMIT 1
            """,
            (ASSET_CLASS_OBJECT, object_id),
        ).fetchone()
        if ownership is None:
            raise AssetAuthorityError("missing_asset_ownership")
        room_id = str(row["room_id"] or "").strip()
        if ownership["owner_subject_type"] == "canonical_identity" and ownership["owner_subject_id"] == actor_identity_id:
            return row
        if room_id:
            if str(self.config.registry_owner_identity_id or "") == actor_identity_id:
                return row
            self._require_node_governing_group_permission(
                conn,
                identity_id=actor_identity_id,
                permission_keys=["room.edit"],
            )
            return row
        raise AuthProofError("asset_owner_mismatch")

    def _return_object_to_owner_inventory(
        self,
        conn: sqlite3.Connection,
        *,
        object_id: str,
        row: sqlite3.Row,
        actor_identity_id: str,
        removal_reason: str,
        event_kind: str,
    ) -> None:
        now = _utcnow()
        conn.execute(
            """
            UPDATE asset_control_grants
            SET status = 'revoked', revoked_at = ?, revocation_reason = 'returned_to_owner_inventory'
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND revoked_at IS NULL
            """,
            (now, ASSET_CLASS_OBJECT, object_id),
        )
        conn.execute(
            """
            UPDATE asset_custody_records
            SET status = 'released', released_at = ?, release_reason = 'returned_to_owner_inventory'
            WHERE asset_class = ? AND asset_id = ? AND status = 'active' AND released_at IS NULL
            """,
            (now, ASSET_CLASS_OBJECT, object_id),
        )
        self._replace_asset_possession(
            conn,
            asset_class=ASSET_CLASS_OBJECT,
            asset_id=object_id,
            possessor_subject_id=str(row["owner_identity_id"]),
            possessor_subject_type="canonical_identity",
            location_type="owner_inventory",
            location_ref=str(row["owner_identity_id"]),
            status="present",
            metadata={"removal_reason": removal_reason},
            actor_subject_id=actor_identity_id,
            actor_subject_type="canonical_identity",
            event_kind=event_kind,
        )
        self._record_asset_role_event(
            conn,
            asset_class=ASSET_CLASS_OBJECT,
            asset_id=object_id,
            event_kind="removed_from_room",
            role_kind="asset",
            record_id=object_id,
            actor_subject_id=actor_identity_id,
            actor_subject_type="canonical_identity",
            payload={
                "object_kind": row["object_kind"],
                "room_id": row["room_id"],
                "inventory_owner_identity_id": row["owner_identity_id"],
                "removal_reason": removal_reason,
            },
        )
        conn.execute(
            """
            UPDATE objects
            SET room_id = NULL, updated_at = ?
            WHERE object_id = ?
            """,
            (now, object_id),
        )
        conn.execute(
            "DELETE FROM spatial_positions WHERE entity_kind = 'object' AND entity_id = ?",
            (object_id,),
        )

    def _replace_asset_possession(
        self,
        conn: sqlite3.Connection,
        *,
        asset_class: str,
        asset_id: str,
        possessor_subject_id: str,
        possessor_subject_type: str,
        location_type: str,
        location_ref: str,
        status: str,
        metadata: dict[str, Any],
        actor_subject_id: str,
        actor_subject_type: str,
        event_kind: str,
        bridge_transition: bool = False,
    ) -> str:
        if not bridge_transition and asset_class == _ITEM_ASSET_CLASS:
            if self._active_item_wrap(conn, asset_id) is not None:
                raise AssetAuthorityError("item_wrapped_external")
        now = _utcnow()
        conn.execute(
            """
            UPDATE asset_possession_records
            SET effective_until = ?
            WHERE asset_class = ? AND asset_id = ? AND effective_until IS NULL
            """,
            (now, asset_class, asset_id),
        )
        possession_id = _uuid()
        conn.execute(
            """
            INSERT INTO asset_possession_records (
                possession_id, asset_class, asset_id, possessor_subject_id, possessor_subject_type,
                location_type, location_ref, status, effective_from, effective_until, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
            """,
            (
                possession_id,
                asset_class,
                asset_id,
                possessor_subject_id,
                possessor_subject_type,
                location_type,
                location_ref,
                status,
                now,
                json.dumps(metadata),
            ),
        )
        self._record_asset_role_event(
            conn,
            asset_class=asset_class,
            asset_id=asset_id,
            event_kind=event_kind,
            role_kind="possession",
            record_id=possession_id,
            actor_subject_id=actor_subject_id,
            actor_subject_type=actor_subject_type,
            payload={
                "possessor_subject_id": possessor_subject_id,
                "possessor_subject_type": possessor_subject_type,
                "location_type": location_type,
                "location_ref": location_ref,
                "status": status,
            },
        )
        return possession_id

    def _require_identity(self, identity_id: str) -> sqlite3.Row:
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                """
                SELECT identity_id, public_key, key_type
                FROM identities
                WHERE identity_id = ? AND status = 'active'
                """,
                (identity_id,),
            ).fetchone()
            if row:
                return row
        if self._registry_backed_enabled():
            remote = self._resolve_registry_identity(identity_id=identity_id)
            if remote is not None:
                return self._require_identity(identity_id)
        raise IdentityNotFoundError(identity_id)

    def _require_room(self, room_id: str) -> None:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                "SELECT room_id FROM rooms WHERE room_id = ? AND status != 'deleted'",
                (room_id,),
            ).fetchone()
        if not row:
            raise RoomNotFoundError(room_id)

    def _require_artifact(self, artifact_id: str) -> None:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                "SELECT artifact_id FROM artifacts WHERE artifact_id = ?",
                (artifact_id,),
            ).fetchone()
        if not row:
            raise ArtifactNotFoundError(artifact_id)

    def _require_object(self, object_id: str) -> sqlite3.Row:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT object_id, room_id, owner_identity_id, object_kind, display_name,
                       state_json, metadata_json, created_at, updated_at
                FROM objects
                WHERE object_id = ?
                """,
                (object_id,),
            ).fetchone()
        if not row:
            raise ObjectNotFoundError(object_id)
        return row

    def _require_account(self, account_id: str) -> sqlite3.Row:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT account_id, owner_identity_id, asset_code, balance, status,
                       created_at, updated_at, metadata_json
                FROM commerce_accounts
                WHERE account_id = ?
                """,
                (account_id,),
            ).fetchone()
        if not row:
            raise CommerceAccountError("unknown_account")
        if row["status"] != "active":
            raise CommerceAccountError("inactive_account")
        return row

    def _require_escrow(self, escrow_id: str) -> sqlite3.Row:
        with self._connect(self.paths.runtime_db) as conn:
            row = conn.execute(
                """
                SELECT escrow_id, from_account_id, to_account_id, asset_code, amount,
                       status, created_by_identity_id, created_at, released_at, metadata_json
                FROM commerce_escrows
                WHERE escrow_id = ?
                """,
                (escrow_id,),
            ).fetchone()
        if not row:
            raise CommerceAccountError("unknown_escrow")
        return row

    def _read_login_proof(
        self,
        auth_proof: str,
        *,
        participant_id: str,
        identity_id: str,
        require_participant_binding: bool = False,
    ) -> tuple[str, str, str]:
        """Validate a login proof. Does not write replay_cache."""
        if not str(auth_proof or "").strip():
            raise AuthProofError("missing_auth_proof")
        try:
            login_id, session_token, client_message_id = auth_proof.split(":", 2)
        except ValueError as exc:
            raise AuthProofError("malformed_auth_proof") from exc
        now = _utcnow()
        with self._connect(self.paths.registry_db) as conn:
            row = conn.execute(
                """
                SELECT identity_id, session_token, expires_at, status, session_binding
                FROM session_logins
                WHERE login_id = ?
                """,
                (login_id,),
            ).fetchone()
        if not row:
            raise AuthProofError("unknown_login_id")
        if row["status"] != "active":
            raise AuthProofError("inactive_login")
        if row["expires_at"] <= now:
            raise AuthProofError("expired_login")
        if row["identity_id"] != identity_id:
            raise AuthProofError("identity_mismatch")
        if not _secret_matches(str(row["session_token"] or ""), session_token):
            raise AuthProofError("session_token_mismatch")
        if require_participant_binding and str(row["session_binding"] or "") != str(participant_id):
            raise AuthProofError("participant_binding_mismatch")
        return login_id, client_message_id, now

    def _require_auth(
        self,
        auth_proof: str,
        *,
        participant_id: str,
        identity_id: str,
        require_participant_binding: bool = False,
    ) -> None:
        login_id, client_message_id, now = self._read_login_proof(
            auth_proof,
            participant_id=participant_id,
            identity_id=identity_id,
            require_participant_binding=require_participant_binding,
        )
        # Replay scope comes from the validated login, never a caller-selected label.
        replay_scope = f"login:{login_id}"
        with self._connect(self.paths.runtime_db) as conn:
            conn.execute("BEGIN IMMEDIATE")
            seen = conn.execute(
                """
                SELECT 1 FROM replay_cache
                WHERE participant_id = ? AND message_id = ?
                """,
                (replay_scope, client_message_id),
            ).fetchone()
            if seen:
                raise AuthProofError("replay_detected")
            conn.execute(
                """
                INSERT INTO replay_cache (participant_id, message_id, seen_at)
                VALUES (?, ?, ?)
                """,
                (replay_scope, client_message_id, now),
            )
            conn.commit()

    def _cache_identity_key(self, conn: sqlite3.Connection, identity_row: sqlite3.Row) -> None:
        conn.execute(
            """
            INSERT INTO connection_identity_keys (
                identity_id, public_key, key_type, cached_at, expires_at
            ) VALUES (?, ?, ?, ?, NULL)
            ON CONFLICT(identity_id) DO UPDATE SET
                public_key = excluded.public_key,
                key_type = excluded.key_type,
                cached_at = excluded.cached_at,
                expires_at = excluded.expires_at
            """,
            (
                identity_row["identity_id"],
                identity_row["public_key"],
                identity_row["key_type"],
                _utcnow(),
            ),
        )
