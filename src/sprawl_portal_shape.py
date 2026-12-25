"""Observe a portal shape.

A matched footprint is the only shape admitted here. Asymmetric footprints
are deferred. Open does not mean traversable. An unplaced end deactivates
the pair. The default label is the destination room name.

This module writes nothing, stores nothing, calls no Solana, and keeps no
balance. It does not place a portal or collect a fee.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_SHAPES = ("point", "rectangle", "box", "circle", "cylinder")


def _nonempty_text(value, code):
    if type(value) is not str or value.strip() == "":
        raise ObservationError(code)
    return value


def _refuse_flag(value, code):
    if type(value) is not bool:
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_portal_shape(
    *,
    portal_id,
    shape,
    symmetry="matched",
    visual="closed",
    traversal="deactivated",
    placed_source=False,
    placed_dest=False,
    label_mode="destination_room",
    open_means_traverse=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Observe a portal shape. This does not place a portal or collect a fee."""
    portal_id = _nonempty_text(portal_id, "bad_portal")
    shape = _nonempty_text(shape, "bad_shape")
    if shape not in _SHAPES:
        raise ObservationError("bad_shape")
    symmetry = _nonempty_text(symmetry, "asymmetric")
    if symmetry != "matched":
        raise ObservationError("asymmetric")
    visual = _nonempty_text(visual, "bad_visual")
    if visual not in ("open", "closed"):
        raise ObservationError("bad_visual")
    traversal = _nonempty_text(traversal, "bad_traversal")
    if traversal not in ("activated", "deactivated"):
        raise ObservationError("bad_traversal")
    if type(placed_source) is not bool or type(placed_dest) is not bool:
        raise ObservationError("dishonest_claim")
    label_mode = _nonempty_text(label_mode, "bad_label")
    if label_mode != "destination_room":
        raise ObservationError("bad_label")
    _refuse_flag(open_means_traverse, "open_means_traverse")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    if traversal == "activated" and (
        placed_source is False or placed_dest is False
    ):
        raise ObservationError("unplaced_active")
    return {
        "kind": "portal_shape",
        "readable": True,
        "stored": False,
        "symmetric": True,
        "balance": False,
        "portal_id": portal_id,
        "shape": shape,
        "visual": visual,
        "traversal": traversal,
    }
