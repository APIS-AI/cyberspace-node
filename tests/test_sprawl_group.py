"""Group observation: core substrate, local or network, nothing stored."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_group import GroupError, check_group


def _call(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "group_id": "g-local",
        "group_key": "owners",
        "group_scope": "local",
        "display_name": "Owners",
        "owner_identity_id": "id-owner",
        "default_room_id": "room-1",
        "description": "",
        "image_url": "",
        "visibility": "",
        "status": "",
        "metadata": {},
        "node_ids": ["node-a"],
        "governing": True,
        "another_governing": False,
        "owner_default": True,
        "is_plugin": False,
        "social_kind": None,
        "collects_fee": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return check_group(**fields)  # type: ignore[arg-type]


def _refuse(code: str, **overrides: object) -> None:
    with pytest.raises(GroupError) as caught:
        _call(**overrides)
    assert caught.value.code == code


def test_local_owner_group() -> None:
    record = _call(
        description="household",
        image_url="https://example.test/owners.png",
        visibility="private",
        status="active",
        metadata={"seat": "owner"},
    )
    assert record["kind"] == "group"
    assert record["group_id"] == "g-local"
    assert record["group_key"] == "owners"
    assert record["group_scope"] == "local"
    assert record["display_name"] == "Owners"
    assert record["owner_identity_id"] == "id-owner"
    assert record["default_room_id"] == "room-1"
    assert record["description"] == "household"
    assert record["image_url"] == "https://example.test/owners.png"
    assert record["visibility"] == "private"
    assert record["status"] == "active"
    assert record["metadata"] == {"seat": "owner"}
    assert record["node_ids"] == ["node-a"]
    assert record["has_default_chat"] is True
    assert record["free"] is True
    assert record["portable"] is False
    assert record["governing"] is True
    assert record["owner_default"] is True
    assert record["social_kind"] is None
    assert record["core_substrate"] is True
    assert record["is_plugin"] is False
    assert record["payment_path"] is None
    assert record["stored"] is False
    assert record["holds_sol"] is False
    assert record["writes_balance"] is False
    assert record["routes_sol"] is False
    assert record["fee_collected"] is False
    assert "signature" not in record
    assert "balance" not in record


def test_network_group_with_two_nodes() -> None:
    record = _call(
        group_id="g-net",
        group_key="acme",
        group_scope="network",
        display_name="ACME",
        owner_identity_id="id-acme",
        default_room_id="room-acme",
        node_ids=["node-a", "node-b"],
        governing=True,
        owner_default=False,
        social_kind="org",
    )
    assert record["kind"] == "group"
    assert record["group_scope"] == "network"
    assert record["node_ids"] == ["node-a", "node-b"]
    assert record["free"] is False
    assert record["portable"] is True
    assert record["owner_default"] is False
    assert record["governing"] is True
    assert record["has_default_chat"] is True
    assert record["payment_path"] == "fee_program"
    assert record["fee_collected"] is False
    assert record["social_kind"] == "org"
    assert record["stored"] is False
    assert record["holds_sol"] is False
    assert record["writes_balance"] is False
    assert record["routes_sol"] is False
    assert "price" not in record
    assert "signature" not in record
    assert "balance" not in record


def test_empty_optional_fields_are_accepted() -> None:
    record = _call(
        description="",
        image_url="",
        visibility="",
        status="",
        metadata={},
        social_kind="",
        owner_default=False,
        governing=False,
    )
    assert record["description"] == ""
    assert record["image_url"] == ""
    assert record["visibility"] == ""
    assert record["status"] == ""
    assert record["metadata"] == {}
    assert record["social_kind"] is None
    assert record["kind"] == "group"
    assert record["stored"] is False


def test_missing_social_kind_is_valid() -> None:
    record = _call(social_kind=None, owner_default=False, governing=False)
    assert record["kind"] == "group"
    assert record["social_kind"] is None
    assert record["core_substrate"] is True


@pytest.mark.parametrize(
    "field",
    ["group_id", "group_key", "owner_identity_id"],
)
def test_id_missing(field: str) -> None:
    _refuse("id_missing", **{field: ""})


def test_display_name_missing() -> None:
    _refuse("name_missing", display_name="")


@pytest.mark.parametrize("group_scope", ["", "public", "registry"])
def test_bad_scope(group_scope: str) -> None:
    _refuse("bad_scope", group_scope=group_scope)


def test_local_scope_rejects_a_second_node() -> None:
    _refuse(
        "local_scope",
        node_ids=["node-a", "node-b"],
        owner_default=False,
        governing=False,
    )


def test_collects_fee() -> None:
    _refuse("collects_fee", group_scope="network", node_ids=["node-a", "node-b"], owner_default=False, collects_fee=True)


def test_chat_missing() -> None:
    _refuse("chat_missing", default_room_id="")


def test_second_governor() -> None:
    _refuse("second_governor", governing=True, another_governing=True)


def test_owner_default_scope() -> None:
    _refuse(
        "owner_default_scope",
        group_scope="network",
        node_ids=["node-a"],
        owner_default=True,
        governing=False,
        another_governing=False,
    )


def test_core_substrate() -> None:
    _refuse("core_substrate", is_plugin=True, owner_default=False, governing=False)


def test_holds_sol() -> None:
    _refuse("holds_sol", holds_sol=True, owner_default=False, governing=False)


def test_writes_balance() -> None:
    _refuse("writes_balance", writes_balance=True, owner_default=False, governing=False)


def test_routes_sol() -> None:
    _refuse("routes_sol", routes_sol=True, owner_default=False, governing=False)


def test_nothing_is_stored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    import sprawl_group as group

    source = Path(group.__file__).read_text(encoding="utf-8")
    assert "sqlite" not in source
    assert "solana" not in source.lower()
    assert "open(" not in source
    first = _call()
    first["group_id"] = "changed"
    first["stored"] = True
    first["metadata"]["seat"] = "mutated"
    second = _call()
    assert second["group_id"] == "g-local"
    assert second["stored"] is False
    assert second["metadata"] == {}
    assert second["fee_collected"] is False
    assert second["holds_sol"] is False
    assert second["writes_balance"] is False
    assert second["routes_sol"] is False
    assert list(tmp_path.iterdir()) == []
    public_stores = [
        name
        for name, value in vars(group).items()
        if not name.startswith("_") and isinstance(value, (list, dict, set))
    ]
    assert public_stores == []


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_group("g-local")  # type: ignore[misc]
