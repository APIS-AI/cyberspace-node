"""Observe identity storage class.

protocol/specs/SPRAWL_REGISTRY_AND_STORAGE_SPEC_V1.md
Section 7 Identity Storage Classes.
Canonical, profile, and private_key name where identity data lives.
Private key material is local only. It is never exposed through a room
or runtime API, and it is never required for an ordinary room read.
A profile label and a display name are not proof.
This check never receives private key material, stores no record,
and calls no Solana.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_ACCEPTED = ("canonical", "profile", "private_key")


def _flag(value, code):
    if type(value) is not bool:
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_identity_storage_class(
    *,
    storage_class,
    exposed_through_room_api=False,
    required_for_room_read=False,
    includes_private_key=False,
    used_as_proof=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one identity storage class. Nothing is stored."""
    if type(storage_class) is not str or storage_class not in _ACCEPTED:
        raise ObservationError("bad_class")
    _flag(includes_private_key, "private_key")
    _flag(exposed_through_room_api, "exposed")
    _flag(required_for_room_read, "room_read")
    _flag(used_as_proof, "not_proof")
    _flag(holds_sol, "holds_sol")
    _flag(writes_balance, "writes_balance")
    _flag(routes_sol, "routes_sol")
    return {
        "kind": "identity_storage_class",
        "readable": True,
        "stored": False,
        "storage_class": storage_class,
        "local_only": storage_class == "private_key",
    }
