"""Observe signed-flow field presence.

A signed flow names identity_id, key_id, key_type, a proof payload, a nonce,
and a timestamp. Nothing is signed, verified, or stored. No Solana call is
made. Recovery, biometrics, DM encryption, a plugin trust web, and guardian
recovery are deferred.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_signed_flow_fields(
    *,
    identity_id,
    key_id,
    key_type,
    proof_payload,
    nonce,
    timestamp,
    deferred=None,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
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
    if deferred is not None:
        raise ObservationError("deferred")
    if (
        not isinstance(identity_id, str)
        or identity_id == ""
        or not isinstance(key_id, str)
        or key_id == ""
        or not isinstance(key_type, str)
        or key_type == ""
        or not isinstance(proof_payload, str)
        or proof_payload == ""
        or not isinstance(nonce, str)
        or nonce == ""
    ):
        raise ObservationError("missing_field")
    if isinstance(timestamp, bool) or not isinstance(timestamp, int):
        raise ObservationError("missing_field")
    return {
        "kind": "signed_flow_fields",
        "readable": True,
        "stored": False,
        "signed": False,
    }
