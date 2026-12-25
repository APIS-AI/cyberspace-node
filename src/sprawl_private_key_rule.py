"""Observe whether a private key stays on the local client.

Nothing is stored. No key is read, generated, or written. No signature is
checked. No socket is opened. No Solana call is made.
"""


class ObservationError(Exception):
    """Local refusal of a private-key rule observation."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_private_key_rule(
    *,
    holder,
    uploaded_to=None,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Return the local-only observation, or refuse with ObservationError."""
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    if (
        holds_sol is not False
        or writes_balance is not False
        or routes_sol is not False
    ):
        raise ObservationError("dishonest_claim")
    if holder != "local_client":
        raise ObservationError("not_local")
    if uploaded_to is None:
        return {
            "kind": "private_key_rule",
            "readable": True,
            "stored": False,
            "local_only": True,
            "registry_has_private": False,
        }
    if uploaded_to == "registry":
        raise ObservationError("uploaded_registry")
    if uploaded_to == "node":
        raise ObservationError("uploaded_node")
    if uploaded_to == "room":
        raise ObservationError("uploaded_room")
    if uploaded_to == "klaw":
        raise ObservationError("uploaded_klaw")
    raise ObservationError("uploaded")
