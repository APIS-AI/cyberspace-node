"""Observe one overlay locked to the frame that is shown.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 2.4.
Chat, a nametag, a reticle, telemetry, and audio stay presentation layers.
They follow the presented frame. They are not baked into the diffusion. This
check does not draw. It writes nothing, stores nothing, calls no Solana, keeps
no balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_OVERLAYS = ("chat", "nametag", "reticle", "telemetry", "audio")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_flag(value: object, code: str) -> None:
    if type(value) is not bool or value is True:
        raise ObservationError(code)


def check_scaffold_overlay(
    *,
    node_id: str,
    viewer_id: str,
    overlay: str,
    locked_to: str,
    baked: bool = False,
    in_diffusion: bool = False,
    draws: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one overlay. It stays outside the model."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    if type(overlay) is not str or overlay not in _OVERLAYS:
        raise ObservationError("bad_overlay")
    if type(locked_to) is not str or locked_to != "shown":
        raise ObservationError("locked_to_shown")
    _refuse_flag(baked, "outside_the_model")
    _refuse_flag(in_diffusion, "outside_the_model")
    _refuse_flag(draws, "does_not_draw")
    _refuse_flag(joins, "does_not_join")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_overlay",
        "readable": True,
        "stored": False,
        "joins": False,
        "locked_to": "shown",
        "baked": False,
        "in_diffusion": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "overlay": overlay,
    }
