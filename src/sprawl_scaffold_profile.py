"""Observe the client paint profile.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 8.1, 8.4, and 8.6.
The scaffold is always on. The neural paint is optional. A machine with no GPU
still shows the room. The protocol does not require two cards. Checkpoint
figures stay unmeasured. The viewport is a local renderer beside the client,
not a plugin sandbox. A crash, a timeout, a VRAM ceiling, a heavy shard, or a
missing shard falls back to the scaffold. This check does not paint. It writes
nothing, stores nothing, calls no Solana, keeps no balance, and does not import
the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_EVICTIONS = ("crash", "timeout", "vram", "heavy", "missing")
_PRESENTED = ("scaffold", "neural")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_profile(
    *,
    node_id: str,
    viewer_id: str,
    gpu_count: int,
    presented: str,
    installed: bool,
    beside_client: bool,
    measured: bool,
    scaffold_on: bool = True,
    paint_required: bool = False,
    requires_two: bool = False,
    contract_vram: bool = False,
    contract_fps: bool = False,
    contract_swap: bool = False,
    in_sandbox: bool = False,
    evicted: str | None = None,
    paints: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one paint profile. The scaffold stays available."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    if type(gpu_count) is not int or gpu_count < 0:
        raise ObservationError("bad_profile")
    if type(presented) is not str or presented not in _PRESENTED:
        raise ObservationError("bad_profile")
    if scaffold_on is not True:
        raise ObservationError("scaffold_on")
    if type(paint_required) is not bool:
        raise ObservationError("paint_optional")
    _refuse_when_true(paint_required, "paint_optional")
    if type(requires_two) is not bool:
        raise ObservationError("not_required")
    _refuse_when_true(requires_two, "not_required")
    for flag in (contract_vram, contract_fps, contract_swap):
        if type(flag) is not bool:
            raise ObservationError("unmeasured")
        _refuse_when_true(flag, "unmeasured")
    if installed is not True:
        raise ObservationError("not_installed")
    if beside_client is not True:
        raise ObservationError("beside_the_client")
    if type(in_sandbox) is not bool:
        raise ObservationError("not_the_sandbox")
    _refuse_when_true(in_sandbox, "not_the_sandbox")
    if measured is not True:
        raise ObservationError("client_measures")
    if evicted is not None and (type(evicted) is not str or evicted not in _EVICTIONS):
        raise ObservationError("bad_profile")
    if gpu_count == 0 and presented != "scaffold":
        raise ObservationError("shows_the_room")
    if evicted is not None and presented != "scaffold":
        raise ObservationError("falls_back")
    if type(paints) is not bool:
        raise ObservationError("does_not_paint")
    _refuse_when_true(paints, "does_not_paint")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_profile",
        "readable": True,
        "stored": False,
        "joins": False,
        "scaffold_on": True,
        "paint_required": False,
        "requires_two": False,
        "unmeasured": True,
        "installed": True,
        "beside_client": True,
        "in_sandbox": False,
        "measured": True,
        "paints": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "gpu_count": gpu_count,
        "presented": presented,
        "evicted": evicted,
    }
