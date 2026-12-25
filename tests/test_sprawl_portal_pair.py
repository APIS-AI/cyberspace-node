"""Portal pair observation: placement, labels, shape, view, cooldown, capacity, fee."""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_portal_pair import PortalPairError, check_portal_pair


def _observe(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "portal_id": "portal-1",
        "source_placed": True,
        "destination_placed": True,
        "source_room_name": "Hall",
        "destination_room_name": "Garden",
        "source_label": None,
        "destination_label": None,
        "shape": "axis_aligned_rectangle",
        "symmetry_mode": "matched",
        "visual_state": "open",
        "traversal_state": "activated",
        "viewer_has_access": True,
        "source_cooldown": 0,
        "destination_cooldown": 0,
        "source_capacity_mode": "unlimited",
        "destination_capacity_mode": "unlimited",
        "source_capacity_limit": None,
        "destination_capacity_limit": None,
        "traversing": False,
        "fee_due": False,
        "paid": False,
        "destination_available": True,
        "fail_state": None,
        "discoverability": "visible_on_map",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return check_portal_pair(**fields)  # type: ignore[arg-type]


def _quiet(result: dict[str, object]) -> None:
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["charged"] is False
    assert "signature" not in result


def test_unplaced_end_is_unusable_and_unpaired() -> None:
    for overrides in (
        {"source_placed": False},
        {"destination_placed": False},
        {"source_placed": False, "destination_placed": False},
    ):
        observed = _observe(**overrides)
        assert observed["usable"] is False
        assert observed["effective_traversal"] == "deactivated"
        assert observed["traversal_state"] == "activated"
        assert observed["fail_state"] == "unpaired"
        assert observed["traversable"] is False
        _quiet(observed)


def test_default_label_names_the_room_on_the_other_side() -> None:
    observed = _observe()
    source = observed["source"]
    destination = observed["destination"]
    assert isinstance(source, dict)
    assert isinstance(destination, dict)
    assert source["label"] == "Garden"
    assert source["default_label"] is True
    assert destination["label"] == "Hall"
    assert destination["default_label"] is True
    assert observed["source_label"] == "Garden"
    assert observed["destination_label"] == "Hall"
    overridden = _observe(source_label="Side gate", destination_label="Back stair")
    source = overridden["source"]
    destination = overridden["destination"]
    assert isinstance(source, dict)
    assert isinstance(destination, dict)
    assert source["label"] == "Side gate"
    assert source["default_label"] is False
    assert destination["label"] == "Back stair"
    assert destination["default_label"] is False


@pytest.mark.parametrize(
    "shape",
    ["point", "axis_aligned_rectangle", "axis_aligned_box", "circle", "cylinder"],
)
def test_matched_shapes_use_one_footprint(shape: str) -> None:
    observed = _observe(shape=shape)
    source = observed["source"]
    destination = observed["destination"]
    assert observed["shape"] == shape
    assert observed["symmetry_mode"] == "matched"
    assert isinstance(source, dict)
    assert isinstance(destination, dict)
    assert source["shape"] == shape
    assert destination["shape"] == shape


def test_see_through_requires_open_and_access() -> None:
    blocked = _observe(viewer_has_access=False)
    assert blocked["see_through"] is False
    assert blocked["traversable"] is False
    closed = _observe(visual_state="closed")
    assert closed["see_through"] is False
    assert closed["traversable"] is True
    opened = _observe()
    assert opened["see_through"] is True
    assert opened["traversable"] is True


def test_longer_cooldown_wins() -> None:
    assert _observe(source_cooldown=4, destination_cooldown=9)["cooldown"] == 9
    assert _observe(source_cooldown=9, destination_cooldown=4)["cooldown"] == 9
    assert _observe(source_cooldown=2, destination_cooldown=2)["cooldown"] == 2


def test_stricter_capacity_wins() -> None:
    single = _observe(
        source_capacity_mode="unlimited",
        destination_capacity_mode="single_file",
    )
    assert single["capacity_mode"] == "single_file"
    assert single["capacity_limit"] is None
    counted = _observe(
        source_capacity_mode="single_file",
        destination_capacity_mode="bounded_count",
        destination_capacity_limit=3,
    )
    assert counted["capacity_mode"] == "bounded_count"
    assert counted["capacity_limit"] == 3
    smaller = _observe(
        source_capacity_mode="bounded_count",
        source_capacity_limit=5,
        destination_capacity_mode="bounded_count",
        destination_capacity_limit=2,
    )
    assert smaller["capacity_mode"] == "bounded_count"
    assert smaller["capacity_limit"] == 2
    ignored = _observe(source_capacity_mode="single_file", source_capacity_limit=-1)
    assert ignored["capacity_mode"] == "single_file"


def test_visibility_does_not_charge_a_fee() -> None:
    observed = _observe(traversing=False, fee_due=True, paid=False)
    assert observed["fee_evaluated"] is False
    assert observed["fail_state"] is None
    assert observed["traversable"] is True
    assert observed["see_through"] is True
    _quiet(observed)


def test_unpaid_traversal_moves_no_sol() -> None:
    observed = _observe(traversing=True, fee_due=True, paid=False)
    assert observed["fee_evaluated"] is True
    assert observed["fail_state"] == "unpaid"
    assert observed["traversable"] is False
    _quiet(observed)
    settled = _observe(traversing=True, fee_due=True, paid=True)
    assert settled["fee_evaluated"] is True
    assert settled["fail_state"] is None
    assert settled["traversable"] is True
    _quiet(settled)


def test_unpaid_is_reported_when_nobody_is_traversing() -> None:
    observed = _observe(fail_state="unpaid", traversing=False, fee_due=False, paid=True)
    assert observed["fail_state"] == "unpaid"
    assert observed["traversable"] is False
    _quiet(observed)


def test_two_nodes_stay_one_pair() -> None:
    observed = _observe(
        source_node_id="node-hall",
        destination_node_id="node-garden",
    )
    assert observed["cross_node"] is True
    assert observed["source_node_id"] == "node-hall"
    assert observed["destination_node_id"] == "node-garden"
    assert observed["portal_id"] == "portal-1"
    assert observed["charged"] is False
    same = _observe(source_node_id="node-hall", destination_node_id="node-hall")
    assert same["cross_node"] is False
    unnamed = _observe()
    assert unnamed["cross_node"] is False
    assert unnamed["source_node_id"] is None
    with pytest.raises(PortalPairError) as caught:
        _observe(same_node_only=True)
    assert caught.value.code == "same_node_only"
    with pytest.raises(PortalPairError) as missing:
        _observe(source_node_id="node-hall")
    assert missing.value.code == "node_missing"
    with pytest.raises(PortalPairError) as blank:
        _observe(destination_node_id="")
    assert blank.value.code == "id_missing"


def test_check_portal_pair_is_keyword_only() -> None:
    params = inspect.signature(check_portal_pair).parameters
    assert all(item.kind is inspect.Parameter.KEYWORD_ONLY for item in params.values())
    with pytest.raises(TypeError):
        check_portal_pair("portal-1")  # type: ignore[misc]


@pytest.mark.parametrize(
    ("code", "overrides"),
    [
        ("id_missing", {"portal_id": ""}),
        ("id_missing", {"portal_id": None}),
        ("bad_shape", {"shape": "mesh"}),
        ("asymmetric", {"symmetry_mode": "mirrored"}),
        ("bad_visual", {"visual_state": "ajar"}),
        ("bad_traversal", {"traversal_state": "locked"}),
        ("bad_discoverability", {"discoverability": "secret"}),
        ("negative_cooldown", {"source_cooldown": -1}),
        ("negative_cooldown", {"destination_cooldown": -5}),
        ("bad_capacity", {"source_capacity_mode": "many"}),
        (
            "bad_capacity",
            {
                "destination_capacity_mode": "bounded_count",
                "destination_capacity_limit": None,
            },
        ),
        (
            "bad_capacity",
            {"source_capacity_mode": "bounded_count", "source_capacity_limit": 0},
        ),
        (
            "bad_capacity",
            {"source_capacity_mode": "bounded_count", "source_capacity_limit": -2},
        ),
        ("access_denied", {"traversing": True, "viewer_has_access": False}),
        ("destination_unavailable", {"traversing": True, "destination_available": False}),
        ("broken", {"fail_state": "broken"}),
        ("broken", {"fail_state": "broken", "traversing": True}),
        ("out_of_order", {"fail_state": "out_of_order"}),
        ("out_of_order", {"fail_state": "out_of_order", "traversing": True}),
        ("unpaid", {"fail_state": "unpaid", "traversing": True, "paid": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    ],
)
def test_refusal_codes(code: str, overrides: dict[str, object]) -> None:
    with pytest.raises(PortalPairError) as caught:
        _observe(**overrides)
    assert caught.value.code == code
