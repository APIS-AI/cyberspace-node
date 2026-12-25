"""Observe one pose beside the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 8.3.
A rest pose is invented when the velocity is zero. The scaffold cannot read a
pose the node never stored. Chat prose stays on the HUD. A gesture, when one
is driven, is a bounded pose scoped to that participant, with a lifetime. This
check does not drive the skeleton. It writes nothing, stores nothing, calls no
Solana, keeps no balance, and does not import the node runtime.
"""

from __future__ import annotations

import math


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_POSES = ("nod", "wave", "lean", "laugh", "fold_arms", "step_back", "gesture")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _measure(value: object) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ObservationError("id_missing")
    return value


def _prose(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "":
        return value
    raise ObservationError("id_missing")


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_pose(
    *,
    node_id: str,
    participant_id: str,
    vx: int | float,
    vy: int | float,
    vz: int | float,
    prose: str | None = None,
    pose_name: str | None = None,
    pose_lifetime: int | float | None = None,
    scoped: bool = False,
    reads_stored_pose: bool = False,
    prose_into_model: bool = False,
    prose_into_pose: bool = False,
    drives: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one rest or one named pose. Prose stays on the HUD."""
    node = _present_id(node_id)
    participant = _present_id(participant_id)
    sx = _measure(vx)
    sy = _measure(vy)
    sz = _measure(vz)
    line = _prose(prose)
    still = sx == 0 and sy == 0 and sz == 0
    if type(reads_stored_pose) is not bool:
        raise ObservationError("not_stored")
    _refuse_when_true(reads_stored_pose, "not_stored")
    if type(prose_into_model) is not bool:
        raise ObservationError("on_the_hud")
    _refuse_when_true(prose_into_model, "on_the_hud")
    if type(prose_into_pose) is not bool:
        raise ObservationError("prose_is_not_a_pose")
    _refuse_when_true(prose_into_pose, "prose_is_not_a_pose")
    if type(scoped) is not bool:
        raise ObservationError("not_scoped")
    name: str | None
    if pose_name is None:
        name = None
        if pose_lifetime is not None or scoped is True:
            raise ObservationError("no_pose")
    else:
        if type(pose_name) is not str or pose_name not in _POSES:
            raise ObservationError("bad_pose")
        name = pose_name
        if scoped is not True:
            raise ObservationError("not_scoped")
        if type(pose_lifetime) not in (int, float) or not math.isfinite(pose_lifetime):
            raise ObservationError("no_lifetime")
        if pose_lifetime <= 0:
            raise ObservationError("no_lifetime")
    if type(drives) is not bool:
        raise ObservationError("does_not_drive")
    _refuse_when_true(drives, "does_not_drive")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_pose",
        "readable": True,
        "stored": False,
        "joins": False,
        "still": still,
        "rest": still and name is None,
        "prose_on_hud": line is not None,
        "reads_stored_pose": False,
        "prose_into_model": False,
        "prose_into_pose": False,
        "drives": False,
        "scoped": name is not None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "participant_id": participant,
        "vx": sx,
        "vy": sy,
        "vz": sz,
        "prose": line,
        "pose_name": name,
        "pose_lifetime": pose_lifetime,
    }
