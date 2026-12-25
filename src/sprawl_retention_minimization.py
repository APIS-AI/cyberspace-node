"""Observe retention minimization for policy sections 2 and 3.

Metadata is habitat data. Metadata minimization is mandatory. Plaintext
minimization is not enough. This check does not retain private keys,
plaintext relay payloads, semantic relay content, indefinite history,
identity logs where a session identifier suffices, or a tracking profile.

Observation only. No I/O. No Solana. Nothing is stored.
"""


class ObservationError(Exception):
    """Local refusal of a retention-minimization claim."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_retention_minimization(
    *,
    retains_private_key=False,
    retains_plaintext_relay=False,
    retains_semantic_relay_content=False,
    retains_history_forever=False,
    logs_identity_where_session_suffices=False,
    merges_tracking_profile=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one retention-minimization claim.

    Keyword-only. A positional call raises TypeError. Every argument must
    be bool. Nothing is stored.
    """
    claims = (
        (retains_private_key, "private_key"),
        (retains_plaintext_relay, "plaintext"),
        (retains_semantic_relay_content, "semantic_content"),
        (retains_history_forever, "indefinite"),
        (logs_identity_where_session_suffices, "identity_log"),
        (merges_tracking_profile, "tracking_profile"),
        (holds_sol, "holds_sol"),
        (writes_balance, "writes_balance"),
        (routes_sol, "routes_sol"),
    )
    for claim, _code in claims:
        if type(claim) is not bool:
            raise ObservationError("dishonest_claim")
    for claim, code in claims:
        if claim:
            raise ObservationError(code)
    return {
        "kind": "retention_minimization",
        "readable": True,
        "stored": False,
        "minimized": True,
    }
