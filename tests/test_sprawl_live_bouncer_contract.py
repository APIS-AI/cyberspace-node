"""A bouncer contract is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_bouncer_contract as contract  # noqa: E402
import sprawl_live_bouncer_contract as live  # noqa: E402


class _Text(str):
    pass


_DESCRIPTION = (
    "Room admission plugin that allows or denies join requests using plugin-local rules."
)
_SURFACES = "\n".join(
    (
        "host.get_context",
        "host.get_permissions",
        "signal.subscribe",
        "action.execute",
        "event.ack",
    )
)
_LIFECYCLE = "\n".join(
    (
        "plugin.on_disable",
        "plugin.on_permission_revoked",
        "plugin.on_subscription_terminated",
        "plugin.on_sandbox_warning",
    )
)
_ACTIONS = "room.allow_join\nroom.deny_join"
_FIELDS = "room_id\njoin_request_id\nreason"


def _row(
    *,
    session: str = "resident",
    action_id: str = "room.allow_join",
    unsubscribe: str = "signal.unsubscribe",
) -> tuple[object, ...]:
    return (
        "bouncer_contract",
        session,
        action_id,
        "sprawl.executable_bouncer",
        "node",
        "subprocess_json_pipe",
        "Executable Bouncer",
        _DESCRIPTION,
        unsubscribe,
        "unsupported_op",
        "room.on_join_request",
        "room_id",
        "room.on_join",
        0,
        "room.join_request_inspect",
        "room.membership_inspect",
        "room.join_request_decide",
        _SURFACES,
        _LIFECYCLE,
        _ACTIONS,
        _FIELDS,
        0,
        0,
        0,
        0,
        1,
        1,
    )


RESIDENT = _row()
DENY = _row(action_id="room.deny_join")
ONE_SHOT = _row(
    session="one_shot",
    unsubscribe="unsupported_op",
)
ONE_SHOT_DENY = _row(
    session="one_shot",
    action_id="room.deny_join",
    unsubscribe="unsupported_op",
)

_COLUMNS = """
    kind, session, action_id, plugin_id, plugin_type, execution_mode,
    display_name, description, unsubscribe, inspect, signal, signal_scope,
    confirmation_signal, confirmation_delivered, permission,
    optional_permission, action_permission, surfaces, lifecycle, actions,
    action_fields, installed, subscribed, decides, final, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "sprawl.executable_bouncer",
        "plugin_type": "node",
        "execution_mode": "subprocess_json_pipe",
        "display_name": "Executable Bouncer",
        "description": _DESCRIPTION,
        "session": "resident",
    }
    fields.update(overrides)
    return live.store_bouncer_contract(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_bouncer_contract'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_bouncer_contract
            ORDER BY session, action_id
            """
        )
    ]


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_bouncer_contract

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_contract = wrapped
    try:
        with pytest.raises(contract.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_bouncer_contract = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_bouncer_contract

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_contract = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_bouncer_contract = original


def test_a_resident_contract_does_not_decide() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "bouncer_contract"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["decides"] is False
    assert created["installed"] is False
    assert created["session"] == "resident"
    assert created["action_id"] == "room.allow_join"
    assert created["unsubscribe"] == "signal.unsubscribe"
    assert created["confirmation_delivered"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert again["decides"] is False
    assert _rows(conn) == [RESIDENT]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_bouncer_contract)")
    ]
    assert names[0] == "kind"
    assert names[1] == "session"
    assert names[2] == "action_id"
    assert "balance" not in names
    assert "fee" not in names
    assert "joins" not in names


def test_the_other_session_and_action_are_other_rows() -> None:
    conn = _private()
    _save(conn)
    denied = _save(conn, action_id="room.deny_join")
    assert denied["action_id"] == "room.deny_join"
    assert denied["unsubscribe"] == "signal.unsubscribe"
    quiet = _save(conn, session="one_shot")
    assert quiet["session"] == "one_shot"
    assert quiet["unsubscribe"] == "unsupported_op"
    both = _save(conn, session="one_shot", action_id="room.deny_join")
    assert both["action_id"] == "room.deny_join"
    assert both["stored"] is False
    assert _rows(conn) == [ONE_SHOT, ONE_SHOT_DENY, RESIDENT, DENY]


def test_a_resident_unsubscribe_is_the_same_row() -> None:
    conn = _private()
    created = _save(conn, needs_unsubscribe=True)
    assert created["unsubscribe"] == "signal.unsubscribe"
    assert "needs_unsubscribe" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [RESIDENT]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"plugin_id": "contract-secret"}, "bad_plugin"),
        ({"plugin_id": ""}, "bad_plugin"),
        ({"plugin_id": _Text("sprawl.executable_bouncer")}, "bad_plugin"),
        ({"plugin_type": "client"}, "bad_type"),
        ({"execution_mode": "manifest_only"}, "bad_mode"),
        ({"display_name": "Bouncer"}, "bad_display"),
        ({"description": "admits people"}, "bad_description"),
        ({"session": "browser"}, "bad_session"),
        ({"session": ""}, "bad_session"),
        ({"session": _Text("resident")}, "bad_session"),
        ({"moderation_console": True}, "not_a_console"),
        ({"full_governance": True}, "not_governance"),
        ({"group_federation": True}, "not_federation"),
        ({"banlist_ui": True}, "not_a_banlist_ui"),
        ({"reputation": True}, "not_reputation"),
        ({"assumes_final": True}, "not_final"),
        ({"installs": True}, "does_not_install"),
        ({"subscribes": True}, "does_not_subscribe"),
        ({"decides": True}, "does_not_decide"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"minimum_permission": "room.membership_inspect"}, "not_required"),
        ({"minimum_permission": "room.message_inspect"}, "broader_than_basic"),
        ({"minimum_permission": ""}, "bad_permission"),
        ({"action_id": "room.kick"}, "not_required"),
        ({"action_id": ""}, "not_required"),
        ({"needs_inspect": True}, "unsupported_op"),
        ({"needs_unsubscribe": True, "session": "one_shot"}, "unsupported_op"),
        ({"delivers_confirmation": True}, "unsupported_signal"),
    )
    for overrides, code in refusals:
        with pytest.raises(contract.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(contract.ObservationError) as bad_store:
        live.store_bouncer_contract(
            None,
            plugin_id="contract-secret",
            plugin_type="node",
            execution_mode="subprocess_json_pipe",
            display_name="Executable Bouncer",
            description=_DESCRIPTION,
            session="resident",
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [RESIDENT]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [RESIDENT]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [RESIDENT]


def test_a_missing_description_still_records_the_contract() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["description"]

    created = _with(conn, drop)
    assert "description" not in created
    assert _rows(conn) == [RESIDENT]


def test_a_missing_surfaces_still_records_the_contract() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["surfaces"]

    created = _with(conn, drop)
    assert "surfaces" not in created
    assert _rows(conn) == [RESIDENT]


def test_a_missing_installed_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["installed"]

    created = _with(conn, drop)
    assert "installed" not in created
    assert _rows(conn) == [RESIDENT]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [RESIDENT]
    assert "joins" not in repr(_rows(conn))


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "bouncer_decision"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("bouncer_contract")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_string_subclass_session_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["session"] = _Text("resident")

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_bad_unsubscribe_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["unsubscribe"] = "unsupported_op"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_true_installed_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["installed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["joins"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_list_of_surfaces_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["surfaces"] = list(result["surfaces"])

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = 0

    created = _with(conn, named)
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = False

    created = _with(conn, named)
    assert created["closed"] is False
    assert _rows(conn) == [RESIDENT]
    assert "closed" not in repr(_rows(conn))


def test_a_true_stores_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_stores_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = False

    created = _with(conn, named)
    assert created["stores"] is False
    assert _rows(conn) == [RESIDENT]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_bouncer_contract ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_description_for_the_same_pair_is_history_rewrite() -> None:
    conn = _private()
    planted = list(RESIDENT)
    planted[7] = "other"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["decides"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_bouncer_contract SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_bouncer_contract")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
