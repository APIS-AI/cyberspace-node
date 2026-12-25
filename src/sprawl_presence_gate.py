"""Observation-only presence gate for client event delivery.

SPRAWL_CLIENT_AND_ADAPTER_SPEC_V1.md section 4.1.
No imports. No I/O. Nothing stored. Does not call Solana.
Login alone is not enough to deliver room-scoped events.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_JOIN_STATES = ("confirmed", "pending")
_CONFIRMATION_STATES = ("live", "expired", "revoked")
_EVENT_KINDS = (
    "room_message",
    "room_presence",
    "room_object",
    "room_movement",
)


def _require_bool(value):
    if value is True or value is False:
        return value
    raise ObservationError("dishonest_claim")


def check_presence_gate(
    *,
    presence_confirmed,
    visibility_confirmed,
    join_state,
    event_kind,
    confirmation_state,
    participant_room,
    event_room,
    broader_visibility=False,
    moderation_authority=False,
    anonymous_observation=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    presence_confirmed = _require_bool(presence_confirmed)
    visibility_confirmed = _require_bool(visibility_confirmed)
    broader_visibility = _require_bool(broader_visibility)
    moderation_authority = _require_bool(moderation_authority)
    anonymous_observation = _require_bool(anonymous_observation)
    holds_sol = _require_bool(holds_sol)
    writes_balance = _require_bool(writes_balance)
    routes_sol = _require_bool(routes_sol)

    if join_state not in _JOIN_STATES:
        raise ObservationError("bad_join")
    if confirmation_state not in _CONFIRMATION_STATES:
        raise ObservationError("bad_confirmation")
    if event_kind not in _EVENT_KINDS:
        raise ObservationError("bad_event")

    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")

    if anonymous_observation:
        raise ObservationError("anonymous_moderation")

    if presence_confirmed is not True:
        raise ObservationError("presence_unconfirmed")
    if visibility_confirmed is not True:
        raise ObservationError("visibility_unconfirmed")
    if join_state == "pending":
        raise ObservationError("pending_join")
    if confirmation_state != "live":
        raise ObservationError("confirmation_stopped")

    if participant_room != event_room:
        if broader_visibility is not True and moderation_authority is not True:
            raise ObservationError("other_room")

    return {
        "kind": "presence_gate",
        "readable": True,
        "stored": False,
        "delivers": True,
    }
