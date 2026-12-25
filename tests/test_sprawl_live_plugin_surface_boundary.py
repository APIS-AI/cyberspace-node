"""A plugin surface boundary is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_surface_boundary as live  # noqa: E402
import sprawl_plugin_surface_boundary as boundary  # noqa: E402


class _Text(str):
    pass


_LISTED_IMPLEMENTED = (
    "host.get_context",
    "host.get_permissions",
    "signal.subscribe",
    "signal.unsubscribe",
    "action.execute",
    "plugin.call",
    "event.ack",
    "host.ready",
    "host.delegate",
    "plugin.dispatch",
    "resident.wake",
    "user.datastream.request",
    "user.datastream.list",
    "user.datastream.revoke",
    "global.message.send",
    "global.message.list",
    "network.fetch",
    "files.read",
    "files.write",
    "files.list",
    "artifacts.list",
    "sound.publish",
    "status.set",
    "status.read",
)
_LISTED_EXAMPLE = (
    "room.on_join_request",
    "room.allow_join",
    "room.deny_join",
)
_INSPECT = "inspect.get"
_UNLISTED = (
    "room.on_message",
    "room.on_policy_change",
    "object.on_state_change",
    "object.on_position_change",
)

_COLUMNS = """
    kind, name, listed, contract, implemented, example, wider_design,
    accepted, readable
"""


def _row(
    name: str,
    *,
    listed: int,
    implemented: int,
    example: int,
    wider_design: int,
) -> tuple[object, ...]:
    return (
        "plugin_surface_boundary",
        name,
        listed,
        listed,
        implemented,
        example,
        wider_design,
        1,
        1,
    )


def _contract(name: str) -> tuple[object, ...]:
    return _row(name, listed=1, implemented=1, example=0, wider_design=0)


def _listed_example(name: str) -> tuple[object, ...]:
    return _row(name, listed=1, implemented=1, example=1, wider_design=0)


def _wider(name: str, *, listed: int) -> tuple[object, ...]:
    return _row(
        name,
        listed=listed,
        implemented=0,
        example=1,
        wider_design=1,
    )


HOST = _contract("host.get_context")
JOIN = _listed_example("room.on_join_request")
INSPECT = _wider(_INSPECT, listed=1)
MESSAGE = _wider("room.on_message", listed=0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-surface-boundary-")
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


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {"name": "host.get_context"}
    fields.update(overrides)
    return live.store_plugin_surface_boundary(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_surface_boundary
            ORDER BY name
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except boundary.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    name: str = "host.get_context",
    listed: bool = True,
    implemented: bool = True,
    example: bool = False,
    wider_design: bool = False,
) -> None:
    assert result["kind"] == "plugin_surface_boundary"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "claims_implemented" not in result
    assert "denies_implemented" not in result
    assert "claims_contract" not in result
    assert "denies_contract" not in result
    assert "claims_wider" not in result
    assert "denies_wider" not in result
    assert "claims_frozen" not in result
    assert "answers" not in result
    assert result["name"] == name
    assert type(result["name"]) is str
    assert result["listed"] is listed
    assert result["contract"] is listed
    assert result["implemented"] is implemented
    assert result["example"] is example
    assert result["wider_design"] is wider_design
    assert result["unlisted_examples"] == _UNLISTED
    assert type(result["unlisted_examples"]) is tuple
    assert result["answered"] is False
    assert result["frozen"] is False
    assert result["joins"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "boundary-secret" not in rendered
    assert "boundary-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "unlisted_examples" not in dumped
    assert "boundary-secret" not in dumped
    assert "boundary-unstored" not in dumped
    assert "answered" not in dumped
    assert "frozen" not in dumped
    assert "joins" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "claims_implemented" not in dumped
    assert "denies_implemented" not in dumped
    assert "claims_contract" not in dumped
    assert "denies_contract" not in dumped
    assert "claims_wider" not in dumped
    assert "denies_wider" not in dumped
    assert "claims_frozen" not in dumped
    assert "answers" not in dumped
    assert "stored" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(conn: sqlite3.Connection, change) -> dict[str, object]:
    original = live.check_plugin_surface_boundary

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_surface_boundary = wrapped
    try:
        return _save(conn)
    finally:
        live.check_plugin_surface_boundary = original


def _mutate(conn: sqlite3.Connection, change) -> None:
    original = live.check_plugin_surface_boundary

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_surface_boundary = wrapped
    try:
        try:
            _save(conn)
        except boundary.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_surface_boundary = original


def test_a_boundary_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [HOST]
    assert _tables(conn) == ["live_plugin_surface_boundary"]
    assert "room.on_message" not in _dump(conn)
    _stays_off(_dump(conn))


def test_the_same_name_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, claims_implemented=False, joins=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_name_is_another_row() -> None:
    conn = _private()
    _save(conn)
    joined = _save(conn, name="room.on_join_request")
    _reading(
        joined,
        name="room.on_join_request",
        listed=True,
        implemented=True,
        example=True,
        wider_design=False,
    )
    inspected = _save(conn, name=_INSPECT)
    _reading(
        inspected,
        name=_INSPECT,
        listed=True,
        implemented=False,
        example=True,
        wider_design=True,
    )
    message = _save(conn, name="room.on_message")
    _reading(
        message,
        name="room.on_message",
        listed=False,
        implemented=False,
        example=True,
        wider_design=True,
    )
    assert _rows(conn) == [HOST, INSPECT, JOIN, MESSAGE]
    _stays_off(_dump(conn))


def test_every_known_name_is_one_row() -> None:
    conn = _private()
    expected = [_contract(name) for name in _LISTED_IMPLEMENTED]
    expected.extend(_listed_example(name) for name in _LISTED_EXAMPLE)
    expected.append(_wider(_INSPECT, listed=1))
    expected.extend(_wider(name, listed=0) for name in _UNLISTED)
    for name in _LISTED_IMPLEMENTED:
        _save(conn, name=name)
    for name in _LISTED_EXAMPLE:
        _save(conn, name=name)
    _save(conn, name=_INSPECT)
    for name in _UNLISTED:
        _save(conn, name=name)
    assert _rows(conn) == sorted(expected, key=lambda row: row[1])
    assert len(_rows(conn)) == 32
    _stays_off(_dump(conn))


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_surface_boundary(conn, name="host.get_context")
    _reading(created)
    assert created["answered"] is False
    assert created["joins"] is False
    assert "claims_frozen" not in created
    assert _rows(conn) == [HOST]


def test_a_true_claim_that_matches_the_name_still_records() -> None:
    conn = _private()
    created = _save(conn, claims_implemented=True, denies_wider=True)
    _reading(created)
    assert _rows(conn) == [HOST]
    wider = _save(
        conn,
        name="room.on_message",
        denies_implemented=True,
        denies_contract=True,
        claims_wider=True,
    )
    _reading(
        wider,
        name="room.on_message",
        listed=False,
        implemented=False,
        example=True,
        wider_design=True,
    )
    inspected = _save(conn, name=_INSPECT, claims_wider=True, denies_implemented=True)
    _reading(
        inspected,
        name=_INSPECT,
        listed=True,
        implemented=False,
        example=True,
        wider_design=True,
    )


def test_a_bad_name_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "bad_name", name="")
    _refuses(conn, "bad_name", name=" host.get_context")
    _refuses(conn, "bad_name", name="host.get_context ")
    _refuses(conn, "bad_name", name=_Text("host.get_context"))
    _refuses(conn, "bad_name", name=_Text("nope"))
    _refuses(conn, "bad_name", name=None)


def test_a_name_outside_the_known_set_is_not_this_boundary() -> None:
    conn = _private()
    _refuses(conn, "not_this_boundary", name="room.say")


def test_a_non_bool_flag_uses_the_field_name() -> None:
    conn = _private()
    _refuses(
        conn,
        "claims_implemented",
        claims_implemented="yes",
        claims_frozen=True,
    )
    _refuses(conn, "claims_frozen", claims_frozen="does_not_freeze")
    _refuses(conn, "answers", answers="yes")
    _refuses(conn, "joins", joins="yes")
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "writes_balance", writes_balance=1)
    _refuses(conn, "routes_sol", routes_sol=0)


def test_a_true_flag_that_the_check_refuses_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "does_not_freeze", claims_frozen=True)
    _refuses(conn, "does_not_answer", answers=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "not_implemented", name=_INSPECT, claims_implemented=True)
    _refuses(conn, "not_implemented", name="room.on_message", claims_implemented=True)
    _refuses(conn, "is_listed", denies_implemented=True)
    _refuses(conn, "is_listed", name="room.allow_join", denies_implemented=True)
    _refuses(conn, "wider_design", name="room.on_message", claims_contract=True)
    _refuses(conn, "wider_design", name="room.on_message", denies_wider=True)
    _refuses(conn, "wider_design", name=_INSPECT, denies_wider=True)
    _refuses(conn, "is_the_contract", denies_contract=True)
    _refuses(conn, "is_the_contract", claims_wider=True)
    _refuses(conn, "is_the_contract", name="room.allow_join", claims_wider=True)


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [HOST]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [HOST]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("accepted", None))
    assert "accepted" not in created
    assert _rows(conn) == [HOST]


def test_missing_bits_record_as_the_name() -> None:
    conn = _private()

    def strip(result: dict[str, object]) -> None:
        for field in (
            "listed",
            "contract",
            "implemented",
            "example",
            "wider_design",
        ):
            result.pop(field)

    _with(conn, strip)
    assert _rows(conn) == [HOST]


def test_a_missing_unlisted_tuple_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("unlisted_examples"))
    assert "unlisted_examples" not in created
    assert _rows(conn) == [HOST]
    _stays_off(_dump(conn))


def test_the_exact_unlisted_tuple_stays_off_the_row() -> None:
    conn = _private()

    def same(result: dict[str, object]) -> None:
        result["unlisted_examples"] = (
            "room.on_message",
            "room.on_policy_change",
            "object.on_state_change",
            "object.on_position_change",
        )

    created = _with(conn, same)
    assert created["unlisted_examples"] == _UNLISTED
    assert _rows(conn) == [HOST]
    assert "room.on_message" not in _dump(conn)
    _stays_off(_dump(conn))


def test_a_bad_unlisted_tuple_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("unlisted_examples", list(_UNLISTED)))
    _mutate(conn, lambda result: result.__setitem__("unlisted_examples", ()))
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "unlisted_examples",
            (
                "object.on_state_change",
                "room.on_message",
                "room.on_policy_change",
                "object.on_position_change",
            ),
        ),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "unlisted_examples",
            (
                "room.on_message",
                "room.on_policy_change",
                "object.on_state_change",
                "room.say",
            ),
        ),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "unlisted_examples",
            (
                "room.on_message",
                "room.on_policy_change",
                "object.on_state_change",
                _Text("object.on_position_change"),
            ),
        ),
    )
    assert _tables(conn) == []


def test_a_present_bit_that_does_not_match_the_name_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("listed", False))
    _mutate(conn, lambda result: result.__setitem__("contract", False))
    _mutate(conn, lambda result: result.__setitem__("implemented", False))
    _mutate(conn, lambda result: result.__setitem__("example", True))
    _mutate(conn, lambda result: result.__setitem__("wider_design", True))
    _mutate(conn, lambda result: result.__setitem__("listed", 1))
    _mutate(conn, lambda result: result.__setitem__("listed", _Text("yes")))
    assert _tables(conn) == []


def test_a_name_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("name"))
    _mutate(conn, lambda result: result.__setitem__("name", ""))
    _mutate(conn, lambda result: result.__setitem__("name", "room.say"))
    _mutate(
        conn,
        lambda result: result.__setitem__("name", _Text("host.get_context")),
    )
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_surface_boundary_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_bridge"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_surface_boundary_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_surface_boundary")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("boundary-unstored")

    created = _with(conn, named)
    assert created["stored"] == "boundary-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("answered", True))
    _mutate(conn, lambda result: result.__setitem__("frozen", True))
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("claims_implemented", True))
    _mutate(conn, lambda result: result.__setitem__("answers", True))
    _mutate(conn, lambda result: result.__setitem__("claims_frozen", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("boundary-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    assert _tables(conn) == []


def test_a_false_claim_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["claims_implemented"] = False
        result["answers"] = False
        result["claims_frozen"] = False

    created = _with(conn, marked)
    assert created["claims_implemented"] is False
    assert created["kind"] == "plugin_surface_boundary"
    assert _rows(conn) == [HOST]
    _stays_off(_dump(conn))


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["answered"] = False
        result["frozen"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["answered"] is False
    assert created["fee"] is False
    assert _rows(conn) == [HOST]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_different_bit_for_the_same_name_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("implemented", False))
    assert _dump(conn) == before
    assert _rows(conn) == [HOST]


def test_a_planted_wider_design_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(HOST)
    planted[6] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_surface_boundary ({_COLUMNS})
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
        INSERT INTO live_plugin_surface_boundary ({_COLUMNS})
        VALUES ({', '.join('?' for _ in HOST)})
        """,
        HOST,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_ensure_schema_twice_is_the_same_table() -> None:
    conn = _private()
    live.ensure_schema(conn)
    live.ensure_schema(conn)
    assert _tables(conn) == ["live_plugin_surface_boundary"]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_surface_boundary SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_surface_boundary")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
