"""A resident may name a removal. This check does not remove it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_unsubscribe import ObservationError, check_plugin_unsubscribe


def _row(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "bouncer",
        "subscription_id": "sub-1",
        "resident": True,
        "reason": "cleanup",
    }
    payload.update(overrides)
    return payload


def test_a_resident_removal_stays_unread() -> None:
    observed = check_plugin_unsubscribe(**_row())
    assert observed == {
        "kind": "plugin_unsubscribe",
        "readable": True,
        "stored": False,
        "joins": False,
        "removed": False,
        "resident": True,
        "plugin_id": "bouncer",
        "subscription_id": "sub-1",
        "reason": "cleanup",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize("reason", ("cleanup", "permission_change", "disable"))
def test_the_removal_is_for_a_named_cause(reason: str) -> None:
    observed = check_plugin_unsubscribe(**_row(reason=reason))
    assert observed["reason"] == reason
    assert observed["removed"] is False


def test_a_one_shot_session_is_unsupported() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_unsubscribe(**_row(resident=False))
    assert caught.value.code == "unsupported_op"


@pytest.mark.parametrize("reason", ("", "quit", None))
def test_the_cause_is_one_of_the_three(reason: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_unsubscribe(**_row(reason=reason))
    assert caught.value.code == "bad_reason"


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_unsubscribe(**_row(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize("blank", ("", None))
def test_the_subscription_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_unsubscribe(**_row(subscription_id=blank))
    assert caught.value.code == "subscription_id_missing"


def test_an_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_unsubscribe(**_row(subscription_id=1))
    assert caught.value.code == "subscription_id_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("removes", "does_not_remove"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_unsubscribe(**_row(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    ("resident", "removes", "joins", "stores", "holds_sol", "writes_balance", "routes_sol"),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_unsubscribe(**_row(**{field: claim}))
    assert caught.value.code == field
