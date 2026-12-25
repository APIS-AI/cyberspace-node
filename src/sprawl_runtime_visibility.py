"""Observe a runtime visibility claim. Nothing is stored.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Moderation
visibility rule and Capability advertisement rule: moderation visibility is
tied to a real logged-in participant. It is not anonymous observation. Node
owners and moderators remain visible in node presence. Ordinary participants
are limited to their current room. Permission checks happen before manifest
delivery. A permission-gated capability is not advertised.

This function does not deliver a manifest, does not store anything, opens no
file, socket, database, or clock, calls no Solana, and returns no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a local observation check. Reason is ``code``."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_VIEWERS = {"owner", "moderator", "participant", "anonymous"}
_SCOPES = {"room", "node"}
_ADVERTISED = {"permitted", "gated"}
_VISIBLE_STAFF = {"owner", "moderator"}


def check_runtime_visibility(
    *,
    viewer: str,
    scope: str,
    visible: bool,
    advertised: str,
) -> dict:
    """Check one runtime visibility claim. Keyword-only. Stores nothing.

    protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Moderation
    visibility rule and Capability advertisement rule: moderation visibility is
    tied to a real logged-in participant. It is not anonymous observation. Node
    owners and moderators remain visible in node presence. Ordinary participants
    are limited to their current room. Permission checks happen before manifest
    delivery. A permission-gated capability is not advertised.

    This function does not deliver a manifest, does not store anything, opens
    no file, socket, database, or clock, calls no Solana, and returns no
    balance.
    """
    if not isinstance(viewer, str) or viewer == "":
        raise ObservationError("viewer_missing")
    if not isinstance(scope, str) or scope == "":
        raise ObservationError("scope_missing")
    if not isinstance(advertised, str) or advertised == "":
        raise ObservationError("advertised_missing")
    if visible is not True and visible is not False:
        raise ObservationError("dishonest_claim")
    if viewer not in _VIEWERS:
        raise ObservationError("viewer_unknown")
    if scope not in _SCOPES:
        raise ObservationError("scope_unknown")
    if advertised not in _ADVERTISED:
        raise ObservationError("advertised_unknown")
    if viewer == "anonymous":
        raise ObservationError("anonymous_observation")
    if advertised == "gated":
        raise ObservationError("not_advertised")
    if viewer in _VISIBLE_STAFF and visible is False:
        raise ObservationError("moderator_hidden")
    if viewer == "participant" and scope == "node":
        raise ObservationError("room_limited")
    return {
        "accepted": True,
        "viewer": viewer,
        "scope": scope,
        "stored": False,
    }
