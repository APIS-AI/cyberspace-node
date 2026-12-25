"""Observe a local spatial frame.

One local unit is one meter. Global coordinates are not used for ordinary
in-node placement. A renderer does not own spatial truth. This check stores
nothing and does not call Solana.
"""


_SUBJECTS = (
    "room_bounds",
    "avatar",
    "object",
    "portal_anchor",
    "portal_shape",
    "boundary_attachment",
)


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _bool_flag(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def _refuse_flag(value, code):
    _bool_flag(value)
    if value:
        raise ObservationError(code)


def check_local_frame(
    *,
    subject_id,
    subject,
    frame="local",
    unit="meter",
    global_for_local=False,
    renderer_owned=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(subject_id, "bad_subject_id")
    _nonempty_text(subject, "bad_subject")
    if subject not in _SUBJECTS:
        raise ObservationError("bad_subject")
    _nonempty_text(frame, "bad_frame")
    if frame != "local":
        raise ObservationError("bad_frame")
    _nonempty_text(unit, "bad_unit")
    if unit != "meter":
        raise ObservationError("bad_unit")
    _refuse_flag(global_for_local, "global_for_local")
    _refuse_flag(renderer_owned, "renderer_owned")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "local_frame",
        "readable": True,
        "stored": False,
        "meters": True,
        "renderer": False,
        "subject_id": subject_id,
        "subject": subject,
    }
