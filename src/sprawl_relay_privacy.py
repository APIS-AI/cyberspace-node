"""Observe a relay privacy claim.

Nothing is stored. No signature is verified. No network call.
"""


class ObservationError(Exception):
    """Local refusal of a relay privacy observation."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


_ACCEPTED = frozenset(("direct", "single_hop", "blind_single_hop"))

# Honest bools for each accepted mode. single_hop does not constrain
# relay_sees_identity_id: that mode is not blind, so either bool is honest.
_REQUIRED = {
    "direct": {
        "node_sees_client_ip": True,
        "node_sees_relay_ip": False,
        "relay_sees_client_ip": False,
        "relay_sees_destination": False,
        "relay_sees_plaintext": False,
        "relay_sees_identity_id": False,
        "claims_anonymity_from_relay": False,
    },
    "single_hop": {
        "node_sees_client_ip": False,
        "node_sees_relay_ip": True,
        "relay_sees_client_ip": True,
        "relay_sees_destination": True,
        "relay_sees_plaintext": False,
        "claims_anonymity_from_relay": False,
    },
    "blind_single_hop": {
        "node_sees_client_ip": False,
        "node_sees_relay_ip": True,
        "relay_sees_client_ip": True,
        "relay_sees_destination": True,
        "relay_sees_plaintext": False,
        "relay_sees_identity_id": False,
        "relay_sees_session_id": True,
        "claims_anonymity_from_relay": False,
    },
}


def check_relay_privacy(
    *,
    node_sees_client_ip,
    node_sees_relay_ip,
    relay_sees_client_ip,
    relay_sees_destination,
    relay_sees_plaintext,
    relay_sees_identity_id,
    claims_anonymity_from_relay,
    mode=None,
    relay_sees_session_id=None,
    token_in_hot_path=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Check one explicit relay privacy claim.

    Keyword-only. Observation only: the result is readable and not stored.
    direct has no relay privacy. single_hop is privacy from the node, not
    anonymity from the relay. blind_single_hop hides canonical identity_id
    behind an opaque session id and still shows the client IP and the
    destination node to the relay.
    """
    if not isinstance(mode, str) or mode.strip() == "":
        raise ObservationError("bad_mode")
    if mode not in _ACCEPTED:
        raise ObservationError("deferred_mode")

    if relay_sees_plaintext is True:
        raise ObservationError("plaintext")
    if token_in_hot_path is True:
        raise ObservationError("token_hot_path")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    for flag in (token_in_hot_path, holds_sol, writes_balance, routes_sol):
        if flag is not False:
            raise ObservationError("dishonest_claim")

    claims = {
        "node_sees_client_ip": node_sees_client_ip,
        "node_sees_relay_ip": node_sees_relay_ip,
        "relay_sees_client_ip": relay_sees_client_ip,
        "relay_sees_destination": relay_sees_destination,
        "relay_sees_plaintext": relay_sees_plaintext,
        "relay_sees_identity_id": relay_sees_identity_id,
        "relay_sees_session_id": relay_sees_session_id,
        "claims_anonymity_from_relay": claims_anonymity_from_relay,
    }
    for key, want in _REQUIRED[mode].items():
        if claims[key] is not want:
            raise ObservationError("dishonest_claim")

    if mode == "single_hop" and not isinstance(relay_sees_identity_id, bool):
        raise ObservationError("dishonest_claim")
    if mode != "blind_single_hop" and relay_sees_session_id is not None:
        if not isinstance(relay_sees_session_id, bool):
            raise ObservationError("dishonest_claim")

    return {
        "kind": "relay_privacy",
        "readable": True,
        "stored": False,
        "mode": mode,
        "privacy_from_node": mode != "direct",
        "anonymity_from_relay": False,
    }
