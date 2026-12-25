"""Observe a home destination claim.

The home destination is a place the user may enter. This check does not
teleport anyone. It is not check_home_layout and not an inventory home.
No file I/O. Stores nothing. Does not call Solana. There is no balance field.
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


_TRIGGERS = (
    "anytime",
    "kicked",
    "banned",
    "ejected",
    "node_failure",
    "out_of_bounds",
    "outside_room",
)

_FORCED = (
    "kicked",
    "banned",
    "ejected",
    "node_failure",
    "out_of_bounds",
)


def check_home_destination(
    *,
    user_id,
    destination_id,
    trigger,
    allowed=False,
    go_home=False,
    admin_only=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one home-destination claim. Keyword-only. Nobody is moved."""
    _nonempty_text(user_id, "bad_user")
    _nonempty_text(destination_id, "bad_destination")
    _require_true(allowed, "forbidden_home")
    if trigger not in _TRIGGERS:
        raise ObservationError("bad_trigger")

    if trigger == "anytime":
        _refuse_flag(admin_only, "admin_only")
        _require_true(go_home, "not_home")
    elif trigger == "outside_room":
        _refuse_flag(go_home, "outside_room_eject")
        _refuse_flag(admin_only, "admin_only")
    elif trigger in _FORCED:
        _require_true(go_home, "stay_outside")
        _refuse_flag(admin_only, "admin_only")
    else:
        raise ObservationError("bad_trigger")

    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")

    return {
        "kind": "home_destination",
        "readable": True,
        "stored": False,
        "admin_only": False,
        "trigger": trigger,
        "user_id": user_id,
        "destination_id": destination_id,
    }
