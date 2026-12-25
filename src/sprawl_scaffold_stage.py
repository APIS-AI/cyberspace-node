"""Observe one step of the client pipeline.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 4.3 and 8.4.
The node end is state. The scaffold and the neural viewport stay on the client.
A frame and a mask do not return to the node. The viewport does not write a
position. The page composites. A claimed delta size is unmeasured. This check
does not run the pipeline. It writes nothing, stores nothing, calls no Solana,
keeps no balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STEPS = ("node", "scaffold", "viewport", "page")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_stage(
    *,
    node_id: str,
    viewer_id: str,
    step: str,
    returns_frame: bool = False,
    returns_mask: bool = False,
    writes_position: bool = False,
    composites: bool = False,
    delta_bytes: int | None = None,
    runs: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one pipeline step. The frame stays on the client."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    if type(step) is not str or step not in _STEPS:
        raise ObservationError("bad_step")
    if type(returns_frame) is not bool:
        raise ObservationError("stays_on_the_client")
    _refuse_when_true(returns_frame, "stays_on_the_client")
    if type(returns_mask) is not bool:
        raise ObservationError("stays_on_the_client")
    _refuse_when_true(returns_mask, "stays_on_the_client")
    if type(writes_position) is not bool:
        raise ObservationError("does_not_write")
    _refuse_when_true(writes_position, "does_not_write")
    if type(composites) is not bool:
        raise ObservationError("page_composites")
    if step == "page":
        if composites is not True:
            raise ObservationError("page_composites")
    elif composites is True:
        raise ObservationError("page_composites")
    if delta_bytes is not None:
        raise ObservationError("unmeasured")
    if type(runs) is not bool:
        raise ObservationError("does_not_run")
    _refuse_when_true(runs, "does_not_run")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_stage",
        "readable": True,
        "stored": False,
        "joins": False,
        "returns_frame": False,
        "returns_mask": False,
        "writes_position": False,
        "composites": step == "page",
        "measured": False,
        "runs": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "step": step,
    }
