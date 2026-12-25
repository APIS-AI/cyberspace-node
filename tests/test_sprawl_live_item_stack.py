from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_stack as stack  # noqa: E402
import sprawl_live_item_stack as live  # noqa: E402


OWNER = "owner-1"
OTHER = "owner-2"
ITEM = "item-1"
CREATED = "item-2"
THIRD = "item-3"
DEFINITION = "def-token"
COLUMNS = [
    "item_id",
    "definition_id",
    "owner_subject_id",
    "definition_type",
    "quantity",
    "record_state",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-stack-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _split(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "item_id": ITEM,
        "new_item_id": CREATED,
        "definition_id": DEFINITION,
        "owner_subject_id": OWNER,
        "is_fungible": True,
        "quantity": 5,
        "left": 2,
        "right": 3,
        "definition_type": "service_token",
    }
    body.update(overrides)
    return body


def _divide(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_split(conn, **_split(**overrides))


def _merge(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "kept_item_id": ITEM,
        "consumed_item_id": CREATED,
        "definition_id": DEFINITION,
        "other_definition_id": DEFINITION,
        "owner_subject_id": OWNER,
        "other_owner_subject_id": OWNER,
        "location_type": "inventory",
        "location_ref": "inv-owner-1",
        "other_location_type": "inventory",
        "other_location_ref": "inv-owner-1",
        "is_fungible": True,
        "other_is_fungible": True,
        "quantity": 2,
        "other_quantity": 3,
    }
    body.update(overrides)
    return body


def _join(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_merge(conn, **_merge(**overrides))


def _row(conn: sqlite3.Connection, item_id: str = ITEM) -> tuple:
    found = conn.execute(
        """
        SELECT item_id, definition_id, owner_subject_id, definition_type,
               quantity, record_state
        FROM live_item_stack
        WHERE item_id = ?
        """,
        (item_id,),
    ).fetchone()
    assert found is not None
    return found


def test_a_split_stores_both_quantities_and_not_a_balance() -> None:
    conn = _private()
    split = _divide(conn)
    assert split == {
        "kind": "quantity_split",
        "event": "item.quantity_split",
        "item_id": ITEM,
        "new_item_id": CREATED,
        "definition_id": DEFINITION,
        "owner_subject_id": OWNER,
        "definition_type": "service_token",
        "quantity": 5,
        "left": 2,
        "right": 3,
        "credit_is_balance": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert split["left"] + split["right"] == split["quantity"]
    assert _tables(conn) == ["live_item_stack"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_item_stack)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _row(conn) == (ITEM, DEFINITION, OWNER, "service_token", 2, "active")
    assert _row(conn, CREATED) == (
        CREATED,
        DEFINITION,
        OWNER,
        "service_token",
        3,
        "active",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_item_stack").fetchone()[0] == 2


def test_a_refused_split_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("not_fungible", {"is_fungible": False}),
        ("bad_fungible", {"is_fungible": 1}),
        ("bad_split", {"left": 2, "right": 2, "quantity": 5}),
        ("same_item", {"new_item_id": ITEM}),
        ("id_missing", {"item_id": ""}),
        ("id_missing", {"definition_type": ""}),
    )
    for code, overrides in refused:
        try:
            _divide(conn, **overrides)
        except stack.ItemStackError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _divide(conn, is_fungible=False)
    except stack.ItemStackError as exc:
        assert exc.code == "not_fungible"
    else:
        raise AssertionError("not_fungible")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_item_stack").fetchone()[0] == 0


def test_a_stale_quantity_is_mismatch_before_the_check() -> None:
    conn = _private()
    _divide(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _divide(
            conn,
            new_item_id=THIRD,
            quantity=5,
            left=2,
            right=3,
        )
    except stack.ItemStackError as exc:
        assert exc.code == "quantity_mismatch"
    else:
        raise AssertionError("quantity_mismatch")
    try:
        _divide(
            conn,
            new_item_id=THIRD,
            quantity=9,
            left=2,
            right=2,
        )
    except stack.ItemStackError as exc:
        assert exc.code == "quantity_mismatch"
    else:
        raise AssertionError("quantity_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_different_owner_is_stack_mismatch() -> None:
    conn = _private()
    _divide(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _divide(
            conn,
            new_item_id=THIRD,
            owner_subject_id=OTHER,
            quantity=2,
            left=1,
            right=1,
        )
    except stack.ItemStackError as exc:
        assert exc.code == "stack_mismatch"
    else:
        raise AssertionError("stack_mismatch")
    try:
        _divide(
            conn,
            new_item_id=THIRD,
            definition_id="def-other",
            quantity=2,
            left=1,
            right=1,
        )
    except stack.ItemStackError as exc:
        assert exc.code == "stack_mismatch"
    else:
        raise AssertionError("stack_mismatch")
    try:
        _divide(
            conn,
            new_item_id=THIRD,
            definition_type="material",
            quantity=2,
            left=1,
            right=1,
        )
    except stack.ItemStackError as exc:
        assert exc.code == "stack_mismatch"
    else:
        raise AssertionError("stack_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == OWNER


def test_an_existing_new_item_is_status_mismatch() -> None:
    conn = _private()
    _divide(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _divide(
            conn,
            new_item_id=CREATED,
            owner_subject_id=OTHER,
            quantity=2,
            left=1,
            right=1,
        )
    except stack.ItemStackError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_second_split_uses_the_remaining_quantity() -> None:
    conn = _private()
    _divide(conn)
    again = _divide(
        conn,
        new_item_id=THIRD,
        quantity=2,
        left=1,
        right=1,
    )
    assert again["event"] == "item.quantity_split"
    assert again["left"] == 1
    assert again["right"] == 1
    assert again["owner_subject_id"] == OWNER
    assert again["credit_is_balance"] is False
    assert again["holds_sol"] is False
    assert again["writes_balance"] is False
    assert _row(conn) == (ITEM, DEFINITION, OWNER, "service_token", 1, "active")
    assert _row(conn, CREATED)[4:] == (3, "active")
    assert _row(conn, THIRD) == (THIRD, DEFINITION, OWNER, "service_token", 1, "active")
    total = conn.execute(
        "SELECT SUM(quantity) FROM live_item_stack WHERE record_state = 'active'"
    ).fetchone()[0]
    assert total == 5


def test_merge_keeps_the_owner_and_the_consumed_row() -> None:
    conn = _private()
    _divide(conn)
    merged = _join(conn)
    assert merged == {
        "kind": "quantity_merge",
        "event": "item.quantity_merged",
        "kept_item_id": ITEM,
        "consumed_item_id": CREATED,
        "definition_id": DEFINITION,
        "owner_subject_id": OWNER,
        "location_type": "inventory",
        "location_ref": "inv-owner-1",
        "quantity": 5,
        "consumed_kept": True,
        "credit_is_balance": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert merged["quantity"] == 2 + 3
    assert _row(conn) == (ITEM, DEFINITION, OWNER, "service_token", 5, "active")
    assert _row(conn, CREATED) == (
        CREATED,
        DEFINITION,
        OWNER,
        "service_token",
        3,
        "consumed",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_item_stack").fetchone()[0] == 2


def test_a_merge_with_no_row_does_not_create_the_table() -> None:
    conn = _private()
    try:
        _join(conn)
    except stack.ItemStackError as exc:
        assert exc.code == "stack_missing"
    else:
        raise AssertionError("stack_missing")
    assert _tables(conn) == []


def test_a_missing_side_leaves_the_other_row() -> None:
    conn = _private()
    _divide(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _join(conn, consumed_item_id="item-missing")
    except stack.ItemStackError as exc:
        assert exc.code == "stack_missing"
    else:
        raise AssertionError("stack_missing")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_refused_merge_leaves_both_rows() -> None:
    conn = _private()
    _divide(conn)
    _divide(
        conn,
        item_id="item-9",
        new_item_id=THIRD,
        definition_id="def-other",
        quantity=4,
        left=2,
        right=2,
    )
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("location_mismatch", {"other_location_ref": "inv-other"}),
        (
            "definition_mismatch",
            {
                "consumed_item_id": THIRD,
                "other_definition_id": "def-other",
                "quantity": 2,
                "other_quantity": 2,
            },
        ),
        ("not_fungible", {"is_fungible": False}),
        ("same_item", {"consumed_item_id": ITEM, "other_quantity": 2}),
        ("quantity_mismatch", {"quantity": 0}),
    )
    for code, overrides in refused:
        try:
            _join(conn, **overrides)
        except stack.ItemStackError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert _row(conn)[4:] == (2, "active")
    assert _row(conn, CREATED)[4:] == (3, "active")


def test_a_consumed_item_cannot_merge_or_split() -> None:
    conn = _private()
    _divide(conn)
    _join(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _join(conn)
    except stack.ItemStackError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _divide(
            conn,
            item_id=CREATED,
            new_item_id=THIRD,
            owner_subject_id=OTHER,
            quantity=3,
            left=1,
            right=2,
        )
    except stack.ItemStackError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn, CREATED)[5] == "consumed"
    assert _row(conn)[2] == OWNER
