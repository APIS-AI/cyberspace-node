"""A plugin permission revocation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_host_revocation as live  # noqa: E402
import sprawl_plugin_host_events as host_events  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    permission_id: str = "room.join",
    reason_if_any: str = "",
    ends_subscription: int = 0,
    denies_request: int = 0,
) -> tuple[object, ...]:
    return (
        "plugin_host_event",
        "plugin.on_permission_revoked",
        permission_id,
        reason_if_any,
        ends_subscription,
        denies_request,
        1,
        1,
        0,
        1,
        1,
    )


REVOKE = _row()
SPACES = _row(reason_if_any="   ")
POLICY = _row(reason_if_any="policy")
ENDS = _row(ends_subscription=1)
DENIES = _row(denies_request=1)
BOTH = _row(ends_subscription=1, denies_request=1)
PADDED = _row(permission_id=" room.say ")
OBJECT = _row(permission_id="object.edit")
QUIET = _row(permission_id="object.use")

_COLUMNS = """
    kind, event_kind, permission_id, reason_if_any, ends_subscription,
    denies_request, reason_optional, stops_surface, emitted, accepted,
    readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-host-revocation-")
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
        "permission_id": "room.join",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_on_permission_revoked(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_host_revocation
            ORDER BY permission_id, reason_if_any, ends_subscription,
                denies_request
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except host_events.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    permission_id: str = "room.join",
    reason_if_any: str = "",
    ends_subscription: bool = False,
    denies_request: bool = False,
) -> None:
    assert result["kind"] == "plugin_host_event"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "reason_required" not in result
    assert "depends" not in result
    assert "emits" not in result
    assert "stores" not in result
    assert result["joins"] is False
    assert result["emitted"] is False
    assert result["reason_optional"] is True
    assert result["stops_surface"] is True
    assert result["ends_subscription"] is ends_subscription
    assert result["denies_request"] is denies_request
    assert result["event_kind"] == "plugin.on_permission_revoked"
    assert type(result["event_kind"]) is str
    assert result["permission_id"] == permission_id
    assert type(result["permission_id"]) is str
    assert result["reason_if_any"] == reason_if_any
    assert type(result["reason_if_any"]) is str
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "revoke-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "revoke-secret" not in dumped
    assert "reason_required" not in dumped
    assert "depends" not in dumped
    assert "emits" not in dumped
    assert "joins" not in dumped
    assert "stores" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_on_permission_revoked

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_on_permission_revoked = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_on_permission_revoked = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_on_permission_revoked

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_on_permission_revoked = wrapped
    try:
        try:
            save(conn)
        except host_events.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_on_permission_revoked = original


def test_a_revocation_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert created["reason_if_any"] == ""
    assert _rows(conn) == [REVOKE]
    assert _tables(conn) == ["live_plugin_host_revocation"]
    _stays_off(_dump(conn))


def test_the_same_four_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, depends=False, reason_if_any="")
    _reading(again)
    assert again["ends_subscription"] is False
    assert again["denies_request"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _stays_off(_dump(conn))


def test_another_permission_reason_and_effect_are_other_rows() -> None:
    conn = _private()
    _save(conn)
    spaces = _save(conn, reason_if_any="   ")
    _reading(spaces, reason_if_any="   ")
    policy = _save(conn, reason_if_any="policy")
    _reading(policy, reason_if_any="policy")
    ends = _save(conn, ends_subscription=True)
    _reading(ends, ends_subscription=True)
    denies = _save(conn, denies_request=True)
    _reading(denies, denies_request=True)
    both = _save(conn, ends_subscription=True, denies_request=True)
    _reading(both, ends_subscription=True, denies_request=True)
    padded = _save(conn, permission_id=" room.say ")
    _reading(padded, permission_id=" room.say ")
    assert padded["permission_id"] == " room.say "
    object_row = _save(conn, permission_id="object.edit", reason_if_any="")
    _reading(object_row, permission_id="object.edit")
    quiet = live.store_plugin_on_permission_revoked(
        conn,
        permission_id="object.use",
    )
    _reading(quiet, permission_id="object.use")
    assert quiet["reason_if_any"] == ""
    assert quiet["joins"] is False
    assert _rows(conn) == [
        PADDED,
        OBJECT,
        QUIET,
        REVOKE,
        DENIES,
        ENDS,
        BOTH,
        SPACES,
        POLICY,
    ]
    _stays_off(_dump(conn))


def test_an_empty_reason_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, reason_if_any="")
    _reading(created)
    assert created["reason_optional"] is True
    assert _rows(conn) == [REVOKE]
    _stays_off(_dump(conn))


def test_the_quiet_flags_are_checked_before_the_permission() -> None:
    conn = _private()
    _refuses(conn, "emits", emits="yes", permission_id="")
    _refuses(conn, "does_not_emit", emits=True, permission_id="")
    _refuses(conn, "joins", joins="yes")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "stores", stores="yes")
    _refuses(conn, "does_not_store", stores=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_blank_permission_is_checked_before_the_reason() -> None:
    conn = _private()
    _refuses(conn, "bad_permission", permission_id="", reason_if_any=None)
    _refuses(conn, "bad_permission", permission_id="   ", reason_if_any=1)
    _refuses(conn, "bad_permission", permission_id=None)
    _refuses(conn, "bad_permission", permission_id=_Text("room.join"))


def test_a_bad_reason_is_checked_before_reason_required() -> None:
    conn = _private()
    _refuses(
        conn,
        "bad_reason",
        reason_if_any=None,
        reason_required=True,
    )
    _refuses(
        conn,
        "bad_reason",
        reason_if_any=_Text("policy"),
        reason_required=True,
    )
    _refuses(conn, "bad_reason", reason_if_any=1, stops_surface=False)


def test_reason_required_is_checked_before_the_surface() -> None:
    conn = _private()
    _refuses(
        conn,
        "reason_required",
        reason_required="yes",
        stops_surface=False,
    )
    _refuses(
        conn,
        "reason_optional",
        reason_required=True,
        stops_surface=False,
    )


def test_the_surface_is_checked_before_the_effects() -> None:
    conn = _private()
    _refuses(
        conn,
        "stops_surface",
        stops_surface="yes",
        ends_subscription=True,
        depends=False,
    )
    _refuses(
        conn,
        "still_using",
        stops_surface=False,
        ends_subscription=True,
        depends=False,
    )


def test_the_effects_are_checked_before_depends() -> None:
    conn = _private()
    _refuses(
        conn,
        "ends_subscription",
        ends_subscription="yes",
        denies_request=True,
        depends=False,
    )
    _refuses(
        conn,
        "denies_request",
        denies_request="yes",
        depends=False,
        ends_subscription=True,
    )
    _refuses(conn, "depends", depends="yes", ends_subscription=True)
    _refuses(conn, "unrelated", ends_subscription=True, depends=False)
    _refuses(conn, "unrelated", denies_request=True, depends=False)


def test_depends_false_with_both_effects_false_records_the_row() -> None:
    conn = _private()
    created = _save(conn, depends=False)
    _reading(created)
    assert "depends" not in created
    assert _rows(conn) == [REVOKE]
    _stays_off(_dump(conn))


def test_a_missing_or_bad_permission_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("permission_id"))
    _mutate(conn, lambda result: result.__setitem__("permission_id", ""))
    _mutate(conn, lambda result: result.__setitem__("permission_id", "   "))
    _mutate(
        conn,
        lambda result: result.__setitem__("permission_id", _Text("room.join")),
    )
    _mutate(conn, lambda result: result.__setitem__("permission_id", 1))
    assert _tables(conn) == []


def test_a_missing_or_bad_reason_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("reason_if_any"))
    _mutate(
        conn,
        lambda result: result.__setitem__("reason_if_any", _Text("")),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("reason_if_any", _Text("policy")),
    )
    _mutate(conn, lambda result: result.__setitem__("reason_if_any", 1))
    assert _tables(conn) == []


def test_an_empty_or_spaced_reason_on_the_result_records_that_text() -> None:
    conn = _private()
    empty = _with(conn, lambda result: result.__setitem__("reason_if_any", ""))
    assert empty["reason_if_any"] == ""
    spaced = _save(conn, reason_if_any="   ")
    assert spaced["reason_if_any"] == "   "
    assert type(spaced["reason_if_any"]) is str
    assert _rows(conn) == [REVOKE, SPACES]


def test_a_missing_effect_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("ends_subscription"))
    _mutate(conn, lambda result: result.pop("denies_request"))
    _mutate(conn, lambda result: result.__setitem__("ends_subscription", 0))
    _mutate(conn, lambda result: result.__setitem__("denies_request", "no"))
    _mutate(
        conn,
        lambda result: result.__setitem__("ends_subscription", _Text("no")),
    )
    assert _tables(conn) == []


def test_effect_bits_record_as_integers() -> None:
    conn = _private()
    ended = _save(conn, ends_subscription=True, denies_request=False)
    _reading(ended, ends_subscription=True, denies_request=False)
    denied = _save(conn, ends_subscription=False, denies_request=True)
    _reading(denied, denies_request=True)
    assert _rows(conn) == [DENIES, ENDS]


def test_a_true_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("reason_optional", False))
    _mutate(conn, lambda result: result.__setitem__("reason_optional", 1))
    _mutate(
        conn,
        lambda result: result.__setitem__("reason_optional", _Text("yes")),
    )
    _mutate(conn, lambda result: result.__setitem__("stops_surface", False))
    _mutate(conn, lambda result: result.__setitem__("stops_surface", "yes"))
    assert _tables(conn) == []


def test_a_false_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("emitted", True))
    _mutate(conn, lambda result: result.__setitem__("emitted", 0))
    _mutate(conn, lambda result: result.__setitem__("emitted", _Text("no")))
    assert _tables(conn) == []


def test_a_missing_bit_records_the_row_default() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("reason_optional")
        result.pop("stops_surface")
        result.pop("emitted")

    created = _with(conn, dropped)
    assert "reason_optional" not in created
    assert "stops_surface" not in created
    assert "emitted" not in created
    assert _rows(conn) == [REVOKE]


def test_a_kind_that_is_not_plugin_host_event_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_host_disable"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_host_event_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_host_event")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_kind_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [REVOKE]


def test_a_bad_event_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("event_kind", "plugin.on_disable"),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "event_kind",
            _Text("plugin.on_permission_revoked"),
        ),
    )
    assert _tables(conn) == []


def test_a_missing_event_kind_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("event_kind"))
    assert "event_kind" not in created
    assert _rows(conn) == [REVOKE]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_missing_readable_bit_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [REVOKE]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("revoke-secret")

    created = _with(conn, named)
    assert created["stored"] == "revoke-secret"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("depends", True))
    _mutate(conn, lambda result: result.__setitem__("reason_required", True))
    _mutate(conn, lambda result: result.__setitem__("stores", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("revoke-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["reason_required"] = False
        result["depends"] = False
        result["emits"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["depends"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_host_event"
    assert _rows(conn) == [REVOKE]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("joins")
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")

    created = _with(conn, dropped)
    assert "joins" not in created
    assert "stored" not in created
    assert _rows(conn) == [REVOKE]


def test_a_present_accepted_bit_that_is_true_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("accepted", True))
    assert created["accepted"] is True
    assert _rows(conn) == [REVOKE]


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", 1))
    assert _tables(conn) == []


def test_a_different_emitted_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("emitted", True))
    assert _dump(conn) == before
    assert _rows(conn) == [REVOKE]


def test_a_planted_reason_optional_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(REVOKE)
    planted[6] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_revocation ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_stops_surface_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(REVOKE)
    planted[7] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_revocation ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_emitted_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(REVOKE)
    planted[8] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_revocation ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_revocation ({_COLUMNS})
        VALUES ({', '.join('?' for _ in REVOKE)})
        """,
        REVOKE,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, depends=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(REVOKE)
    planted[9] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_revocation ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_host_revocation SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_host_revocation")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_on_permission_revoked(conn, "room.join")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_termination_field_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_on_permission_revoked(
            conn,
            permission_id="room.join",
            subscription_id="sub-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("subscription")
    assert _tables(conn) == []
