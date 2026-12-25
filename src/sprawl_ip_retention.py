"""Observe IP retention for a direct connection or a single hop.

A direct connection shows the client IP to the node. A single hop shows the
client IP to the relay and the relay IP to the node. That is privacy from
the node, not anonymity from the relay. A blind session must not show
canonical identity_id to the relay.

Long-lived IP history is refused. A permanent IP dossier is refused.
Short-lived anti-abuse retention is the only history this check accepts,
and this module does not keep it.

Nothing is stored. No I/O. No Solana.
"""


class ObservationError(Exception):
    """Local refusal of an IP retention observation."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


_ACCEPTED = frozenset(("direct", "single_hop"))

_REQUIRED = {
    "direct": {
        "node_sees_client_ip": True,
        "node_sees_relay_ip": False,
        "relay_sees_client_ip": False,
        "claims_anonymity_from_relay": False,
    },
    "single_hop": {
        "node_sees_client_ip": False,
        "node_sees_relay_ip": True,
        "relay_sees_client_ip": True,
        "claims_anonymity_from_relay": False,
    },
}


def check_ip_retention(
    *,
    mode,
    node_sees_client_ip,
    node_sees_relay_ip,
    relay_sees_client_ip,
    claims_anonymity_from_relay,
    long_lived_history=False,
    permanent_dossier=False,
    blind_hides_identity=None,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Check one IP retention claim.

    Keyword-only. The result is readable and is not stored.
    """
    if not isinstance(mode, str):
        raise ObservationError("bad_mode")
    if mode not in _ACCEPTED:
        raise ObservationError("deferred_mode")

    if long_lived_history is True:
        raise ObservationError("long_lived")
    if permanent_dossier is True:
        raise ObservationError("ip_dossier")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    for flag in (
        long_lived_history,
        permanent_dossier,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        if flag is not False:
            raise ObservationError("dishonest_claim")

    claims = {
        "node_sees_client_ip": node_sees_client_ip,
        "node_sees_relay_ip": node_sees_relay_ip,
        "relay_sees_client_ip": relay_sees_client_ip,
        "claims_anonymity_from_relay": claims_anonymity_from_relay,
    }
    for key, want in _REQUIRED[mode].items():
        if claims[key] is not want:
            raise ObservationError("dishonest_claim")

    if mode == "direct":
        if blind_hides_identity is not None:
            raise ObservationError("dishonest_claim")
    elif blind_hides_identity is False:
        raise ObservationError("identity_exposed")
    elif blind_hides_identity is not None and blind_hides_identity is not True:
        raise ObservationError("dishonest_claim")

    return {
        "kind": "ip_retention",
        "readable": True,
        "stored": False,
        "mode": mode,
        "short_lived": True,
        "anonymity_from_relay": False,
    }
