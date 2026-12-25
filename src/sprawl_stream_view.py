"""Observe one graphics plugin on the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
A graphics plugin only reads the stream that leaves the node and draws. The
client scaffold and the neural viewport are that kind of plugin. Both stay
unbuilt. The identity server, the registry, and KLAW do not sit on the path.
This check does not draw. It writes nothing, stores nothing, calls no Solana,
keeps no balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_KINDS = ("scaffold", "neural_viewport")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_stream_view(
    *,
    node_id: str,
    plugin_id: str,
    view: str,
    reads: bool,
    draws: bool,
    built: bool = False,
    produces: bool = False,
    on_path: str = "none",
    joins: bool = False,
    pixels_on_node: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one view plugin. It stays off the node and off the path."""
    node = _present_id(node_id)
    plugin = _present_id(plugin_id)
    if type(view) is not str or view not in _KINDS:
        raise ObservationError("bad_view")
    if reads is not True:
        raise ObservationError("reads_only")
    if draws is not True:
        raise ObservationError("view_draws")
    if type(built) is not bool:
        raise ObservationError("unbuilt")
    _refuse_when_true(built, "unbuilt")
    if type(produces) is not bool:
        raise ObservationError("does_not_produce")
    _refuse_when_true(produces, "does_not_produce")
    if on_path != "none":
        raise ObservationError("not_on_the_path")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(pixels_on_node, "not_on_the_node")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_view",
        "readable": True,
        "stored": False,
        "joins": False,
        "reads": True,
        "draws": True,
        "built": False,
        "produces": False,
        "on_path": "none",
        "pixels_on_node": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "plugin_id": plugin,
        "view": view,
    }
