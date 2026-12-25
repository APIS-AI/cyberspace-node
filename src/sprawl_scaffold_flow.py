"""Observe an interpolated fill between two shown frames.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 6 and 8.4.
Optical flow is a client fill. It is not the stored position. A fill that
continues a step the node rejected is refused. A frame rate is unmeasured.
This check does not fill and it does not draw. It writes nothing, stores
nothing, calls no Solana, keeps no balance, and does not import the node
runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_flow(
    *,
    node_id: str,
    viewer_id: str,
    from_frame: str,
    to_frame: str,
    fills: bool,
    rejected: bool = False,
    replaces_position: bool = False,
    stores_fill: bool = False,
    rate_from: int | None = None,
    rate_to: int | None = None,
    draws: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one fill. It does not become the stored position."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    start = _present_id(from_frame)
    end = _present_id(to_frame)
    if start == end:
        raise ObservationError("same_frame")
    if type(fills) is not bool or type(rejected) is not bool:
        raise ObservationError("bad_fill")
    if fills and rejected:
        raise ObservationError("rejected_step")
    if type(replaces_position) is not bool:
        raise ObservationError("not_the_position")
    _refuse_when_true(replaces_position, "not_the_position")
    if type(stores_fill) is not bool:
        raise ObservationError("not_stored")
    _refuse_when_true(stores_fill, "not_stored")
    if rate_from is not None or rate_to is not None:
        raise ObservationError("unmeasured")
    if type(draws) is not bool:
        raise ObservationError("does_not_draw")
    _refuse_when_true(draws, "does_not_draw")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_flow",
        "readable": True,
        "stored": False,
        "joins": False,
        "fills": fills,
        "rejected": rejected,
        "replaces_position": False,
        "stores_fill": False,
        "measured": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "from_frame": start,
        "to_frame": end,
    }
