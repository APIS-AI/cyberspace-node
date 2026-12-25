"""Provenance root refusals and one accepted root for each root type."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_provenance_root import ProvenanceRootError, check_provenance_root


def _accept(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "asset_class": "item_instance",
        "asset_id": "asset-1",
        "root_event_id": "evt-root-1",
        "root_type": "minted",
        "existing_root": False,
    }
    fields.update(overrides)
    return check_provenance_root(**fields)


def _refuses(code: str, **overrides: object) -> None:
    with pytest.raises(ProvenanceRootError) as caught:
        _accept(**overrides)
    assert caught.value.code == code


def test_bad_asset() -> None:
    _refuses("bad_asset", asset_class="definition")


def test_empty_asset_id() -> None:
    _refuses("id_missing", asset_id="")


def test_empty_root_event_id() -> None:
    _refuses("id_missing", root_event_id="")


def test_bad_root() -> None:
    _refuses("bad_root", root_type="transferred")


def test_second_root() -> None:
    _refuses("second_root", existing_root=True)


def test_root_erased() -> None:
    _refuses("root_erased", destroyed=True, root_kept=False)


def test_sol_split() -> None:
    _refuses("sol_split", computes_split=True)


_ROOT_TYPES = (
    "minted",
    "crafted",
    "imported",
    "bridge_unwrapped",
    "attached_good_issued",
)


@pytest.mark.parametrize("root_type", _ROOT_TYPES)
def test_accepted_root(root_type: str) -> None:
    asset_class = "attached_good" if root_type == "attached_good_issued" else "item_instance"
    result = _accept(
        asset_class=asset_class,
        asset_id="asset-" + root_type,
        root_event_id="evt-" + root_type,
        root_type=root_type,
    )
    assert result == {
        "kind": "provenance_root",
        "event": "provenance.root_created",
        "asset_class": asset_class,
        "asset_id": "asset-" + root_type,
        "root_event_id": "evt-" + root_type,
        "root_type": root_type,
        "one_root": True,
        "readable": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_destroyed_asset_stays_readable() -> None:
    result = _accept(destroyed=True, root_kept=True)
    assert result["one_root"] is True
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["event"] == "provenance.root_created"


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_provenance_root("item_instance", "asset-1", "evt-1", "minted", False)
