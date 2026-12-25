"""A permission row is the host's view. This check does not grant it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_permissions import ObservationError, check_plugin_permissions


def _row(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "bouncer",
        "permission_id": "room.join_request_decide",
        "state": "granted",
        "required": True,
        "reason_if_blocked": "",
    }
    payload.update(overrides)
    return payload


def test_a_granted_row_names_no_block_reason() -> None:
    observed = check_plugin_permissions(**_row())
    assert observed == {
        "kind": "plugin_permissions",
        "readable": True,
        "stored": False,
        "joins": False,
        "grants": False,
        "revokes": False,
        "prompts": False,
        "plugin_id": "bouncer",
        "permission_id": "room.join_request_decide",
        "state": "granted",
        "required": True,
        "reason_if_blocked": "",
        "granted": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize("state", ("requested", "denied", "revoked"))
def test_a_blocked_row_names_permission_not_granted(state: str) -> None:
    observed = check_plugin_permissions(
        **_row(state=state, reason_if_blocked="permission_not_granted")
    )
    assert observed["state"] == state
    assert observed["granted"] is False
    assert observed["reason_if_blocked"] == "permission_not_granted"
    assert observed["grants"] is False


def test_a_permission_may_be_optional() -> None:
    observed = check_plugin_permissions(**_row(required=False))
    assert observed["required"] is False


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


def test_a_plugin_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize("blank", ("", None))
def test_the_permission_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(permission_id=blank))
    assert caught.value.code == "permission_id_missing"


@pytest.mark.parametrize("state", ("", "active", "prompt", None))
def test_the_state_is_a_ledger_state(state: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(state=state))
    assert caught.value.code == "bad_state"


def test_a_granted_row_does_not_carry_a_reason() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(reason_if_blocked="permission_not_granted"))
    assert caught.value.code == "reason_present"


def test_a_blocked_row_names_the_reason() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(state="denied", reason_if_blocked=""))
    assert caught.value.code == "reason_missing"


def test_a_blocked_reason_is_permission_not_granted() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(state="revoked", reason_if_blocked="no"))
    assert caught.value.code == "bad_reason"


def test_a_reason_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(reason_if_blocked=None))
    assert caught.value.code == "reason_if_blocked"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("grants", "does_not_grant"),
        ("revokes", "does_not_revoke"),
        ("prompts", "does_not_prompt"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "required",
        "grants",
        "revokes",
        "prompts",
        "joins",
        "stores",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_permissions(**_row(**{field: claim}))
    assert caught.value.code == field
