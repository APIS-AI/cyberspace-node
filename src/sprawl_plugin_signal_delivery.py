"""Observe which catalog names the light client accepts.

protocol/specs/SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md section 10.
The design catalog is sections 4 through 7. The client delivers one of
those names, plus resident.wake, which that catalog does not name.

A one-shot session accepts room.on_join_request for the activation room
and no other name. The room id matches exactly. A resident accepts that
signal for its own room, and resident.wake with an empty scope. A scope
on the wake is resident_scope_rejected. Any other resident name is
resident_signal_rejected. Replaying a gap of wakes is not those
instructions. This section does not freeze the rest of the catalog.

The client strips a resident room id before it compares. A one-shot
room id is compared as sent. This check does not subscribe, does not
join, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_JOIN = "room.on_join_request"
_WAKE = "resident.wake"
_PERMISSION = "room.join_request_inspect"


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _room(value: object, *, strip: bool, code: str) -> str:
    if type(value) is not str:
        raise ObservationError(code)
    room = value.strip() if strip else value
    if room == "":
        raise ObservationError(code)
    return room


def _join_scope(scope: object, room_id: str, *, strip: bool, code: str) -> str:
    if type(scope) is not dict or set(scope) != {"room_id"}:
        raise ObservationError(code)
    named = scope.get("room_id")
    if type(named) is not str:
        raise ObservationError(code)
    if strip:
        named = named.strip()
    if named == "" or named != room_id:
        raise ObservationError(code)
    return named


def check_plugin_signal_delivery(
    *,
    session: str,
    signal: str,
    scope: dict[str, str],
    room_id: str = "",
    permitted: bool = True,
    subscribes: bool = False,
    joins: bool = False,
    stores: bool = False,
    freezes: bool = False,
    replays: bool = False,
    names_room: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one light-client signal. Nothing is subscribed."""
    if type(session) is not str or session not in {"one_shot", "resident"}:
        raise ObservationError("bad_session")
    _refuse(subscribes, "subscribes", "does_not_subscribe")
    _refuse(joins, "joins", "does_not_join")
    _refuse(stores, "stores", "does_not_store")
    _refuse(freezes, "freezes", "does_not_freeze")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    if type(permitted) is not bool:
        raise ObservationError("permitted")
    resident = session == "resident"
    mismatch = "resident_scope_rejected" if resident else "scope_mismatch"
    rejected = "resident_signal_rejected" if resident else "unsupported_signal"
    if type(signal) is not str or signal == "":
        raise ObservationError(rejected)
    _bool(replays, "replays")
    _bool(names_room, "names_room")
    if signal == _WAKE:
        if not resident:
            raise ObservationError("unsupported_signal")
        if replays:
            raise ObservationError("wakes_not_replayed")
        if names_room:
            raise ObservationError("not_a_room_event")
        if type(scope) is not dict or len(scope) != 0:
            raise ObservationError("resident_scope_rejected")
        return _result(
            session=session,
            signal=signal,
            scope="",
            room_id="",
            permission="",
            fidelity="latest",
        )
    if signal != _JOIN:
        raise ObservationError(rejected)
    room = _room(room_id, strip=resident, code=mismatch)
    named = _join_scope(scope, room, strip=resident, code=mismatch)
    if permitted is not True:
        raise ObservationError("permission_denied")
    return _result(
        session=session,
        signal=signal,
        scope="room_id",
        room_id=named,
        permission=_PERMISSION,
        fidelity="recover",
    )


def _result(
    *,
    session: str,
    signal: str,
    scope: str,
    room_id: str,
    permission: str,
    fidelity: str,
) -> dict[str, object]:
    return {
        "kind": "plugin_signal_delivery",
        "readable": True,
        "stored": False,
        "subscribed": False,
        "joins": False,
        "delivers": False,
        "freezes_catalog": False,
        "session": session,
        "signal": signal,
        "scope": scope,
        "room_id": room_id,
        "permission": permission,
        "fidelity": fidelity,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
