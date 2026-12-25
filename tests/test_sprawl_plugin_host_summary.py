"""The summary is eight lines. It does not add a surface."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_host_summary import (
    ObservationError,
    check_plugin_host_summary,
)


_ITEMS = (
    "scoped signal subscriptions",
    "buffered event intake",
    "inspect surfaces",
    "declared action execution",
    "plugin-local storage",
    "explicit permissions",
    "trust-tier visibility",
    "lifecycle and termination events",
)


def _expect(code: str, **overrides: object) -> None:
    payload: dict[str, object] = {"item": "scoped signal subscriptions"}
    payload.update(overrides)
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_summary(**payload)
    assert caught.value.code == code


def _observation(**overrides: object) -> dict[str, object]:
    result = {
        "kind": "plugin_host_summary",
        "readable": True,
        "stored": False,
        "joins": False,
        "narrow": True,
        "adds_surface": False,
        "future": False,
        "item": "scoped signal subscriptions",
        "items": _ITEMS,
        "sections": "4-12",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    result.update(overrides)
    return result


@pytest.mark.parametrize("item", _ITEMS)
def test_each_line_is_the_narrow_list(item: str) -> None:
    result = check_plugin_host_summary(item=item)
    assert result == _observation(item=item)
    assert result["items"] == _ITEMS
    assert len(result["items"]) == 8


def test_explicit_false_flags() -> None:
    result = check_plugin_host_summary(
        item="plugin-local storage",
        adds_surface=False,
        carries_future=False,
        denies_narrow=False,
        joins=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert result == _observation(item="plugin-local storage")


def test_the_summary_does_not_add_a_surface() -> None:
    _expect("does_not_add", adds_surface=True)


def test_the_summary_is_not_the_future() -> None:
    _expect("not_the_future", item="inspect surfaces", carries_future=True)


def test_the_list_stays_narrow() -> None:
    _expect("is_narrow", denies_narrow=True)


@pytest.mark.parametrize(
    "item",
    (
        "inspect.get",
        "marketplace economics",
        "room.on_message",
        "scoped signal subscription",
        "Scoped signal subscriptions",
    ),
)
def test_a_line_outside_the_eight_is_not_in_the_summary(item: str) -> None:
    _expect("not_in_summary", item=item, adds_surface=True)


@pytest.mark.parametrize(
    "item",
    ("", " scoped signal subscriptions", "scoped signal subscriptions ", None, 1),
)
def test_bad_item(item: object) -> None:
    _expect("bad_item", item=item)


def test_does_not_join() -> None:
    _expect("does_not_join", joins=True)


def test_holds_sol() -> None:
    _expect("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _expect("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _expect("routes_sol", routes_sol=True)


@pytest.mark.parametrize(
    "field",
    (
        "adds_surface",
        "carries_future",
        "denies_narrow",
        "joins",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("value", (1, "yes", None))
def test_dishonest_claim(field: str, value: object) -> None:
    _expect(field, **{field: value})


def test_shape_before_a_claim() -> None:
    _expect("bad_item", item="", adds_surface=True)
    _expect("not_in_summary", item="marketplace economics", carries_future=True)


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        check_plugin_host_summary("inspect surfaces")
