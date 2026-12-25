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


def check_network_group_registry(
    *,
    group_id,
    group_key,
    display_name,
    owner_identity_id,
    visibility,
    metadata,
    cross_node_membership=False,
    role_governance=False,
    includes_private_key=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(group_id, "bad_group")
    _nonempty_text(group_key, "bad_group_key")
    _nonempty_text(display_name, "bad_name")
    _nonempty_text(owner_identity_id, "bad_owner")
    _nonempty_text(visibility, "bad_visibility")
    if not isinstance(metadata, dict):
        raise ObservationError("bad_metadata")
    _refuse_flag(cross_node_membership, "deferred")
    _refuse_flag(role_governance, "deferred")
    _refuse_flag(includes_private_key, "private_key")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "network_group_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "governs_roles": False,
        "group_id": group_id,
    }
