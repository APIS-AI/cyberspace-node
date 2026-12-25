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


def _require_engine_surface(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if not value:
        raise ObservationError("not_a_plugin")


def check_plugin_boundary(
    *,
    plugin_id,
    uses_engine_surface,
    edits_core_schema=False,
    edits_persistence=False,
    hidden_enforcement=False,
    changes_envelope=False,
    adds_core_table=False,
    custom_route=False,
    hardcoded_client=False,
    forces_private_transport=False,
    kernel_proposal=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(plugin_id, "bad_plugin")
    _require_engine_surface(uses_engine_surface)
    _refuse_flag(edits_core_schema, "core_schema")
    _refuse_flag(edits_persistence, "persistence")
    _refuse_flag(hidden_enforcement, "hidden_enforcement")
    _refuse_flag(changes_envelope, "envelope")
    _refuse_flag(adds_core_table, "core_table")
    _refuse_flag(custom_route, "custom_route")
    _refuse_flag(hardcoded_client, "hardcoded_client")
    _refuse_flag(forces_private_transport, "private_transport")
    _refuse_flag(kernel_proposal, "kernel_proposal")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "plugin_boundary",
        "readable": True,
        "stored": False,
        "mutates_kernel": False,
        "plugin_id": plugin_id,
    }
