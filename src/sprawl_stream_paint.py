"""Observe paint that stays on top of the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
Section 1 still holds for paint. Pixels, a skeleton, and a camera are not on
the node. The MatrixGame renderer, the skeleton, and the camera stay unbuilt
plugins on top of the stream that leaves the pipeline. A mesh stays off the
wire. A HUD stays outside the model. This check does not paint. It writes
nothing, stores nothing, calls no Solana, keeps no balance, and does not
import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PAINTS = ("matrix_game", "skeleton", "camera")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_stream_paint(
    *,
    node_id: str,
    plugin_id: str,
    paint: str,
    on_top: bool,
    built: bool = False,
    pixels_on_node: bool = False,
    mesh_on_wire: bool = False,
    hud_in_model: bool = False,
    produces: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one unbuilt paint plugin. It stays off the node and off the wire."""
    node = _present_id(node_id)
    plugin = _present_id(plugin_id)
    if type(paint) is not str or paint not in _PAINTS:
        raise ObservationError("bad_paint")
    if on_top is not True:
        raise ObservationError("not_on_top")
    if type(built) is not bool:
        raise ObservationError("unbuilt")
    _refuse_when_true(built, "unbuilt")
    if type(produces) is not bool:
        raise ObservationError("does_not_produce")
    _refuse_when_true(produces, "does_not_produce")
    _refuse_when_true(pixels_on_node, "not_on_the_node")
    _refuse_when_true(mesh_on_wire, "not_on_the_wire")
    _refuse_when_true(hud_in_model, "outside_the_model")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_paint",
        "readable": True,
        "stored": False,
        "joins": False,
        "on_top": True,
        "built": False,
        "produces": False,
        "pixels_on_node": False,
        "mesh_on_wire": False,
        "hud_in_model": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "plugin_id": plugin,
        "paint": paint,
    }
