"""Observe a node registry claim.

Nothing is stored. No record is written. No socket is opened. No Solana
call is made. A commerce balance is not this registry.
"""


class ObservationError(Exception):
    """Local refusal of a node registry observation."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_str(value):
    return isinstance(value, str) and value.strip() != ""


def check_node_registry(
    *,
    node_id,
    endpoint,
    capabilities,
    reachable,
    metadata,
    relay_role=None,
    tracks_private_internals=False,
    tracks_room_transcript=False,
    tracks_local_tool_behavior=False,
    includes_private_key=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Return the node registry observation, or refuse with ObservationError.

    Keyword-only. A positional call raises TypeError. The result is readable
    and is not stored or registered. A commerce balance is not this registry.
    """
    if not _nonempty_str(node_id):
        raise ObservationError("bad_node")
    if not _nonempty_str(endpoint):
        raise ObservationError("bad_endpoint")
    if not isinstance(capabilities, list):
        raise ObservationError("bad_capabilities")
    if not isinstance(reachable, bool):
        raise ObservationError("bad_reachable")
    if not isinstance(metadata, dict):
        raise ObservationError("bad_metadata")
    if relay_role is not None and not _nonempty_str(relay_role):
        raise ObservationError("bad_relay_role")

    if tracks_private_internals is True:
        raise ObservationError("private_internals")
    if tracks_room_transcript is True:
        raise ObservationError("room_transcript")
    if tracks_local_tool_behavior is True:
        raise ObservationError("local_tool")
    if includes_private_key is True:
        raise ObservationError("private_key")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    if (
        tracks_private_internals is not False
        or tracks_room_transcript is not False
        or tracks_local_tool_behavior is not False
        or includes_private_key is not False
        or holds_sol is not False
        or writes_balance is not False
        or routes_sol is not False
    ):
        raise ObservationError("dishonest_claim")

    return {
        "kind": "node_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "node_id": node_id,
        "endpoint": endpoint,
    }
