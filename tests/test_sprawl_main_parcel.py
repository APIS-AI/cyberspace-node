from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_main_parcel as main_parcel


def _parcels() -> list[dict[str, object]]:
    return [
        {"parcel_id": "parcel-main", "is_main": True},
        {"parcel_id": "parcel-side", "is_main": False},
    ]


def _check(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "node_id": "node-1",
        "parcels": _parcels(),
        "action": "comply",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return main_parcel.check_main_parcel(**body)  # type: ignore[arg-type]


def _refuses(code: str, **overrides: object) -> None:
    try:
        _check(**overrides)
    except main_parcel.MainParcelError as exc:
        assert exc.code == code
        assert isinstance(exc, Exception)
    else:
        raise AssertionError(code)


def test_one_main() -> None:
    seen = _check(
        parcels=[{"parcel_id": "parcel-main", "is_main": True}],
        action="comply",
    )
    assert seen == {
        "node_id": "node-1",
        "action": "comply",
        "main_parcel_id": "parcel-main",
        "would_delete": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "trusts_node_claim": False,
        "directory_listing_eligible": False,
        "listing_decided": False,
    }


def test_protected_delete() -> None:
    only_main = [{"parcel_id": "parcel-main", "is_main": True}]
    before = [dict(item) for item in only_main]
    try:
        main_parcel.check_main_parcel(
            node_id="node-1",
            parcels=only_main,
            action="delete",
        )
    except main_parcel.MainParcelError as exc:
        assert exc.code == "main_protected"
    else:
        raise AssertionError("main_protected")
    assert only_main == before

    with_side = [
        {"parcel_id": "parcel-main", "is_main": True, "delete": True},
        {"parcel_id": "parcel-side", "is_main": False},
    ]
    side_before = [dict(item) for item in with_side]
    try:
        main_parcel.check_main_parcel(
            node_id="node-1",
            parcels=with_side,
            action="delete",
        )
    except main_parcel.MainParcelError as exc:
        assert exc.code == "main_protected"
    else:
        raise AssertionError("main_protected")
    assert with_side == side_before
    assert any(item["parcel_id"] == "parcel-main" and item["is_main"] is True for item in with_side)


def test_non_main_delete_leaves_main() -> None:
    parcels = _parcels()
    seen = main_parcel.check_main_parcel(
        node_id="node-1",
        parcels=parcels,
        action="delete",
    )
    assert seen["would_delete"] is True
    assert seen["stored"] is False
    assert seen["main_parcel_id"] == "parcel-main"
    assert seen["parcel_id"] == "parcel-side"
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    assert seen["routes_sol"] is False
    assert parcels == [
        {"parcel_id": "parcel-main", "is_main": True},
        {"parcel_id": "parcel-side", "is_main": False},
    ]
    again = main_parcel.check_main_parcel(
        node_id="node-1",
        parcels=parcels,
        action="comply",
    )
    assert again["main_parcel_id"] == "parcel-main"


def test_missing_main() -> None:
    _refuses(
        "main_missing",
        parcels=[{"parcel_id": "parcel-side", "is_main": False}],
    )
    _refuses("main_missing", parcels=[])


def test_duplicate_main() -> None:
    _refuses(
        "main_duplicate",
        parcels=[
            {"parcel_id": "parcel-a", "is_main": True},
            {"parcel_id": "parcel-b", "is_main": True},
        ],
    )


def test_every_refusal_code() -> None:
    _refuses("id_missing", node_id="")
    _refuses("id_missing", node_id=None)
    _refuses("id_missing", node_id=1)
    _refuses(
        "id_missing",
        parcels=[{"parcel_id": "", "is_main": True}],
    )
    _refuses(
        "id_missing",
        parcels=[{"is_main": True}],
    )
    _refuses(
        "id_missing",
        parcels=[{"parcel_id": None, "is_main": True}],
    )
    _refuses("id_missing", parcels=None)
    _refuses(
        "main_missing",
        parcels=[{"parcel_id": "parcel-side", "is_main": False}],
        action="delete",
    )
    _refuses(
        "main_duplicate",
        parcels=[
            {"parcel_id": "parcel-a", "is_main": True},
            {"parcel_id": "parcel-b", "is_main": True},
            {"parcel_id": "parcel-c", "is_main": True},
        ],
    )
    _refuses(
        "main_protected",
        parcels=[{"parcel_id": "parcel-main", "is_main": True}],
        action="delete",
    )
    _refuses("bad_action", action="drop")
    _refuses("bad_action", action="")
    _refuses("bad_action", action=None)
    _refuses("holds_sol", holds_sol=True)
    _refuses("writes_balance", writes_balance=True)
    _refuses("routes_sol", routes_sol=True)


def test_keyword_only() -> None:
    try:
        main_parcel.check_main_parcel("node-1", [], "comply")  # type: ignore[misc]
    except TypeError:
        return
    raise AssertionError("keyword-only")


def test_module_writes_nothing() -> None:
    source = (NODE / "src" / "sprawl_main_parcel.py").read_text(encoding="utf-8")
    assert "open(" not in source
    assert "sqlite" not in source
    assert "import sprawl_" not in source
