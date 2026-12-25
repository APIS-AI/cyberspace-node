"""A plugin host deferral is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_host_deferral as live  # noqa: E402
import sprawl_plugin_host_deferral as host_deferral  # noqa: E402


class _Text(str):
    pass


def _row(*, item: str = "poa_reputation") -> tuple[object, ...]:
    return (
        "plugin_host_deferral",
        item,
        1,
        0,
        0,
        1,
        1,
    )


POA = _row()
MARKET = _row(item="marketplace_economics")
FEDERATION = _row(item="cross_node_federation")
RELAY = _row(item="plugin_relay_transport")
ALH = _row(item="mandatory_alh")
GHOST = _row(item="full_ghosting")
ROLLBACK = _row(item="upgrade_rollback")

_ITEMS = (
    "cross_node_federation",
    "full_ghosting",
    "mandatory_alh",
    "marketplace_economics",
    "plugin_relay_transport",
    "poa_reputation",
    "upgrade_rollback",
)

_COLUMNS = """
    kind, item, deferred, v1, balance, accepted, readable
"""


def _catalog() -> list[tuple[object, ...]]:
    return [_row(item=item) for item in _ITEMS]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-host-deferral-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
    ]


def _named(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item": "poa_reputation",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_host_deferral(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_host_deferral
            ORDER BY item
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except host_deferral.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(result: dict[str, object], *, item: str = "poa_reputation") -> None:
    assert result["kind"] == "plugin_host_deferral"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "implements" not in result
    assert "later_payment" not in result
    assert "joins" not in result
    assert result["deferred"] is True
    assert result["v1"] is False
    assert result["balance"] is False
    assert result["item"] == item
    assert type(result["item"]) is str
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "deferral-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "deferral-secret" not in dumped
    assert "implements" not in dumped
    assert "later_payment" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "lamport" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped
    assert "solana" not in dumped
    assert "joins" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_host_deferral

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_host_deferral = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_host_deferral = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_host_deferral

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_host_deferral = wrapped
    try:
        try:
            save(conn)
        except host_deferral.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_host_deferral = original


def test_a_deferral_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert created["balance"] is False
    assert _rows(conn) == [POA]
    assert _tables(conn) == ["live_plugin_host_deferral"]
    _stays_off(_dump(conn))


def test_the_same_item_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, implements=False, balance=False, later_payment=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_item_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(conn, item="marketplace_economics")
    _reading(other, item="marketplace_economics")
    assert other["balance"] is False
    assert other["v1"] is False
    assert _rows(conn) == [MARKET, POA]


def test_each_item_records_the_check() -> None:
    conn = _private()
    for item in _ITEMS:
        seen = _save(conn, item=item)
        _reading(seen, item=item)
        assert seen["deferred"] is True
        assert seen["v1"] is False
        assert seen["balance"] is False
    assert _rows(conn) == _catalog()
    assert len(_rows(conn)) == 7
    _stays_off(_dump(conn))


def test_the_defaults_record_one_item() -> None:
    conn = _private()
    created = live.store_plugin_host_deferral(conn, item="upgrade_rollback")
    _reading(created, item="upgrade_rollback")
    assert _rows(conn) == [ROLLBACK]


def test_a_bad_item_writes_nothing() -> None:
    _refuses(_private(), "bad_item", item="")
    _refuses(_private(), "bad_item", item="   ")
    _refuses(_private(), "bad_item", item="deferral-secret")
    _refuses(_private(), "bad_item", item="poa_reputation ")
    _refuses(_private(), "bad_item", item=1)
    _refuses(_private(), "bad_item", item=None)
    _refuses(_private(), "bad_item", item=_Text("poa_reputation"))
    _refuses(_private(), "bad_item", item="", implements=True)
    _refuses(_private(), "bad_item", item="   ", implements="yes")
    _refuses(_private(), "bad_item", item="Poa_reputation", implements=True)


def test_the_quiet_flags_are_checked_in_order() -> None:
    _refuses(_private(), "implements", implements="yes", balance=True)
    _refuses(_private(), "deferred", implements=True, balance=True)
    _refuses(_private(), "balance", balance="yes", later_payment=True)
    _refuses(_private(), "not_a_balance", balance=True, later_payment=True)
    _refuses(
        _private(),
        "later_payment",
        later_payment="yes",
        holds_sol=True,
    )
    _refuses(_private(), "not_a_ledger", later_payment=True, holds_sol=True)
    _refuses(_private(), "holds_sol", holds_sol="yes")
    _refuses(_private(), "holds_sol", holds_sol=True)
    _refuses(
        _private(),
        "writes_balance",
        writes_balance="yes",
        routes_sol=True,
    )
    _refuses(_private(), "writes_balance", writes_balance=True)
    _refuses(_private(), "routes_sol", routes_sol="yes")
    _refuses(_private(), "routes_sol", routes_sol=True)


def test_item_has_no_default() -> None:
    conn = _private()
    try:
        live.store_plugin_host_deferral(conn)
    except TypeError:
        pass
    else:
        raise AssertionError("item")
    assert _tables(conn) == []


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_host_deferral(conn, "poa_reputation")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_an_error_field_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_host_deferral(
            conn,
            item="poa_reputation",
            code="invalid_request",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("code")
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("accepted", None))
    _reading(created)
    assert "accepted" not in created
    assert _rows(conn) == [POA]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", "yes"))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _dump(conn) == before


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [POA]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_host_error"))
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_host_deferral")),
    )
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [POA]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("readable", "yes"))
    assert _tables(conn) == []


def test_a_missing_item_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("item"))
    _mutate(conn, lambda result: result.__setitem__("item", ""))
    _mutate(conn, lambda result: result.__setitem__("item", "   "))
    _mutate(conn, lambda result: result.__setitem__("item", "deferral-secret"))
    _mutate(conn, lambda result: result.__setitem__("item", _Text("poa_reputation")))
    _mutate(conn, lambda result: result.__setitem__("item", 1))
    assert _tables(conn) == []


def test_a_missing_deferred_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("deferred"))
    assert "deferred" not in created
    assert _rows(conn) == [POA]


def test_a_false_deferred_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("deferred", False))
    _mutate(conn, lambda result: result.__setitem__("deferred", "yes"))
    assert _tables(conn) == []


def test_a_missing_v1_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("v1"))
    assert "v1" not in created
    assert _rows(conn) == [POA]


def test_a_true_v1_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("v1", True))
    _mutate(conn, lambda result: result.__setitem__("v1", "yes"))
    assert _tables(conn) == []


def test_a_missing_balance_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("balance"))
    assert "balance" not in created
    assert _rows(conn) == [POA]


def test_a_true_balance_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("balance", _Text("no")))
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_writes_nothing() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("closed", True))
    _mutate(conn, lambda result: result.__setitem__("implements", True))
    _mutate(conn, lambda result: result.__setitem__("later_payment", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("writes_balance", True))
    _mutate(conn, lambda result: result.__setitem__("routes_sol", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("deferral-secret")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["closed"] = False
        result["implements"] = False
        result["later_payment"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_host_deferral"
    assert _rows(conn) == [POA]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")

    created = _with(conn, dropped)
    assert "holds_sol" not in created
    assert "stored" not in created
    assert created["balance"] is False
    assert _rows(conn) == [POA]


def test_a_different_deferred_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(POA)
    planted[2] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_deferral ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_v1_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(MARKET)
    planted[3] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_deferral ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(
        conn,
        lambda result: None,
        save=lambda db: _save(db, item="marketplace_economics"),
    )
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_balance_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(FEDERATION)
    planted[4] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_deferral ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(
        conn,
        lambda result: None,
        save=lambda db: _save(db, item="cross_node_federation"),
    )
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_deferral ({_COLUMNS})
        VALUES ({', '.join('?' for _ in POA)})
        """,
        POA,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, implements=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item="full_ghosting")
    _save(conn, item="mandatory_alh")
    _save(conn, item="plugin_relay_transport")
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_host_deferral SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_host_deferral")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [GHOST, ALH, RELAY, POA]
    _stays_off(_dump(conn))


def test_ensure_schema_creates_no_other_table() -> None:
    conn = _private()
    live.ensure_schema(conn)
    live.ensure_schema(conn)
    assert _tables(conn) == ["live_plugin_host_deferral"]
    assert _rows(conn) == []
