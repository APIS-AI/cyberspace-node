"""Observe relay hop transport. Does not encrypt and does not open a socket.

Hop transport security is separate from inner payload secrecy. A relay may
forward a payload and must not interpret it. Relay-to-relay multi-hop is
deferred.
"""

from __future__ import annotations

_OBSERVABLE_HOPS = frozenset({"client_relay", "relay_node"})


class ObservationError(Exception):
    """Refusal from a relay-transport observation. `.code` is the stable reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_relay_transport(
    *,
    hop: str,
    hop_secured: bool,
    inner_encrypted: bool,
    relay_can_forward: bool,
    relay_can_decrypt: bool,
    relay_can_interpret: bool,
    plaintext_on_relay: bool,
    holds_sol: bool,
    writes_balance: bool,
    routes_sol: bool,
) -> dict[str, object]:
    """Observe one hop. Keyword-only. Returns the boundary, or refuses it."""
    if hop not in _OBSERVABLE_HOPS:
        raise ObservationError("deferred_hop")
    if hop_secured is not True:
        raise ObservationError("hop_open")
    if inner_encrypted is not True:
        raise ObservationError("inner_open")
    if relay_can_forward is not True:
        raise ObservationError("cannot_forward")
    if relay_can_decrypt is True or relay_can_interpret is True:
        raise ObservationError("can_interpret")
    if plaintext_on_relay is True:
        raise ObservationError("plaintext")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "relay_transport",
        "readable": True,
        "stored": False,
        "hop": hop,
        "can_forward": True,
        "can_interpret": False,
    }
