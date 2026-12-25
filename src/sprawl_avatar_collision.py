"""Observe an avatar-to-avatar collision setting. This module writes nothing.

The setting is only avatar-to-avatar. It does not move an avatar, does not
store a record, and does not call Solana. There is no balance field.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_MODES = (
    "avatars_pass_through",
    "avatars_collide",
)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_avatar_collision(
    *,
    room_id,
    mode,
    object_collision=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Report how avatars meet in a room, or raise the first refusal."""
    _nonempty_text(room_id, "bad_room")
    if not isinstance(mode, str) or mode not in _MODES:
        raise ObservationError("bad_mode")
    _refuse_flag(object_collision, "object_collision")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "avatar_collision",
        "readable": True,
        "stored": False,
        "objects": False,
        "mode": mode,
        "room_id": room_id,
    }
