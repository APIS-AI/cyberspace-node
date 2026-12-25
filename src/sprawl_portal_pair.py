"""Observe one portal pair.

protocol/specs/SPRAWL_MAPS_ROOMS_ZONES_AND_PORTALS_DISCUSSION_V0.md section 7.
A pair may connect rooms on two nodes. The nodes may differ.
Both ends share one matched shape. The longer cooldown and the stricter
capacity win. A fee is evaluated only while traversing, and this module does
not collect it. The pair stores nothing, holds no balance, and routes no SOL.
"""

from __future__ import annotations


_SHAPES = frozenset(
    {
        "point",
        "axis_aligned_rectangle",
        "axis_aligned_box",
        "circle",
        "cylinder",
    }
)
_VISUAL = frozenset({"open", "closed"})
_TRAVERSAL = frozenset({"activated", "deactivated"})
_DISCOVERABILITY = frozenset(
    {
        "visible_on_map",
        "hidden_but_usable_if_known",
        "private_invisible",
    }
)
_CAPACITY = frozenset({"unlimited", "single_file", "bounded_count"})
_CAPACITY_RANK = {"unlimited": 0, "single_file": 1, "bounded_count": 2}


class PortalPairError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise PortalPairError("id_missing")
    return value


def _optional_node(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise PortalPairError("id_missing")
    return value


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise PortalPairError(code)
    return value


def _cooldown(value: object) -> int:
    if type(value) is not int or value < 0:
        raise PortalPairError("negative_cooldown")
    return value


def _capacity(mode: object, limit: object) -> tuple[str, int | None]:
    if type(mode) is not str or mode not in _CAPACITY:
        raise PortalPairError("bad_capacity")
    if mode != "bounded_count":
        return mode, None
    if type(limit) is not int or limit < 1:
        raise PortalPairError("bad_capacity")
    return mode, limit


def _stricter(
    left: tuple[str, int | None],
    right: tuple[str, int | None],
) -> tuple[str, int | None]:
    if _CAPACITY_RANK[left[0]] > _CAPACITY_RANK[right[0]]:
        return left
    if _CAPACITY_RANK[right[0]] > _CAPACITY_RANK[left[0]]:
        return right
    if left[0] == "bounded_count":
        left_limit = left[1]
        right_limit = right[1]
        if left_limit is not None and right_limit is not None and left_limit <= right_limit:
            return left
        return right
    return left


def _label(provided: object, default: object) -> tuple[object, bool]:
    if provided is None:
        return default, True
    return provided, False


def _money(*, holds_sol: bool, writes_balance: bool, routes_sol: bool) -> None:
    if holds_sol is True:
        raise PortalPairError("holds_sol")
    if writes_balance is True:
        raise PortalPairError("writes_balance")
    if routes_sol is True:
        raise PortalPairError("routes_sol")


def _end(
    *,
    placed: bool,
    room_name: object,
    label: object,
    default_label: bool,
    cooldown: int,
    capacity_mode: str,
    capacity_limit: int | None,
    shape: str,
) -> dict[str, object]:
    return {
        "placed": placed,
        "room_name": room_name,
        "label": label,
        "default_label": default_label,
        "cooldown": cooldown,
        "capacity_mode": capacity_mode,
        "capacity_limit": capacity_limit,
        "shape": shape,
    }


def check_portal_pair(
    *,
    portal_id: str,
    source_placed: bool,
    destination_placed: bool,
    source_room_name: str,
    destination_room_name: str,
    source_label: str | None = None,
    destination_label: str | None = None,
    shape: str,
    symmetry_mode: str = "matched",
    visual_state: str,
    traversal_state: str,
    viewer_has_access: bool,
    source_cooldown: int,
    destination_cooldown: int,
    source_capacity_mode: str,
    destination_capacity_mode: str,
    source_capacity_limit: int | None = None,
    destination_capacity_limit: int | None = None,
    traversing: bool = False,
    fee_due: bool = False,
    paid: bool = False,
    destination_available: bool = True,
    fail_state: str | None = None,
    discoverability: str,
    source_node_id: str | None = None,
    destination_node_id: str | None = None,
    same_node_only: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Observe one pair. An unplaced end is unpaired. A portal fee is not collected here."""
    portal = _id(portal_id)
    footprint = _choice(shape, _SHAPES, "bad_shape")
    if symmetry_mode != "matched":
        raise PortalPairError("asymmetric")
    visual = _choice(visual_state, _VISUAL, "bad_visual")
    traversal = _choice(traversal_state, _TRAVERSAL, "bad_traversal")
    discovered = _choice(discoverability, _DISCOVERABILITY, "bad_discoverability")
    source_wait = _cooldown(source_cooldown)
    destination_wait = _cooldown(destination_cooldown)
    source_cap = _capacity(source_capacity_mode, source_capacity_limit)
    destination_cap = _capacity(destination_capacity_mode, destination_capacity_limit)
    _money(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    if same_node_only is True or type(same_node_only) is not bool:
        raise PortalPairError("same_node_only")
    source_node = _optional_node(source_node_id)
    destination_node = _optional_node(destination_node_id)
    if (source_node is None) != (destination_node is None):
        raise PortalPairError("node_missing")
    if fail_state in ("broken", "out_of_order"):
        raise PortalPairError(fail_state)

    traversing_now = traversing is True
    has_access = viewer_has_access is True
    destination_open = destination_available is True
    fee_is_due = fee_due is True
    fee_paid = paid is True
    source_is_placed = source_placed is True
    destination_is_placed = destination_placed is True
    both_placed = source_is_placed and destination_is_placed

    if traversing_now and fail_state == "unpaid":
        raise PortalPairError("unpaid")

    if not both_placed:
        resolved_fail: str | None = "unpaired"
        effective_traversal = "deactivated"
        usable = False
    else:
        if traversing_now and not has_access:
            raise PortalPairError("access_denied")
        if traversing_now and not destination_open:
            raise PortalPairError("destination_unavailable")
        if traversing_now and fee_is_due and not fee_paid:
            resolved_fail = "unpaid"
        else:
            resolved_fail = fail_state if type(fail_state) is str else None
        effective_traversal = traversal
        usable = True

    traversable = (
        both_placed
        and effective_traversal == "activated"
        and has_access
        and destination_open
        and resolved_fail is None
    )
    source_text, source_is_default = _label(source_label, destination_room_name)
    destination_text, destination_is_default = _label(destination_label, source_room_name)
    effective_mode, effective_limit = _stricter(source_cap, destination_cap)
    source_end = _end(
        placed=source_is_placed,
        room_name=source_room_name,
        label=source_text,
        default_label=source_is_default,
        cooldown=source_wait,
        capacity_mode=source_cap[0],
        capacity_limit=source_cap[1],
        shape=footprint,
    )
    destination_end = _end(
        placed=destination_is_placed,
        room_name=destination_room_name,
        label=destination_text,
        default_label=destination_is_default,
        cooldown=destination_wait,
        capacity_mode=destination_cap[0],
        capacity_limit=destination_cap[1],
        shape=footprint,
    )
    return {
        "kind": "portal_pair",
        "portal_id": portal,
        "shape": footprint,
        "symmetry_mode": "matched",
        "visual_state": visual,
        "traversal_state": traversal,
        "effective_traversal": effective_traversal,
        "discoverability": discovered,
        "see_through": visual == "open" and has_access,
        "usable": usable,
        "traversable": traversable,
        "fail_state": resolved_fail,
        "fee_evaluated": traversing_now,
        "charged": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "cooldown": source_wait if source_wait >= destination_wait else destination_wait,
        "capacity_mode": effective_mode,
        "capacity_limit": effective_limit,
        "source_label": source_text,
        "destination_label": destination_text,
        "source_default_label": source_is_default,
        "destination_default_label": destination_is_default,
        "source": source_end,
        "destination": destination_end,
        "source_node_id": source_node,
        "destination_node_id": destination_node,
        "cross_node": (
            source_node is not None
            and destination_node is not None
            and source_node != destination_node
        ),
    }
