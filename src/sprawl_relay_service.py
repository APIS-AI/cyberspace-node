"""Observe a relay service record.

protocol/specs/SPRAWL_RELAY_TECH_SPEC_V1.md sections 5, 6, and 9.

A relay service record names the service and its qualification mode.
A relay service identity is not a canonical social identity. Canonical
social identity is not required to operate a relay. The relay does not
issue canonical identity.

Observation only. This module does not register a relay and does not
store a key. It writes nothing, calls no Solana, and does not import
the node runtime or any other sprawl module. It does not echo the
public key.
"""

from __future__ import annotations

_MODES = frozenset({"official", "community", "private", "delisted"})
_PUBLIC = frozenset({"official", "community"})


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _require_text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("field_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_relay_service(
    *,
    relay_id: object,
    relay_name: object,
    relay_key_id: object,
    public_key: object,
    status: object,
    geographic_region: object,
    software_version: object,
    health_url: object,
    operator_contact: object,
    created_at: object,
    updated_at: object,
    qualification_mode: object,
    requires_social_identity: object = False,
    service_identity_is_social: object = False,
    issues_identity: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    stores_key: object = False,
) -> dict[str, object]:
    """Read one relay service record. Keyword-only. Nothing is stored."""
    seen_id = _require_text(relay_id)
    _require_text(relay_name)
    _require_text(relay_key_id)
    _require_text(public_key)
    _require_text(status)
    _require_text(geographic_region)
    _require_text(software_version)
    _require_text(health_url)
    _require_text(operator_contact)
    _require_text(created_at)
    _require_text(updated_at)

    if type(qualification_mode) is not str or qualification_mode not in _MODES:
        raise ObservationError("bad_qualification")

    _refuse_when_true(requires_social_identity, "social_identity")
    _refuse_when_true(service_identity_is_social, "social_identity")
    _refuse_when_true(issues_identity, "issues_identity")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    _refuse_when_true(stores_key, "stores_key")

    public = qualification_mode in _PUBLIC
    return {
        "kind": "relay_service",
        "readable": True,
        "stored": False,
        "qualified": public,
        "public_listing": public,
        "relay_id": seen_id,
        "qualification_mode": qualification_mode,
    }
