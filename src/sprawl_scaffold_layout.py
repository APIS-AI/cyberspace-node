"""Observe a local card layout.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 6 and 8.1.
Two cards are a workstation note. The protocol does not assign a stage to a
card, and it does not require two. No card still shows the room. One card may
present the paint. This check does not assign a card. It writes nothing,
stores nothing, calls no Solana, keeps no balance, and does not import the
node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PRESENTED = ("scaffold", "neural")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_layout(
    *,
    node_id: str,
    viewer_id: str,
    gpu_count: int,
    presented: str,
    card_index: int | None = None,
    stage_on_card: str | None = None,
    requires_two: bool = False,
    assigns: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one layout. A card index is not a protocol field."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    if type(gpu_count) is not int or gpu_count < 0:
        raise ObservationError("bad_layout")
    if type(presented) is not str or presented not in _PRESENTED:
        raise ObservationError("bad_layout")
    if gpu_count == 0 and presented != "scaffold":
        raise ObservationError("shows_the_room")
    if card_index is not None or stage_on_card is not None:
        raise ObservationError("local_note")
    if type(requires_two) is not bool:
        raise ObservationError("not_required")
    _refuse_when_true(requires_two, "not_required")
    if type(assigns) is not bool:
        raise ObservationError("does_not_assign")
    _refuse_when_true(assigns, "does_not_assign")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_layout",
        "readable": True,
        "stored": False,
        "joins": False,
        "requires_two": False,
        "assigns": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "gpu_count": gpu_count,
        "presented": presented,
        "card_index": None,
        "stage_on_card": None,
    }
