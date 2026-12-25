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


_TARGETS = {
    "room_private": "room",
    "node_main": "node_main",
}


def check_chat_binding(
    *,
    participant_id,
    room_id,
    mode,
    target,
    presence_confirmed=False,
    pending_join=False,
    session_only=False,
    moderator=False,
    in_node_presence=False,
    location_shared=False,
    dm_as_room=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(participant_id, "bad_participant")
    _nonempty_text(room_id, "bad_room")
    if mode not in _TARGETS:
        raise ObservationError("bad_mode")
    if target != _TARGETS[mode]:
        raise ObservationError("bad_target")
    _refuse_flag(dm_as_room, "dm_as_room")
    _require_true(presence_confirmed, "no_presence")
    _refuse_flag(pending_join, "pending_delivery")
    _refuse_flag(session_only, "session_only")
    if (
        not isinstance(moderator, bool)
        or not isinstance(in_node_presence, bool)
        or not isinstance(location_shared, bool)
    ):
        raise ObservationError("dishonest_claim")
    if moderator and not in_node_presence:
        raise ObservationError("hidden_mod")
    if location_shared and not moderator:
        raise ObservationError("location_leak")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "chat_binding",
        "readable": True,
        "stored": False,
        "direct": False,
        "mode": mode,
        "target": target,
        "participant_id": participant_id,
        "room_id": room_id,
    }
