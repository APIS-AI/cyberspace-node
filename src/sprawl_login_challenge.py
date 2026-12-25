"""Observe a node-bound login challenge.

A login challenge is single-use, has an explicit TTL, and is bound to
one node. Registry key ownership and node session activation stay
distinct. Observation only: nothing is signed, no signature is verified,
no token is issued, nothing is stored, and Solana is not called.
"""


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _nonempty_str(value: object) -> bool:
    return type(value) is str and value != ""


def _unix_time(value: object) -> bool:
    return type(value) is int


def check_login_challenge(
    *,
    node_id: object,
    nonce: object,
    issued_at: object,
    expires_at: object,
    now: object,
    bound_node_id: object,
    used: object = False,
    registry_owns_key: object = True,
    node_owns_session: object = True,
    session_is_ownership: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Read one login challenge. Keyword-only. Nothing is stored."""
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

    if not _nonempty_str(node_id) or not _nonempty_str(bound_node_id):
        raise ObservationError("missing_node")
    if not _nonempty_str(nonce):
        raise ObservationError("missing_nonce")
    if (
        not _unix_time(issued_at)
        or not _unix_time(expires_at)
        or not _unix_time(now)
    ):
        raise ObservationError("bad_time")
    if expires_at <= issued_at:
        raise ObservationError("missing_ttl")
    if bound_node_id != node_id:
        raise ObservationError("wrong_node")
    if used is True:
        raise ObservationError("reused")
    if now >= expires_at:
        raise ObservationError("expired")
    if registry_owns_key is not True:
        raise ObservationError("ownership_unproven")
    if node_owns_session is not True:
        raise ObservationError("session_unproven")
    if session_is_ownership is True:
        raise ObservationError("session_is_ownership")

    return {
        "kind": "login_challenge",
        "readable": True,
        "stored": False,
        "signed": False,
        "token_issued": False,
        "single_use": True,
        "node_id": node_id,
    }
