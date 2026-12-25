"""Observe a viewport swap that leaves the node alone.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 2.2.
A wireframe desk, the neural viewport, and a later model all read one scaffold.
Swapping them does not write the node and does not change the protocol. This
check does not swap. It writes nothing, stores nothing, calls no Solana, keeps
no balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_VIEWPORTS = ("wireframe", "neural", "later")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_flag(value: object, code: str) -> None:
    if type(value) is not bool or value is True:
        raise ObservationError(code)


def check_scaffold_swap(
    *,
    node_id: str,
    viewer_id: str,
    viewport: str,
    scaffold_source: bool = True,
    writes_node: bool = False,
    changes_protocol: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one viewport sitting on the scaffold. The node stays as it was."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    if type(viewport) is not str or viewport not in _VIEWPORTS:
        raise ObservationError("bad_viewport")
    if scaffold_source is not True:
        raise ObservationError("one_scaffold")
    _refuse_flag(writes_node, "node_untouched")
    _refuse_flag(changes_protocol, "protocol_untouched")
    _refuse_flag(joins, "does_not_join")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_swap",
        "readable": True,
        "stored": False,
        "joins": False,
        "scaffold_source": True,
        "writes_node": False,
        "changes_protocol": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "viewport": viewport,
    }
