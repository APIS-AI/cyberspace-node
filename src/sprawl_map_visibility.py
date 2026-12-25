class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _optional_id(value):
    if value is None:
        return
    if not isinstance(value, str) or value == "":
        raise ObservationError("dishonest_claim")


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_map_visibility(
    *,
    node_id,
    scope,
    group_id=None,
    owner_id=None,
    core_renders=False,
    fog_of_war=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(node_id, "bad_node")
    if scope not in ("all", "group", "owner"):
        raise ObservationError("bad_scope")
    _optional_id(group_id)
    _optional_id(owner_id)
    if scope == "group" and group_id is None:
        raise ObservationError("missing_group")
    if scope == "owner" and owner_id is None:
        raise ObservationError("missing_owner")
    _refuse_flag(core_renders, "core_renderer")
    _refuse_flag(fog_of_war, "fog_core")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "map_visibility",
        "readable": True,
        "stored": False,
        "renderer": False,
        "fog": False,
        "node_id": node_id,
        "scope": scope,
    }
