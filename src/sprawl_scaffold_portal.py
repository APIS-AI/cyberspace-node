"""Observe one portal aperture on the scaffold.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 8.5.
A portal shows the aperture geometry from the current room's cards. The
destination shard loads when that room becomes current, or when the client has
budget and chooses to prefetch. Standing in the doorway does not require the
prefetch. An artifact pointer is enough to name a public shard. The mint, the
wrap, and the bridge stay in their own specs. This check does not traverse. It
writes nothing, stores nothing, calls no Solana, keeps no balance, and does not
import the node runtime.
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


def _pointer(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "":
        return value
    raise ObservationError("id_missing")


def _flag(value: object) -> bool:
    if type(value) is not bool:
        raise ObservationError("bad_portal")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_portal(
    *,
    node_id: str,
    viewer_id: str,
    portal_id: str,
    current_room_id: str,
    destination_room_id: str,
    aperture_room_id: str,
    standing: bool,
    room_current: bool,
    prefetch: bool = False,
    has_budget: bool = False,
    requires_prefetch: bool = False,
    loads_destination: bool = False,
    artifact_pointer: str | None = None,
    completes_wrap: bool = False,
    traverses: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one aperture. Prefetch stays a client choice."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    portal = _present_id(portal_id)
    current = _present_id(current_room_id)
    destination = _present_id(destination_room_id)
    aperture = _present_id(aperture_room_id)
    if current == destination:
        raise ObservationError("same_room")
    if aperture != current:
        raise ObservationError("current_room")
    at_door = _flag(standing)
    current_there = _flag(room_current)
    if at_door and current_there:
        raise ObservationError("bad_portal")
    will_prefetch = _flag(prefetch)
    budget = _flag(has_budget)
    loads = _flag(loads_destination)
    if type(requires_prefetch) is not bool:
        raise ObservationError("not_required")
    _refuse_when_true(requires_prefetch, "not_required")
    if loads:
        if current_there:
            pass
        elif will_prefetch and budget:
            pass
        elif will_prefetch:
            raise ObservationError("no_budget")
        elif at_door:
            raise ObservationError("doorway")
        else:
            raise ObservationError("client_policy")
    pointer = _pointer(artifact_pointer)
    if type(completes_wrap) is not bool:
        raise ObservationError("does_not_wrap")
    _refuse_when_true(completes_wrap, "does_not_wrap")
    if type(traverses) is not bool:
        raise ObservationError("does_not_traverse")
    _refuse_when_true(traverses, "does_not_traverse")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_portal",
        "readable": True,
        "stored": False,
        "joins": False,
        "requires_prefetch": False,
        "loads_destination": loads,
        "completes_wrap": False,
        "traverses": False,
        "fetches": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "portal_id": portal,
        "current_room_id": current,
        "destination_room_id": destination,
        "aperture_room_id": aperture,
        "standing": at_door,
        "room_current": current_there,
        "prefetch": will_prefetch,
        "has_budget": budget,
        "artifact_pointer": pointer,
    }
