from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_attachment_group as groups


def _group(**overrides: object) -> dict[str, object]:
    payload = {
        "attachment_group_id": "group-1",
        "group_type": "paired_render_shards",
        "group_state": "active",
        "member_ids": ["good-a", "good-b", "good-c"],
        "detach_scope": "individual",
        "is_license": False,
        "is_item": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    payload.update(overrides)
    return groups.check_attachment_group(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _group(**overrides)
    except groups.AttachmentGroupError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_active_group_records_members_in_order() -> None:
    seen = _group()
    assert seen == {
        "kind": "attachment_group",
        "event": "attachment_group.recorded",
        "attachment_group_id": "group-1",
        "group_type": "paired_render_shards",
        "group_state": "active",
        "member_ids": ["good-a", "good-b", "good-c"],
        "detach_scope": "individual",
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "item_deleted": False,
        "is_license": False,
        "is_item": False,
    }


def test_closed_group_still_returns_every_member() -> None:
    members = ["good-z", "good-y"]
    seen = _group(
        attachment_group_id="group-closed",
        group_type="recipe_plus_provenance",
        group_state="closed",
        member_ids=members,
        detach_scope="group",
    )
    assert seen["group_state"] == "closed"
    assert seen["member_ids"] == ["good-z", "good-y"]
    assert seen["member_ids"] is not members
    assert members == ["good-z", "good-y"]
    assert seen["item_deleted"] is False
    assert seen["stored"] is False
    assert seen["event"] == "attachment_group.recorded"


def test_both_detach_scopes_record_without_removal() -> None:
    individual = _group(detach_scope="individual", member_ids=["only-one"])
    whole = _group(detach_scope="group", member_ids=["left", "right"])
    assert individual["detach_scope"] == "individual"
    assert individual["member_ids"] == ["only-one"]
    assert individual["item_deleted"] is False
    assert whole["detach_scope"] == "group"
    assert whole["member_ids"] == ["left", "right"]
    assert whole["item_deleted"] is False
    assert whole["holds_sol"] is False
    assert whole["writes_balance"] is False
    assert whole["routes_sol"] is False


def test_keyword_only() -> None:
    try:
        groups.check_attachment_group(
            "group-1",
            "paired_render_shards",
            "active",
            ["good-a"],
            "individual",
            False,
            False,
            False,
            False,
        )
    except TypeError:
        return
    raise AssertionError("positional")


def test_each_refusal_code() -> None:
    _refuses("id_missing", attachment_group_id="")
    _refuses("id_missing", attachment_group_id=None)
    _refuses("id_missing", attachment_group_id=1)
    _refuses("id_missing", group_type="")
    _refuses("id_missing", group_type=None)
    _refuses("id_missing", group_type=2)
    _refuses("bad_state", group_state="gone")
    _refuses("bad_state", group_state="")
    _refuses("bad_state", group_state=None)
    _refuses("members_missing", member_ids=None)
    _refuses("members_missing", member_ids=("good-a",))
    _refuses("members_missing", member_ids="good-a")
    _refuses("members_missing", member_ids=[])
    _refuses("id_missing", member_ids=["good-a", ""])
    _refuses("id_missing", member_ids=["good-a", None])
    _refuses("id_missing", member_ids=[1])
    _refuses("duplicate_member", member_ids=["good-a", "good-b", "good-a"])
    _refuses("bad_scope", detach_scope="all")
    _refuses("bad_scope", detach_scope="")
    _refuses("bad_scope", detach_scope=None)
    _refuses("not_a_group", is_license=True)
    _refuses("not_a_group", is_license=1)
    _refuses("not_a_group", is_license=None)
    _refuses("not_a_group", is_item=True)
    _refuses("not_a_group", is_item="yes")
    _refuses("not_a_group", is_item=None)
    _refuses("holds_sol", holds_sol=True)
    _refuses("holds_sol", holds_sol=1)
    _refuses("holds_sol", holds_sol=None)
    _refuses("server_balance", writes_balance=True)
    _refuses("server_balance", writes_balance=0)
    _refuses("server_balance", writes_balance=None)


def test_module_writes_nothing() -> None:
    source = (NODE / "src" / "sprawl_attachment_group.py").read_text(encoding="utf-8")
    assert "open(" not in source
    assert "sqlite" not in source
    assert "INSERT" not in source
    assert "import sprawl_" not in source
