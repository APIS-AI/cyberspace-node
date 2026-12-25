"""An event id can be acknowledged. This check does not acknowledge it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_event_ack import ObservationError, check_plugin_event_ack


def _row(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "bouncer",
        "event_id": "event-1",
        "delivered": True,
        "tolerates_duplicates": True,
    }
    payload.update(overrides)
    return payload


def test_a_delivered_event_is_not_marked_handled() -> None:
    observed = check_plugin_event_ack(**_row())
    assert observed == {
        "kind": "plugin_event_ack",
        "readable": True,
        "stored": False,
        "joins": False,
        "acked": False,
        "at_least_once": True,
        "tolerates_duplicates": True,
        "plugin_id": "bouncer",
        "event_id": "event-1",
        "delivered": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_the_event_is_one_the_host_delivered() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_event_ack(**_row(delivered=False))
    assert caught.value.code == "not_delivered"


def test_a_duplicate_is_tolerated() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_event_ack(**_row(tolerates_duplicates=False))
    assert caught.value.code == "tolerate_duplicates"


def test_rejecting_a_duplicate_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_event_ack(**_row(rejects_duplicate=True))
    assert caught.value.code == "tolerate_duplicates"


@pytest.mark.parametrize("blank", ("", None))
def test_the_event_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_event_ack(**_row(event_id=blank))
    assert caught.value.code == "event_id_missing"


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_event_ack(**_row(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("acks", "does_not_ack"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_event_ack(**_row(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "delivered",
        "tolerates_duplicates",
        "acks",
        "rejects_duplicate",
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
        check_plugin_event_ack(**_row(**{field: claim}))
    assert caught.value.code == field
