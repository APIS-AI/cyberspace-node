"""Observe a node config contract.

protocol/specs/SPRAWL_REGISTRY_AND_STORAGE_SPEC_V1.md section 5.

Observation only. This module does not read a config file and does not
apply a config. It writes nothing, stores nothing, and calls no Solana.
Direct public exposure remains allowed. This check does not emit a client
warning by itself. A private message body is not a node log.
"""


class ObservationError(Exception):
    """Refusal from a node config check. code is the refusal id."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


_STRING_FIELDS = (
    "node_id",
    "display_name",
    "description",
    "endpoint",
    "default_entry_target",
    "anonymity_policy",
    "sprawl_home",
    "registry_db",
    "runtime_db",
    "logs_dir",
    "rooms_dir",
    "node_private_key",
    "node_public_key",
    "registry_mode",
    "canonical_registry_url",
)

_BOOL_FIELDS = (
    "headless",
    "archive_completed_rooms",
    "log_public_chat",
    "room_relay",
    "artifact_store",
    "directory_advertise",
)

_ACCESS_MODES = frozenset({"direct", "relay_only", "disabled"})
_RELAY_MODES = frozenset({"none", "comm"})


def _require_nonempty_str(value):
    if type(value) is not str or value == "":
        raise ObservationError("bad_field")


def _require_bool(value):
    if type(value) is not bool:
        raise ObservationError("bad_field")


def _sol_claim(value, code):
    if type(value) is not bool:
        raise ObservationError("dishonest_claim")
    if value is True:
        raise ObservationError(code)


def check_node_config(
    *,
    node_id,
    display_name,
    description,
    endpoint,
    default_entry_target,
    anonymity_policy,
    headless,
    public_access_mode,
    relay_mode,
    sprawl_home,
    registry_db,
    runtime_db,
    logs_dir,
    rooms_dir,
    node_private_key,
    node_public_key,
    archive_completed_rooms,
    log_public_chat,
    log_private_dm_bodies,
    room_relay,
    artifact_store,
    directory_advertise,
    registry_mode,
    canonical_registry_url,
    directory_validation_cache_ttl_seconds,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read a declared node config. Nothing is stored and nothing is applied."""
    declared = {
        "node_id": node_id,
        "display_name": display_name,
        "description": description,
        "endpoint": endpoint,
        "default_entry_target": default_entry_target,
        "anonymity_policy": anonymity_policy,
        "headless": headless,
        "sprawl_home": sprawl_home,
        "registry_db": registry_db,
        "runtime_db": runtime_db,
        "logs_dir": logs_dir,
        "rooms_dir": rooms_dir,
        "node_private_key": node_private_key,
        "node_public_key": node_public_key,
        "archive_completed_rooms": archive_completed_rooms,
        "log_public_chat": log_public_chat,
        "room_relay": room_relay,
        "artifact_store": artifact_store,
        "directory_advertise": directory_advertise,
        "registry_mode": registry_mode,
        "canonical_registry_url": canonical_registry_url,
    }
    for name in _STRING_FIELDS:
        _require_nonempty_str(declared[name])
    for name in _BOOL_FIELDS:
        _require_bool(declared[name])
    if type(public_access_mode) is not str or public_access_mode not in _ACCESS_MODES:
        raise ObservationError("bad_access_mode")
    if type(relay_mode) is not str or relay_mode not in _RELAY_MODES:
        raise ObservationError("bad_relay_mode")
    if log_private_dm_bodies is not False:
        raise ObservationError("dm_body")
    ttl = directory_validation_cache_ttl_seconds
    if type(ttl) is not int or ttl < 0:
        raise ObservationError("bad_ttl")
    _sol_claim(holds_sol, "holds_sol")
    _sol_claim(writes_balance, "writes_balance")
    _sol_claim(routes_sol, "routes_sol")
    return {
        "kind": "node_config",
        "readable": True,
        "stored": False,
        "applied": False,
        "public_access_mode": public_access_mode,
        "relay_mode": relay_mode,
        "private_key_path_named": True,
    }
