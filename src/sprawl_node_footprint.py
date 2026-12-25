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


def check_node_footprint(
    *,
    node_id,
    grid_id,
    horizontal_m,
    owned_vertical_m,
    air_m,
    mapped=False,
    map_required=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(node_id, "bad_node")
    _nonempty_text(grid_id, "bad_grid")
    _bool_flag(mapped)
    _refuse_flag(map_required, "map_required")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    extents = (horizontal_m, owned_vertical_m, air_m)
    plain = all(type(item) is int for item in extents)
    if grid_id == "apis":
        if not plain or extents != (256, 256, 256):
            raise ObservationError("bad_extent")
    elif not plain or horizontal_m < 1 or len(set(extents)) != 1:
        raise ObservationError("arbitrary_footprint")
    return {
        "kind": "node_footprint",
        "readable": True,
        "stored": False,
        "exists_unmapped": True,
        "mapped": mapped,
        "node_id": node_id,
        "grid_id": grid_id,
    }
