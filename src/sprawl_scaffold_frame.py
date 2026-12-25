"""Observe which frame is presented when the neural frame fails.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 8.4.
When the neural frame is late, missing, or wrong, the presented frame is the
scaffold. The HUD timestamp follows the frame actually shown. Optical flow
does not paint a step the node has already rejected. The page composites. This
check does not draw. It writes nothing, stores nothing, calls no Solana, keeps
no balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_NEURAL = ("shown", "late", "missing", "wrong")
_PRESENTED = ("scaffold", "neural")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_frame(
    *,
    node_id: str,
    viewer_id: str,
    neural: str,
    presented: str,
    hud_follows: str,
    composites: bool,
    paints_rejected: bool = False,
    draws: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one presented frame. A bad neural frame yields to the scaffold."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    if type(neural) is not str or neural not in _NEURAL:
        raise ObservationError("bad_frame")
    if type(presented) is not str or presented not in _PRESENTED:
        raise ObservationError("bad_frame")
    if neural != "shown" and presented != "scaffold":
        raise ObservationError("scaffold_frame")
    if type(hud_follows) is not str or hud_follows != "shown":
        raise ObservationError("hud_follows_shown")
    if composites is not True:
        raise ObservationError("page_composites")
    if type(paints_rejected) is not bool:
        raise ObservationError("rejected_step")
    _refuse_when_true(paints_rejected, "rejected_step")
    if type(draws) is not bool:
        raise ObservationError("does_not_draw")
    _refuse_when_true(draws, "does_not_draw")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_frame",
        "readable": True,
        "stored": False,
        "joins": False,
        "composites": True,
        "paints_rejected": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "neural": neural,
        "presented": presented,
        "hud_follows": "shown",
    }
