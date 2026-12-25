"""Observation-only node edge.

SPRAWL_WORLD_TOPOLOGY_SPEC_V1.md section 5.
Walking into an edge blocks. It does not eject.
A user outside valid bounds goes home.
No imports. No file I/O. Stores nothing. Does not call Solana.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _require_true(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if not value:
        raise ObservationError(code)


def _bool_flag(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


_EVENTS = ("hit_edge", "outside_bounds", "inside")


def check_node_edge(
    *,
    user_id,
    event,
    blocked=False,
    eject=False,
    go_home=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(user_id, "bad_user")
    if event not in _EVENTS:
        raise ObservationError("bad_event")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    if event == "hit_edge":
        _require_true(blocked, "not_blocked")
        _bool_flag(go_home)
    elif event == "outside_bounds":
        _require_true(go_home, "stay_outside")
        _refuse_flag(blocked, "still_blocked")
    else:
        _refuse_flag(blocked, "bad_inside")
        _refuse_flag(go_home, "bad_inside")
    _refuse_flag(eject, "eject_on_edge")
    return {
        "kind": "node_edge",
        "readable": True,
        "stored": False,
        "ejects": False,
        "event": event,
        "user_id": user_id,
    }
