"""Observation of the identity-registry boundary.

Purpose and governing rules are SPRAWL_IDENTITY_REGISTRY_TECH_SPEC_V1.md
sections 1 through 3. This module only observes a claim. It does not
import, perform I/O, touch Solana, or store anything. The registry does
not replace node login.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_registry_boundary(
    *,
    issues_session_token=False,
    tracks_room_membership=False,
    routes_messages=False,
    runs_plugins=False,
    tracks_world_location=False,
    private_key_local=True,
    names_are_proof=False,
    requires_klaw=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    claims = (
        issues_session_token,
        tracks_room_membership,
        routes_messages,
        runs_plugins,
        tracks_world_location,
        private_key_local,
        names_are_proof,
        requires_klaw,
        holds_sol,
        writes_balance,
        routes_sol,
    )
    for claim in claims:
        if type(claim) is not bool:
            raise ObservationError("dishonest_claim")

    if issues_session_token:
        raise ObservationError("session_token")
    if tracks_room_membership:
        raise ObservationError("room_membership")
    if routes_messages:
        raise ObservationError("routes_messages")
    if runs_plugins:
        raise ObservationError("runs_plugins")
    if tracks_world_location:
        raise ObservationError("world_location")
    if not private_key_local:
        raise ObservationError("private_key")
    if names_are_proof:
        raise ObservationError("name_as_proof")
    if requires_klaw:
        raise ObservationError("requires_klaw")
    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")

    return {
        "kind": "registry_boundary",
        "readable": True,
        "stored": False,
        "issues_login": False,
        "names_are_proof": False,
        "standalone": True,
    }
