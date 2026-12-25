"""Observe an authority bootstrap claim.

Observation only. Nothing is stored. No authority record is written.
No key is generated. Solana is not called. Authority identities are the
strings Kimmy and Chad. The reserved surname is APIS. Authority key
handling is stricter than an ordinary participant key. This check does
not grant authority.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_authority_bootstrap(
    *,
    authority_identity,
    surname="APIS",
    ordinary_participant=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one authority bootstrap claim. The result is not stored."""
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    if holds_sol is not False or writes_balance is not False or routes_sol is not False:
        raise ObservationError("dishonest_claim")
    if authority_identity != "Kimmy" and authority_identity != "Chad":
        raise ObservationError("not_authority")
    if surname != "APIS":
        raise ObservationError("bad_surname")
    if ordinary_participant is True:
        raise ObservationError("ordinary_key")
    return {
        "kind": "authority_bootstrap",
        "readable": True,
        "stored": False,
        "stricter_than_participant": True,
        "authority_identity": authority_identity,
        "surname": "APIS",
    }
