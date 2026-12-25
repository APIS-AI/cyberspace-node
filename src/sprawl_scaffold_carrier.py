"""Observe one payload the node transmits.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 2.1 and 8.3.
The node transmits a scene card, a positions row, room messages, and object
channel events. The positions row is the pull in section 8.3: no yaw, no
pitch, and no movement mode. Speech stays text. A pointer is not a mesh.
Pixels stay off the wire. This check does not store the payload. It writes
nothing, stores nothing, calls no Solana, keeps no balance, and does not
import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PAYLOADS = ("scene_card", "positions", "room_messages", "object_channel_events")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_flag(value: object, code: str) -> None:
    if type(value) is not bool or value is True:
        raise ObservationError(code)


def check_scaffold_carrier(
    *,
    node_id: str,
    payload: str,
    carries_pixels: bool = False,
    carries_mesh: bool = False,
    carries_yaw: bool = False,
    carries_pitch: bool = False,
    carries_movement_mode: bool = False,
    carries_pose: bool = False,
    stores: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one allowed payload. Pixels, meshes, and pose fields stay off it."""
    node = _present_id(node_id)
    if type(payload) is not str or payload not in _PAYLOADS:
        raise ObservationError("bad_payload")
    _refuse_flag(carries_pixels, "never_pixels")
    _refuse_flag(carries_mesh, "never_a_mesh")
    _refuse_flag(carries_yaw, "not_on_the_wire")
    _refuse_flag(carries_pitch, "not_on_the_wire")
    _refuse_flag(carries_movement_mode, "not_on_the_wire")
    _refuse_flag(carries_pose, "not_a_pose")
    _refuse_flag(stores, "does_not_store")
    _refuse_flag(joins, "does_not_join")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_carrier",
        "readable": True,
        "stored": False,
        "joins": False,
        "carries_pixels": False,
        "carries_mesh": False,
        "carries_yaw": False,
        "carries_pitch": False,
        "carries_movement_mode": False,
        "carries_pose": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "payload": payload,
    }
