"""Observe a parcel mutation lock. Nothing is stored.

protocol/specs/SPRAWL_PARCELS_AND_ROOM_TOPOLOGY_SPEC_V1.md sections 4.8, 7.3, 7.3.1, and 7.3.2.
A rented parcel is not deleted, moved, or resized. Adding or removing cells is
that same boundary edit for a human and for an agent. A room named by the rental
stays while that rental is active. Walls lock when those rooms are for rent.
This module writes nothing. It does not keep a balance, does not write
``parcel_rentals`` or ``for_rent_listings``, and does not settle a hold.
"""

from __future__ import annotations


class ParcelMutationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_RESHAPE = frozenset({"delete", "move", "resize"})
_ROOM_LOCKED = frozenset({"create", "edit", "delete", "archive", "complete"})
_ROOM_OPEN = frozenset({"presence", "chat", "own_object"})
_WALL_LOCKED = frozenset(
    {
        "thickness",
        "bounds",
        "boundary",
        "create",
        "delete",
        "archive",
        "complete",
        "wall_object",
    }
)
_WALL_OPEN = frozenset(
    {
        "title",
        "purpose",
        "privacy",
        "chat_binding",
        "map_visibility",
        "entry",
        "collision",
        "presence",
        "chat",
    }
)
_OBJECT_VERBS = frozenset({"create", "move", "change", "remove"})


def _refuse_money(
    *,
    lamports: object,
    holds_sol: object,
    writes_balance: object,
    routes_sol: object,
) -> None:
    """Refuse a balance. The lamport amount is not read."""
    if lamports is not None or type(holds_sol) is not bool or holds_sol:
        raise ParcelMutationError("holds_sol")
    if type(writes_balance) is not bool or writes_balance:
        raise ParcelMutationError("writes_balance")
    if type(routes_sol) is not bool or routes_sol:
        raise ParcelMutationError("routes_sol")


def _rooms(value: object) -> tuple[str, ...]:
    if type(value) not in (list, tuple, set, frozenset):
        raise ParcelMutationError("bad_action")
    named: list[str] = []
    for item in value:
        if type(item) is not str:
            raise ParcelMutationError("bad_action")
        named.append(item)
    return tuple(named)


def _observation(**extra: object) -> dict[str, object]:
    result: dict[str, object] = {
        "allowed": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "settles_hold": False,
    }
    result.update(extra)
    return result


def _require_actor(actor: object) -> str:
    if type(actor) is not str or actor == "":
        raise ParcelMutationError("actor_required")
    return actor


def _wall_case(action: object, field: object) -> str:
    if type(action) is not str or action == "":
        raise ParcelMutationError("bad_action")
    kind = field if type(field) is str else None
    if action in _OBJECT_VERBS and kind not in (None, "", "wall"):
        return "other_object"
    if action == "wall_object" or (kind == "wall" and action in _OBJECT_VERBS):
        return "wall_object"
    if action in _WALL_LOCKED:
        return "locked"
    if action in _WALL_OPEN:
        return "open"
    if action == "edit" and kind in _WALL_LOCKED:
        return "locked"
    if action == "edit" and kind in _WALL_OPEN:
        return "open"
    raise ParcelMutationError("bad_action")


def check_parcel_reshape(
    *,
    rental_active: bool,
    action: str,
    lamports: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Allow delete, move, or resize only when the parcel is not rented."""
    _refuse_money(
        lamports=lamports,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if type(rental_active) is not bool:
        raise ParcelMutationError("bad_action")
    if type(action) is not str or action not in _RESHAPE:
        raise ParcelMutationError("bad_action")
    if rental_active:
        raise ParcelMutationError("rented_locked")
    return _observation(action=action)


def check_room_under_rental(
    *,
    rental_active: bool,
    rooms_named: list[str],
    room_id: str,
    action: str,
    actor: str,
    lamports: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Allow use of a rented room. Creating or editing the room stays locked."""
    _refuse_money(
        lamports=lamports,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if type(rental_active) is not bool:
        raise ParcelMutationError("bad_action")
    who = _require_actor(actor)
    named = _rooms(rooms_named)
    if len(named) == 0:
        return _observation(
            not_a_rental=True,
            not_covered=False,
            lock_lifted=False,
            action=action,
            actor=who,
        )
    covered = type(room_id) is str and room_id in named
    if not covered:
        return _observation(
            not_a_rental=False,
            not_covered=True,
            lock_lifted=rental_active is False,
            action=action,
            actor=who,
        )
    if rental_active is False:
        return _observation(
            not_a_rental=False,
            not_covered=False,
            lock_lifted=True,
            action=action,
            actor=who,
        )
    if type(action) is not str:
        raise ParcelMutationError("bad_action")
    if action in _ROOM_LOCKED:
        raise ParcelMutationError("rented_locked")
    if action in _ROOM_OPEN:
        return _observation(
            not_a_rental=False,
            not_covered=False,
            lock_lifted=False,
            action=action,
            actor=who,
        )
    raise ParcelMutationError("bad_action")


def check_walls_for_rent(
    *,
    walls_locked: bool,
    rooms_named: list[str],
    action: str,
    field: str | None = None,
    lamports: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Allow a for-rent edit only when it does not change the locked walls."""
    _refuse_money(
        lamports=lamports,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if type(walls_locked) is not bool:
        raise ParcelMutationError("bad_action")
    named = _rooms(rooms_named)
    if len(named) == 0:
        raise ParcelMutationError("not_a_lock")
    if walls_locked is False:
        return _observation(action=action, field=field, wall_object=False)
    case = _wall_case(action, field)
    if case in {"locked", "wall_object"}:
        raise ParcelMutationError("walls_locked")
    return _observation(action=action, field=field, wall_object=False)


_BOUNDARY = frozenset({"add", "remove"})


def check_parcel_boundary_edit(
    *,
    rental_active: bool,
    for_rent: bool,
    rooms_named: list[str],
    action: str,
    actor: str,
    lamports: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Allow one cell edit only when the parcel is not rented and not listed.

    The actor does not change the decision. The cells are not stored.
    """
    _refuse_money(
        lamports=lamports,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if type(rental_active) is not bool or type(for_rent) is not bool:
        raise ParcelMutationError("bad_action")
    who = _require_actor(actor)
    if type(action) is not str or action not in _BOUNDARY:
        raise ParcelMutationError("bad_action")
    named = _rooms(rooms_named)
    if len(named) == 0:
        return _observation(
            action=action,
            actor=who,
            key="parcel.reshape",
            granted=False,
            applied=False,
            not_a_rental=rental_active,
            not_a_lock=for_rent,
        )
    if rental_active:
        raise ParcelMutationError("rented_locked")
    if for_rent:
        raise ParcelMutationError("walls_locked")
    return _observation(
        action=action,
        actor=who,
        key="parcel.reshape",
        granted=False,
        applied=False,
        not_a_rental=False,
        not_a_lock=False,
    )
