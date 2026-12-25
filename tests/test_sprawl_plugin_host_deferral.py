"""A host-API deferral stays out of V1. This check does not build it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_host_deferral import ObservationError, check_plugin_host_deferral


def test_marketplace_economics_are_not_a_balance() -> None:
    observed = check_plugin_host_deferral(item="marketplace_economics")
    assert observed == {
        "kind": "plugin_host_deferral",
        "readable": True,
        "stored": False,
        "deferred": True,
        "v1": False,
        "balance": False,
        "item": "marketplace_economics",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize(
    "item",
    (
        "poa_reputation",
        "marketplace_economics",
        "cross_node_federation",
        "plugin_relay_transport",
        "mandatory_alh",
        "full_ghosting",
        "upgrade_rollback",
    ),
)
def test_each_named_item_stays_deferred(item: str) -> None:
    observed = check_plugin_host_deferral(item=item)
    assert observed["item"] == item
    assert observed["v1"] is False
    assert observed["balance"] is False


@pytest.mark.parametrize("item", ("", "solana", "internal_economy", None))
def test_the_item_is_one_of_the_deferrals(item: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_deferral(item=item)
    assert caught.value.code == "bad_item"


def test_implementing_a_deferral_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_deferral(item="mandatory_alh", implements=True)
    assert caught.value.code == "deferred"


def test_a_deferral_is_not_a_balance() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_deferral(item="poa_reputation", balance=True)
    assert caught.value.code == "not_a_balance"


def test_marketplace_economics_are_not_a_later_ledger() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_deferral(item="marketplace_economics", later_payment=True)
    assert caught.value.code == "not_a_ledger"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_deferral(item="full_ghosting", **{field: True})
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    ("implements", "balance", "later_payment", "holds_sol", "writes_balance", "routes_sol"),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_deferral(item="upgrade_rollback", **{field: claim})
    assert caught.value.code == field
