"""Observation check for the identity registry.

Tracks identity_id, a public key reference, a display handle, an anonymity
mode, and a trust origin. A display handle is not proof of identity.
Names are not proof. This check does not register an identity, open a
database, write a file, or call Solana.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _require_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _require_false(value, code):
    if type(value) is not bool:
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_identity_registry(
    *,
    identity_id,
    public_key_ref,
    display_handle,
    anonymity_mode,
    trust_origin,
    name_is_proof,
    includes_private_key,
    holds_sol,
    writes_balance,
    routes_sol,
):
    _require_text(identity_id, "bad_identity")
    _require_text(public_key_ref, "bad_key_ref")
    _require_text(display_handle, "bad_handle")
    if anonymity_mode not in ("public", "anonymous"):
        raise ObservationError("bad_anonymity")
    _require_text(trust_origin, "bad_trust")
    _require_false(name_is_proof, "name_as_proof")
    _require_false(includes_private_key, "private_key")
    _require_false(holds_sol, "holds_sol")
    _require_false(writes_balance, "writes_balance")
    _require_false(routes_sol, "routes_sol")
    return {
        "kind": "identity_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "identity_id": identity_id,
    }
