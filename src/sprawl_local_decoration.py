"""Local decoration observation.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md section 3.3.
A local decoration is allowed when it is not presented as a canonical badge
and is visually or semantically distinguishable. Profile inventory visibility
needs local scope. The house example is a node-owner mark shown only while
present on a node they own. This function does not decide shield rent.
Shield and star are unknown kinds here.
"""

from __future__ import annotations

_KINDS = {"house", "title", "label", "theme"}
_SCOPES = {"local", "none"}


class ObservationError(Exception):
    """Rejected local-decoration observation."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_local_decoration(
    *,
    kind: str,
    presented_as_canonical: bool,
    distinguishable: bool,
    profile_scope: str,
) -> dict:
    """Observe one local decoration claim.

    Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
    section 3.3. A local decoration is allowed when it is not presented as
    a canonical badge and is visually or semantically distinguishable.
    Profile inventory visibility needs local scope. The house example is a
    node-owner mark shown only while present on a node they own. This
    function does not decide shield rent.

    Writes nothing, stores nothing, and opens no file, socket, database,
    or clock. Calls no Solana and returns no balance.
    """
    if not isinstance(kind, str) or kind == "":
        raise ObservationError("kind_missing")
    if not isinstance(profile_scope, str) or profile_scope == "":
        raise ObservationError("scope_missing")
    if (
        presented_as_canonical is not True
        and presented_as_canonical is not False
    ) or (
        distinguishable is not True and distinguishable is not False
    ):
        raise ObservationError("dishonest_claim")
    if kind not in _KINDS:
        raise ObservationError("kind_unknown")
    if presented_as_canonical is True:
        raise ObservationError("canonical_spoof")
    if distinguishable is False:
        raise ObservationError("not_distinguishable")
    if profile_scope == "canonical":
        raise ObservationError("scope_spoof")
    if profile_scope not in _SCOPES:
        raise ObservationError("scope_unknown")
    return {"accepted": True, "kind": kind, "scope": profile_scope}
