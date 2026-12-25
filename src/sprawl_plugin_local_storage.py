"""Observe the v1 plugin-local storage contract.

Boundary rules sections 6 and 7: a plugin keeps one directory and, if it
needs a database, one plugin-owned SQLite under
plugins/installed/<plugin_id>/data. Core owns core databases. Plugin
owns plugin databases. Host API section 8: the sandbox exposes
SPRAWL_PLUGIN_DATA_DIR and SPRAWL_PLUGIN_STATE_DB_PATH. The plugin owns
the schema inside its own SQLite. Upgrade coordination is not specified
in V1. Plugin storage is not protocol authority.

Observation only. No imports. No I/O. Nothing is stored. No directory,
no database, and no Solana call.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_plugin_local_storage(
    *,
    plugin_id,
    data_dir,
    owns_schema=True,
    core_table=False,
    sibling_read=False,
    canonical_history=False,
    upgrade_specified=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one plugin-local storage claim. Keyword-only. Nothing is stored."""
    if not isinstance(plugin_id, str) or plugin_id == "":
        raise ObservationError("bad_plugin")
    needle = "plugins/installed/" + plugin_id + "/data"
    if not isinstance(data_dir, str) or needle not in data_dir:
        raise ObservationError("bad_dir")
    if not isinstance(owns_schema, bool):
        raise ObservationError("dishonest_claim")
    if owns_schema is not True:
        raise ObservationError("host_schema")
    _refuse_flag(core_table, "core_table")
    _refuse_flag(sibling_read, "sibling_storage")
    _refuse_flag(canonical_history, "canonical_history")
    _refuse_flag(upgrade_specified, "deferred")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "plugin_local_storage",
        "readable": True,
        "stored": False,
        "isolated": True,
        "authority": False,
        "data_env": "SPRAWL_PLUGIN_DATA_DIR",
        "db_env": "SPRAWL_PLUGIN_STATE_DB_PATH",
        "plugin_id": plugin_id,
    }
