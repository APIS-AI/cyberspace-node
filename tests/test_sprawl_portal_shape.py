"""Portal shape observation tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_portal_shape import ObservationError, check_portal_shape


def _expect(**overrides):
    kwargs = {"portal_id": "portal-1", "shape": "rectangle"}
    kwargs.update(overrides)
    return check_portal_shape(**kwargs)


def _record(shape, **overrides):
    observed = _expect(shape=shape, **overrides)
    assert observed == {
        "kind": "portal_shape",
        "readable": True,
        "stored": False,
        "symmetric": True,
        "balance": False,
        "portal_id": "portal-1",
        "shape": shape,
        "visual": overrides.get("visual", "closed"),
        "traversal": overrides.get("traversal", "deactivated"),
    }
    return observed


@pytest.mark.parametrize(
    "shape", ["point", "rectangle", "box", "circle", "cylinder"]
)
def test_every_shape(shape):
    _record(shape)


def test_open_deactivated_portal():
    observed = _record("rectangle", visual="open", traversal="deactivated")
    assert observed["visual"] == "open"
    assert observed["traversal"] == "deactivated"
    assert observed["readable"] is True


def test_fully_placed_activated_portal():
    observed = _record(
        "box",
        visual="open",
        traversal="activated",
        placed_source=True,
        placed_dest=True,
    )
    assert observed["traversal"] == "activated"
    assert observed["balance"] is False
    assert observed["stored"] is False


def test_fully_placed_deactivated_portal():
    _record(
        "circle",
        traversal="deactivated",
        placed_source=True,
        placed_dest=True,
    )


def test_unplaced_deactivated_portal():
    observed = _record(
        "point",
        placed_source=False,
        placed_dest=False,
        traversal="deactivated",
    )
    assert observed["traversal"] == "deactivated"
    assert observed["stored"] is False


def test_one_unplaced_end_stays_deactivated():
    _record(
        "cylinder",
        placed_source=True,
        placed_dest=False,
        traversal="deactivated",
    )
    _record(
        "cylinder",
        placed_source=False,
        placed_dest=True,
        traversal="deactivated",
    )


def _raises(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _expect(**overrides)
    assert caught.value.code == code


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"portal_id": ""}, "bad_portal"),
        ({"portal_id": "   "}, "bad_portal"),
        ({"portal_id": None}, "bad_portal"),
        ({"shape": "triangle"}, "bad_shape"),
        ({"shape": ""}, "bad_shape"),
        ({"symmetry": "offset"}, "asymmetric"),
        ({"symmetry": ""}, "asymmetric"),
        ({"visual": "ajar"}, "bad_visual"),
        ({"visual": ""}, "bad_visual"),
        ({"traversal": "active"}, "bad_traversal"),
        ({"traversal": ""}, "bad_traversal"),
        ({"open_means_traverse": True}, "open_means_traverse"),
        (
            {
                "traversal": "activated",
                "placed_source": False,
                "placed_dest": False,
            },
            "unplaced_active",
        ),
        (
            {
                "traversal": "activated",
                "placed_source": True,
                "placed_dest": False,
            },
            "unplaced_active",
        ),
        (
            {
                "traversal": "activated",
                "placed_source": False,
                "placed_dest": True,
            },
            "unplaced_active",
        ),
        ({"label_mode": "source_room"}, "bad_label"),
        ({"label_mode": ""}, "bad_label"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    ],
)
def test_refusals(overrides, code):
    _raises(code, **overrides)


def test_dishonest_claim_non_bool():
    _raises("dishonest_claim", holds_sol=1)
    _raises("dishonest_claim", writes_balance="no")
    _raises("dishonest_claim", routes_sol=None)
    _raises("dishonest_claim", placed_source="yes")
    _raises("dishonest_claim", placed_dest=0)
    _raises("dishonest_claim", open_means_traverse="false")


def test_positional_arguments_raise_type_error():
    with pytest.raises(TypeError):
        check_portal_shape("portal-1", "point")
