"""Observe a SPRAWL_HOME layout claim.

Section 4 names keys/, registry/, runtime/, logs/, and rooms/. The private
key name is keys/node.key, not a registry path. This check does not read
or create directories, does not store the claim, and does not call Solana.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _require_bool(value):
    if value is True or value is False:
        return
    raise ObservationError("dishonest_claim")


def check_home_layout(
    *,
    sprawl_home,
    has_keys,
    has_registry,
    has_runtime,
    has_logs,
    has_rooms,
    private_key_under_registry=False,
    creates_directories=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one layout claim. Keyword-only. Nothing is created."""
    if type(sprawl_home) is not str or sprawl_home == "":
        raise ObservationError("bad_home")

    for present in (has_keys, has_registry, has_runtime, has_logs, has_rooms):
        _require_bool(present)
        if present is not True:
            raise ObservationError("missing_dir")

    _require_bool(private_key_under_registry)
    if private_key_under_registry is True:
        raise ObservationError("private_key")

    _require_bool(creates_directories)
    if creates_directories is True:
        raise ObservationError("creates_directory")

    _require_bool(holds_sol)
    if holds_sol is True:
        raise ObservationError("holds_sol")

    _require_bool(writes_balance)
    if writes_balance is True:
        raise ObservationError("writes_balance")

    _require_bool(routes_sol)
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "home_layout",
        "readable": True,
        "stored": False,
        "created": False,
        "registry_db": "registry/registry.sqlite",
        "runtime_db": "runtime/runtime.sqlite",
        "private_key_name": "keys/node.key",
        "public_key_name": "keys/node.pub",
    }
